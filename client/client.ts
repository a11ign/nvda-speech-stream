import { connect as netConnect, type Socket } from "node:net";
import { StringDecoder } from "node:string_decoder";
import { type EventOf, LineSplitter, parseEvent, type StreamEvent } from "./protocol.ts";

export class SpeechStreamError extends Error {}

export interface ConnectOptions {
  /** The session's token, as in the add-on's `settings.json`. The add-on lets no client in without it. */
  token: string;
  host?: string;
  port?: number;
  /** Give up connecting after this long. */
  connectTimeoutMs?: number;
  /** The add-on sends something at least once a second. Nothing for this long means the socket is half open. */
  heartbeatTimeoutMs?: number;
  /** The longest a key may take to reach `idle`. */
  stepTimeoutMs?: number;
}

export interface PressOptions {
  /** The quiet window, in whole milliseconds from 0 to 5000, that ends this step. Without it the add-on's own setting applies. */
  settleMs?: number;
}

export const SETTLE_MS_MAX = 5000;

/** One key and everything NVDA said because of it, up to `idle`. */
export interface Step {
  commandId: number;
  gesture: EventOf<"gesture">;
  /** Every utterance of the step, in order: not only the first. */
  utterances: EventOf<"speech">[];
  cancels: number;
  idle: EventOf<"idle">;
  /** Milliseconds from the key to `idle`, on the add-on's clock. */
  durationMs: number;
}

/** What a step gathers from its key's gesture on, however it ends. */
type Said = Pick<Step, "commandId" | "gesture" | "utterances" | "cancels">;

/** One key up to `scriptDone`: what NVDA said while its script ran. Each utterance's `trigger` says what caused it. */
export interface ScriptStep extends Said {
  done: EventOf<"scriptDone">;
}

export interface WaitOptions {
  /** Only an event with a higher `seq` counts, whether it has already arrived or not. */
  afterSeq: number;
  timeoutMs?: number;
}

/** How many events a wait can look back over: a whole page load is far fewer. */
const HISTORY_LIMIT = 2000;

interface Waiter {
  /** Returns true when the event settled this waiter, which is then removed. */
  accept(event: StreamEvent): boolean;
  reject(error: Error): void;
}

const DEFAULTS = { host: "127.0.0.1", port: 6850, connectTimeoutMs: 5000, heartbeatTimeoutMs: 3000, stepTimeoutMs: 10000 };

export class SpeechStreamClient {
  private readonly waiters = new Set<Waiter>();
  private readonly listeners = new Set<(event: StreamEvent) => void>();
  private failure: Error | undefined;
  private busy = false;
  private nextId = 0;
  private lastStep: Step | undefined;
  private queue: Promise<unknown> = Promise.resolve();
  private lastData = Date.now();
  private readonly history: StreamEvent[] = [];
  private nextPing = 0;
  private readonly watchdog: NodeJS.Timeout;

  private readonly socket: Socket;
  readonly hello: EventOf<"hello">;
  private readonly options: Required<ConnectOptions>;
  private readonly splitter: LineSplitter;
  private readonly decoder: StringDecoder;

  private constructor(socket: Socket, hello: EventOf<"hello">, options: Required<ConnectOptions>, splitter: LineSplitter, decoder: StringDecoder) {
    this.socket = socket;
    this.hello = hello;
    this.options = options;
    // The splitter and decoder that read the hello carry on: a partial line after it is not lost.
    this.splitter = splitter;
    this.decoder = decoder;
    socket.on("data", (chunk: Buffer) => this.receive(chunk));
    socket.on("error", (error) => this.fail(new SpeechStreamError(`socket error: ${error.message}`)));
    socket.on("close", () => this.fail(new SpeechStreamError("the speech stream closed")));
    this.watchdog = setInterval(() => this.checkAlive(), Math.max(10, options.heartbeatTimeoutMs / 4));
    this.watchdog.unref();
  }

  /** Connects and waits for the add-on's `hello`. Rejects when nothing answers, or the answer is not the stream. */
  static async connect(given: ConnectOptions): Promise<SpeechStreamClient> {
    const options = { ...DEFAULTS, ...given };
    const socket = netConnect({ host: options.host, port: options.port });
    const splitter = new LineSplitter();
    const decoder = new StringDecoder("utf8");
    const hello = await new Promise<{ event: EventOf<"hello">; extra: string[] }>((resolve, reject) => {
      const timer = setTimeout(() => done(new SpeechStreamError(`no hello from ${options.host}:${options.port} in ${options.connectTimeoutMs} ms`)), options.connectTimeoutMs);
      const done = (error?: Error, value?: { event: EventOf<"hello">; extra: string[] }) => {
        clearTimeout(timer);
        socket.removeAllListeners();
        if (error || !value) {
          socket.destroy();
          reject(error);
        } else resolve(value);
      };
      socket.on("connect", () => socket.write(`${JSON.stringify({ type: "auth", token: options.token })}\n`));
      socket.on("error", (error) => done(new SpeechStreamError(`cannot connect: ${error.message}`)));
      socket.on("close", () => done(new SpeechStreamError("closed before hello")));
      socket.on("data", (chunk: Buffer) => {
        const [first, ...extra] = splitter.push(decoder.write(chunk));
        if (first === undefined) return;
        try {
          const event = parseEvent(first);
          if (event.type === "error" && event.where === "auth") throw new SpeechStreamError(`refused: ${event.message}`);
          if (event.type !== "hello") throw new SpeechStreamError(`the first line is ${event.type}, not hello`);
          done(undefined, { event, extra });
        } catch (error) {
          done(error as Error);
        }
      });
    });
    const client = new SpeechStreamClient(socket, hello.event, options, splitter, decoder);
    for (const line of hello.extra) client.handleLine(line);
    return client;
  }

  /** Presses one key or chord (NVDA's own names, such as `tab` or `NVDA+downArrow`) and resolves at `idle`. */
  press(key: string, options: PressOptions = {}): Promise<Step> {
    const { settleMs } = options;
    if (settleMs !== undefined && !(Number.isInteger(settleMs) && settleMs >= 0 && settleMs <= SETTLE_MS_MAX)) {
      return Promise.reject(new SpeechStreamError(`settleMs is a whole number from 0 to ${SETTLE_MS_MAX}, got ${String(settleMs)}`));
    }
    // One key at a time: a second gesture would overwrite the command id the first step ends on.
    const run = this.queue.then(() => this.pressNow(key, settleMs));
    this.queue = run.catch(() => undefined);
    return run;
  }

  /**
   * Presses a key and resolves at `scriptDone`, with no quiet window: what the script said is whole then. Speech that browser
   * events cause comes later: wait for it with `waitForNvdaEvent`, `waitForBuffer` and `waitForSettled`.
   */
  pressScript(key: string): Promise<ScriptStep> {
    const run = this.queue.then(() => {
      this.assertOpen();
      const commandId = this.nextId + 1;
      const step = this.collectScript(commandId);
      this.sendKey(key);
      return step;
    });
    this.queue = run.catch(() => undefined);
    return run;
  }

  /** The first event after `afterSeq` that matches, looking back first: the one waited for may already have arrived. */
  waitFor<T extends StreamEvent>(match: (event: StreamEvent) => event is T, { afterSeq, timeoutMs = this.options.stepTimeoutMs }: WaitOptions, what = "an event"): Promise<T> {
    const seen = (event: StreamEvent): T | undefined => {
      if (event.type === "dropped" && event.toSeq > afterSeq) throw new SpeechStreamError(`${event.count} events were lost (seq ${event.fromSeq} to ${event.toSeq}): the wait cannot be trusted`);
      return event.seq > afterSeq && match(event) ? event : undefined;
    };
    try {
      this.assertOpen();
      for (const event of this.history) {
        const found = seen(event);
        if (found) return Promise.resolve(found);
      }
    } catch (error) {
      return Promise.reject(error as Error);
    }
    return this.wait<T>(seen, timeoutMs, what);
  }

  /** NVDA's event queue is empty, confirmed on its main thread. */
  waitForSettled(options: WaitOptions): Promise<EventOf<"settled">> {
    return this.waitFor((event): event is EventOf<"settled"> => event.type === "settled", options, "settled");
  }

  /** NVDA has run one of these events, such as `gainFocus` or `valueChange`. */
  waitForNvdaEvent(names: readonly string[], options: WaitOptions): Promise<EventOf<"event">> {
    return this.waitFor((event): event is EventOf<"event"> => event.type === "event" && names.includes(event.name), options, `NVDA's ${names.join(" or ")}`);
  }

  /** A document's buffer has finished loading. */
  waitForBuffer(options: WaitOptions): Promise<EventOf<"buffer">> {
    return this.waitFor((event): event is EventOf<"buffer"> => event.type === "buffer" && event.state === "ready", options, "a loaded buffer");
  }

  /**
   * The synthesiser has reached this index, one a `synthSpeak` named. A cancel after that utterance was handed over means it
   * never will, so it rejects. An earlier cancel is not about it: a key cancels the speech in progress before its own.
   */
  async waitForIndex(index: number, options: WaitOptions): Promise<EventOf<"index">> {
    const names = (event: StreamEvent) => event.type === "synthSpeak" && event.indexes.includes(index);
    let handed = this.history.some((event) => event.seq <= options.afterSeq && names(event));
    const found = await this.waitFor(
      (event): event is EventOf<"index"> | EventOf<"cancel"> => {
        handed ||= names(event);
        return (handed && event.type === "cancel") || (event.type === "index" && event.index === index);
      },
      options,
      `index ${index}`,
    );
    if (found.type === "cancel") throw new SpeechStreamError(`speech was cancelled before index ${index}`);
    return found;
  }

  /**
   * Asks the add-on to take the focus again, which presses nothing: it asks Windows where the focus is and queues that as a
   * `gainFocus`. Resolves with what was found. Only a build whose `hello` says `focusCommand`, with `commands` on.
   */
  async askForFocus(timeoutMs: number = this.options.stepTimeoutMs): Promise<EventOf<"focusRetaken">> {
    this.assertOpen();
    if (this.hello.focusCommand !== true) throw new SpeechStreamError("this build of the add-on takes no question about the focus");
    return this.ask("focus", "focusRetaken", timeoutMs);
  }

  /**
   * Asks where the caret's line and the next one are, what the next one says, and how the focus object stands, which moves
   * and says nothing (A11-1091). Only a build whose `hello` says `nearLine`, with `commands` on.
   */
  async askNear(timeoutMs: number = this.options.stepTimeoutMs): Promise<EventOf<"near">> {
    this.assertOpen();
    if (this.hello.nearLine !== true) throw new SpeechStreamError("this build of the add-on takes no question about what is near");
    return this.ask("near", "near", timeoutMs);
  }

  /** One question with an id of its own, and the event that answers it. */
  private ask<T extends "focusRetaken" | "near">(question: "focus" | "near", answers: T, timeoutMs: number): Promise<EventOf<T>> {
    // Behind the keys already asked for: a question written ahead of them would be answered before they are pressed.
    const run = this.queue.then(() => {
      this.assertOpen();
      const id = ++this.nextId;
      const answer = this.wait<EventOf<T>>((event) => {
        if (event.type === "error" && event.commandId === id) throw new SpeechStreamError(`${event.where}: ${event.message}`);
        if (event.type === "dropped") throw new SpeechStreamError(`${event.count} events were lost (seq ${event.fromSeq} to ${event.toSeq}): the answer may be among them`);
        return event.type === answers && "id" in event && event.id === id ? (event as EventOf<T>) : undefined;
      }, timeoutMs, `the answer to ${question} question ${id}`);
      this.socket.write(`${JSON.stringify({ type: question, id })}\n`);
      return answer;
    });
    this.queue = run.catch(() => undefined);
    return run;
  }

  /** Asks NVDA's main thread for an answer: a frozen NVDA, whose heartbeat still comes, gives none. */
  async ping(timeoutMs: number = this.options.stepTimeoutMs): Promise<void> {
    this.assertOpen();
    const id = ++this.nextPing;
    const answer = this.wait((event) => event.type === "pong" && event.id === id, timeoutMs, `NVDA's main thread to answer ping ${id}`);
    this.socket.write(`${JSON.stringify({ type: "ping", id })}\n`);
    await answer;
  }

  private async pressNow(key: string, settleMs: number | undefined): Promise<Step> {
    this.assertOpen();
    const commandId = this.nextId + 1;
    const step = this.collect(commandId);
    this.sendKey(key, { settleMs });
    this.lastStep = await step;
    return this.lastStep;
  }

  /**
   * Sends one key and returns its command id without waiting for anything: no queue, no step. For a test that must press a key
   * while an earlier step is still running (does a key cancel speech?). `press` is the way to read a step.
   */
  sendKey(key: string, options: PressOptions = {}): number {
    this.assertOpen();
    const { settleMs } = options;
    if (settleMs !== undefined && !(Number.isInteger(settleMs) && settleMs >= 0 && settleMs <= SETTLE_MS_MAX)) {
      throw new SpeechStreamError(`settleMs is a whole number from 0 to ${SETTLE_MS_MAX}, got ${String(settleMs)}`);
    }
    const id = ++this.nextId;
    this.socket.write(`${JSON.stringify({ type: "key", key, id, ...(settleMs === undefined ? {} : { settleMs }) })}\n`);
    return id;
  }

  /** Calls `listener` with every event the add-on sends, heartbeats included, until the returned function is called. */
  onEvent(listener: (event: StreamEvent) => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  /** Performs a keyboard command: one chord, or several in order. One step per chord. */
  async perform(chords: string | readonly string[]): Promise<Step[]> {
    const steps: Step[] = [];
    for (const chord of typeof chords === "string" ? [chords] : chords) steps.push(await this.press(chord));
    return steps;
  }

  /** What NVDA said in a step, every utterance, in order. Without a step: the last one pressed. */
  phraseLog(step: Step | undefined = this.lastStep): string[] {
    return (step?.utterances ?? []).map((utterance) => utterance.text);
  }

  /** Resolves when NVDA has nothing left to say. At once when it was already quiet. */
  async waitUntilIdle(timeoutMs: number = this.options.stepTimeoutMs): Promise<void> {
    this.assertOpen();
    if (!this.busy) return;
    await this.wait((event) => event.type === "idle", timeoutMs, "idle");
  }

  close(): void {
    this.listeners.clear();
    clearInterval(this.watchdog);
    this.failure ??= new SpeechStreamError("the client is closed");
    this.rejectAll(this.failure);
    this.socket.destroy();
  }

  private collect(commandId: number): Promise<Step> {
    // The first idle that follows our gesture: another key pressed meanwhile gives it a different commandId, never a missing step.
    return this.collectUntil(commandId, `idle after key ${commandId}`, (event, said) =>
      event.type === "idle" && event.after !== null && event.after >= said.gesture.seq ? { ...said, idle: event, durationMs: event.t - said.gesture.t } : undefined,
    );
  }

  private collectScript(commandId: number): Promise<ScriptStep> {
    return this.collectUntil(commandId, `scriptDone after key ${commandId}`, (event, said) =>
      event.type === "scriptDone" && event.commandId === commandId ? { ...said, done: event } : undefined,
    );
  }

  /** Gathers what follows our key's gesture until `end` makes the step of it. An error naming the key, or lost events, reject. */
  private collectUntil<T>(commandId: number, what: string, end: (event: StreamEvent, said: Said) => T | undefined): Promise<T> {
    let gesture: EventOf<"gesture"> | undefined;
    const utterances: EventOf<"speech">[] = [];
    let cancels = 0;
    return this.wait<T>((event) => {
      if (event.type === "error" && event.commandId === commandId) throw new SpeechStreamError(`${event.where}: ${event.message}`);
      if (event.type === "dropped") throw new SpeechStreamError(`${event.count} events were lost (seq ${event.fromSeq} to ${event.toSeq}): the step cannot be trusted`);
      if (event.type === "gesture" && event.commandId === commandId) gesture = event;
      if (!gesture) return undefined;
      if (event.type === "speech") utterances.push(event);
      if (event.type === "cancel") cancels += 1;
      return end(event, { commandId, gesture, utterances, cancels });
    }, this.options.stepTimeoutMs, what);
  }

  private wait<T = StreamEvent>(match: (event: StreamEvent) => T | boolean | undefined, timeoutMs: number, what: string): Promise<T> {
    return new Promise<T>((resolve, reject) => {
      const timer = setTimeout(() => settle(new SpeechStreamError(`timed out after ${timeoutMs} ms waiting for ${what}`)), timeoutMs);
      const waiter: Waiter = {
        accept: (event) => {
          try {
            const result = match(event);
            if (result === undefined || result === false) return false;
            settle(undefined, result as T);
          } catch (error) {
            settle(error as Error);
          }
          return true;
        },
        reject: (error) => settle(error),
      };
      const settle = (error?: Error, value?: T) => {
        clearTimeout(timer);
        this.waiters.delete(waiter);
        if (error) reject(error);
        else resolve(value as T);
      };
      this.waiters.add(waiter);
    });
  }

  private receive(chunk: Buffer): void {
    this.lastData = Date.now();
    for (const line of this.splitter.push(this.decoder.write(chunk))) this.handleLine(line);
  }

  private handleLine(line: string): void {
    let event: StreamEvent;
    try {
      event = parseEvent(line);
    } catch (error) {
      this.fail(new SpeechStreamError(`malformed line from the add-on: ${(error as Error).message}`));
      return;
    }
    if (event.type === "gesture" || event.type === "speech" || event.type === "cancel") this.busy = true;
    if (event.type === "idle") this.busy = false;
    if (event.type !== "heartbeat" && this.history.push(event) > HISTORY_LIMIT) this.history.shift();
    for (const waiter of [...this.waiters]) waiter.accept(event);
    for (const listener of [...this.listeners]) {
      try {
        listener(event);
      } catch {
        // A listener that throws is its own bug: it must not stop the other lines of the chunk, or a step waiting for one of them.
      }
    }
  }

  private checkAlive(): void {
    if (Date.now() - this.lastData > this.options.heartbeatTimeoutMs) {
      this.fail(new SpeechStreamError(`nothing from the add-on for ${this.options.heartbeatTimeoutMs} ms: the socket is half open`));
    }
  }

  private fail(error: Error): void {
    if (this.failure) return;
    this.failure = error;
    this.listeners.clear();
    clearInterval(this.watchdog);
    this.rejectAll(error);
    this.socket.destroy();
  }

  private rejectAll(error: Error): void {
    for (const waiter of [...this.waiters]) waiter.reject(error);
  }

  private assertOpen(): void {
    if (this.failure) throw this.failure;
  }
}
