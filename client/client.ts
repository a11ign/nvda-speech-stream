import { connect as netConnect, type Socket } from "node:net";
import { StringDecoder } from "node:string_decoder";
import { type EventOf, LineSplitter, parseEvent, type StreamEvent } from "./protocol.ts";

export class SpeechStreamError extends Error {}

export interface ConnectOptions {
  host?: string;
  port?: number;
  /** Give up connecting after this long. */
  connectTimeoutMs?: number;
  /** The add-on sends something at least once a second. Nothing for this long means the socket is half open. */
  heartbeatTimeoutMs?: number;
  /** The longest a key may take to reach `idle`. */
  stepTimeoutMs?: number;
}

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

interface Waiter {
  /** Returns true when the event settled this waiter, which is then removed. */
  accept(event: StreamEvent): boolean;
  reject(error: Error): void;
}

const DEFAULTS = { host: "127.0.0.1", port: 6850, connectTimeoutMs: 5000, heartbeatTimeoutMs: 3000, stepTimeoutMs: 10000 };

export class SpeechStreamClient {
  private readonly waiters = new Set<Waiter>();
  private failure: Error | undefined;
  private busy = false;
  private nextId = 0;
  private lastStep: Step | undefined;
  private queue: Promise<unknown> = Promise.resolve();
  private lastData = Date.now();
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
  static async connect(given: ConnectOptions = {}): Promise<SpeechStreamClient> {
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
      socket.on("error", (error) => done(new SpeechStreamError(`cannot connect: ${error.message}`)));
      socket.on("close", () => done(new SpeechStreamError("closed before hello")));
      socket.on("data", (chunk: Buffer) => {
        const [first, ...extra] = splitter.push(decoder.write(chunk));
        if (first === undefined) return;
        try {
          const event = parseEvent(first);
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
  press(key: string): Promise<Step> {
    // One key at a time: a second gesture would overwrite the command id the first step ends on.
    const run = this.queue.then(() => this.pressNow(key));
    this.queue = run.catch(() => undefined);
    return run;
  }

  private async pressNow(key: string): Promise<Step> {
    this.assertOpen();
    const commandId = ++this.nextId;
    const step = this.collect(commandId);
    this.socket.write(`${JSON.stringify({ type: "key", key, id: commandId })}\n`);
    this.lastStep = await step;
    return this.lastStep;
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
    clearInterval(this.watchdog);
    this.failure ??= new SpeechStreamError("the client is closed");
    this.rejectAll(this.failure);
    this.socket.destroy();
  }

  private collect(commandId: number): Promise<Step> {
    let gesture: EventOf<"gesture"> | undefined;
    const utterances: EventOf<"speech">[] = [];
    let cancels = 0;
    return this.wait<Step>((event) => {
      if (event.type === "error" && event.commandId === commandId) throw new SpeechStreamError(`${event.where}: ${event.message}`);
      if (event.type === "dropped") throw new SpeechStreamError(`${event.count} events were lost (seq ${event.fromSeq} to ${event.toSeq}): the step cannot be trusted`);
      if (event.type === "gesture" && event.commandId === commandId) gesture = event;
      if (!gesture) return undefined;
      if (event.type === "speech") utterances.push(event);
      if (event.type === "cancel") cancels += 1;
      // The first idle that follows our gesture: another key pressed meanwhile gives it a different commandId, never a missing step.
      if (event.type === "idle" && event.after !== null && event.after >= gesture.seq) {
        return { commandId, gesture, utterances, cancels, idle: event, durationMs: event.t - gesture.t };
      }
      return undefined;
    }, this.options.stepTimeoutMs, `idle after key ${commandId}`);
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
    for (const waiter of [...this.waiters]) waiter.accept(event);
  }

  private checkAlive(): void {
    if (Date.now() - this.lastData > this.options.heartbeatTimeoutMs) {
      this.fail(new SpeechStreamError(`nothing from the add-on for ${this.options.heartbeatTimeoutMs} ms: the socket is half open`));
    }
  }

  private fail(error: Error): void {
    if (this.failure) return;
    this.failure = error;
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
