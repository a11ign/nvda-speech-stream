import type { Socket } from "node:net";
import type { StringDecoder } from "node:string_decoder";

import type { CollectUntilEnd, ConnectOptions, Listener, OnEventResult, PressOptions, ScriptStep, SeenMatch, Step, Stream, WaitForMatch, WaitOptions } from "./client.types.ts";
import { SpeechStreamError } from "./errors.ts";
import { EventHistory } from "./event-history.ts";
import { Listeners } from "./listeners.ts";
import { answerTo, indexOrCancel, isReadyBuffer, isSettled, matchAfter,nvdaEventNamed } from "./matches.ts";
import { openStream } from "./open-stream.ts";
import { type LineSplitter, parseEvent } from "./protocol.ts";
import type { EventOf, StreamEvent } from "./protocol.types.ts";
import { settleRefusal } from "./settle-window.ts";
import { endAtIdle, endAtScriptDone, matchStep } from "./step-gathering.ts";
import { Turns } from "./turns.ts";
import { Waiters } from "./waiters.ts";
import { Watchdog } from "./watchdog.ts";

export { SpeechStreamError } from "./errors.ts";
export { SETTLE_MS_MAX } from "./settle-window.ts";

export class SpeechStreamClient {
  private readonly waiters = new Waiters();
  private readonly listeners = new Listeners();
  private failure: Error | undefined;
  private nextId = 0;
  private lastStep: Step | undefined;
  /** Keys and questions go out one at a time: a second gesture would overwrite the command id the first step ends on. */
  private readonly turns = new Turns();
  private readonly history = new EventHistory();
  private nextPing = 0;
  private readonly watchdog: Watchdog;

  private readonly socket: Socket;
  readonly hello: EventOf<"hello">;
  private readonly options: Required<ConnectOptions>;
  private readonly splitter: LineSplitter;
  private readonly decoder: StringDecoder;

  private constructor({ socket, hello, splitter, decoder }: Stream, options: Required<ConnectOptions>) {
    this.socket = socket;
    this.hello = hello;
    this.options = options;
    this.splitter = splitter;
    this.decoder = decoder;
    socket.on("data", (chunk: Buffer) => this.receive(chunk));
    socket.on("error", (error) => this.fail(new SpeechStreamError(`socket error: ${error.message}`)));
    socket.on("close", () => this.fail(new SpeechStreamError("the speech stream closed")));
    this.watchdog = new Watchdog(options.heartbeatTimeoutMs, (error) => this.fail(error));
  }

  /**
   * Connects and waits for the add-on's `hello`. Rejects when nothing answers, or the answer is not the stream. `given` holds
   * the token, and whatever differs from the defaults.
   */
  static async connect(given: ConnectOptions): Promise<SpeechStreamClient> {
    const { stream, extra, options } = await openStream(given);
    const client = new SpeechStreamClient(stream, options);
    for (const line of extra) client.handleLine(line);
    return client;
  }

  /** Performs a keyboard command: one chord in `chords`, or several in order. One step per chord. */
  async perform(chords: string | readonly string[]): Promise<Step[]> {
    const steps: Step[] = [];
    const inOrder = typeof chords === "string" ? [chords] : chords;
    for (const chord of inOrder) {
      const step = await this.press(chord);
      steps.push(step);
    }
    return steps;
  }

  /**
   * Presses one key or chord and resolves at `idle`.
   * @param key NVDA's own name for it, such as `tab` or `NVDA+downArrow`
   * @param options how this one step ends
   */
  press(key: string, options: PressOptions = {}): Promise<Step> {
    const { settleMs } = options;
    const refusal = settleRefusal(settleMs);
    if (refusal) return Promise.reject(refusal);
    return this.turns.take(() => this.pressNow(key, settleMs));
  }

  /**
   * Presses `key` and resolves at `scriptDone`, with no quiet window: what the script said is whole then. Speech that browser
   * events cause comes later: wait for it with `waitForNvdaEvent`, `waitForBuffer` and `waitForSettled`.
   */
  pressScript(key: string): Promise<ScriptStep> {
    return this.turns.take(() => {
      this.assertOpen();
      const commandId = this.nextId + 1;
      const step = this.collectUntil(commandId, `scriptDone after key ${commandId}`, endAtScriptDone);
      this.sendKey(key);
      return step;
    });
  }

  private async pressNow(key: string, settleMs: number | undefined): Promise<Step> {
    this.assertOpen();
    const commandId = this.nextId + 1;
    const step = this.collectUntil(commandId, `idle after key ${commandId}`, endAtIdle);
    this.sendKey(key, { settleMs });
    this.lastStep = await step;
    return this.lastStep;
  }

  /**
   * Sends one key and returns its command id without waiting for anything: no queue, no step. For a test that must press a key
   * while an earlier step is still running (does a key cancel speech?). `press` is the way to read a step.
   * @param key NVDA's own name for the key or chord
   * @param options how the step the add-on makes of it ends
   */
  sendKey(key: string, options: PressOptions = {}): number {
    this.assertOpen();
    const { settleMs } = options;
    const refusal = settleRefusal(settleMs);
    if (refusal) throw refusal;
    const id = ++this.nextId;
    this.socket.write(`${JSON.stringify({ type: "key", key, id, ...(settleMs !== undefined && { settleMs }) })}\n`);
    return id;
  }

  /** NVDA's event queue is empty, confirmed on its main thread. `options` says from which event on, and for how long. */
  waitForSettled(options: WaitOptions): Promise<EventOf<"settled">> {
    return this.waitFor(isSettled, options, "settled");
  }

  /**
   * NVDA has run one of these events.
   * @param names any one of which ends the wait, such as `gainFocus` or `valueChange`
   * @param options from which event on, and for how long
   */
  waitForNvdaEvent(names: readonly string[], options: WaitOptions): Promise<EventOf<"event">> {
    return this.waitFor(nvdaEventNamed(names), options, `NVDA's ${names.join(" or ")}`);
  }

  /** A document's buffer has finished loading. `options` says from which event on, and for how long. */
  waitForBuffer(options: WaitOptions): Promise<EventOf<"buffer">> {
    return this.waitFor(isReadyBuffer, options, "a loaded buffer");
  }

  /**
   * The synthesiser has reached this index, one a `synthSpeak` named. A cancel after that utterance was handed over means it
   * never will, so it rejects. An earlier cancel is not about it: a key cancels the speech in progress before its own.
   * @param index the number the `synthSpeak` gave
   * @param options from which event on, and for how long
   */
  async waitForIndex(index: number, options: WaitOptions): Promise<EventOf<"index">> {
    const earlier = this.history.upTo(options.afterSeq);
    const found = await this.waitFor(indexOrCancel(index, earlier), options, `index ${index}`);
    if (found.type === "cancel") throw new SpeechStreamError(`speech was cancelled before index ${index}`);
    return found;
  }

  /**
   * The first event after `afterSeq` that matches, looking back first: the one waited for may already have arrived.
   * @param match which event ends the wait
   * @param options from which event on, and for how long
   * @param options.afterSeq only a later event counts
   * @param options.timeoutMs how long to wait for one that has not arrived
   * @param what names the awaited thing in the timeout's message
   */
  waitFor<T extends StreamEvent>(match: WaitForMatch<T>, { afterSeq, timeoutMs = this.options.stepTimeoutMs }: WaitOptions, what = "an event"): Promise<T> {
    const seen = matchAfter(afterSeq, match);
    return this.lookBack(seen) ?? this.waiters.wait<T>(seen, timeoutMs, what);
  }

  private lookBack<T extends StreamEvent>(seen: SeenMatch<T>): Promise<T> | undefined {
    try {
      this.assertOpen();
      return this.history.first(seen);
    } catch (error) {
      return Promise.reject(error as Error);
    }
  }

  /**
   * Asks the add-on to take the focus again, which presses nothing: it asks Windows where the focus is and queues that as a
   * `gainFocus`. Resolves with what was found. Only a build whose `hello` says `focusCommand`, with `commands` on.
   * @param timeoutMs how long the answer may take
   */
  async askForFocus(timeoutMs: number = this.options.stepTimeoutMs): Promise<EventOf<"focusRetaken">> {
    this.assertOpen();
    if (this.hello.focusCommand !== true) throw new SpeechStreamError("this build of the add-on takes no question about the focus");
    return this.ask("focus", "focusRetaken", timeoutMs);
  }

  /**
   * Asks where the caret's line and the next one are, what the next one says, and how the focus object stands, which moves
   * and says nothing (A11-1091). Only a build whose `hello` says `nearLine`, with `commands` on.
   * @param timeoutMs how long the answer may take
   */
  async askNear(timeoutMs: number = this.options.stepTimeoutMs): Promise<EventOf<"near">> {
    this.assertOpen();
    if (this.hello.nearLine !== true) throw new SpeechStreamError("this build of the add-on takes no question about what is near");
    return this.ask("near", "near", timeoutMs);
  }

  /**
   * One question with an id of its own, and the event that answers it. It goes behind the keys already asked for: written
   * ahead of them, it would be answered before they are pressed.
   * @param question the message type sent
   * @param answers the event type that answers it
   * @param timeoutMs how long the answer may take
   */
  private ask<T extends "focusRetaken" | "near">(question: "focus" | "near", answers: T, timeoutMs: number): Promise<EventOf<T>> {
    return this.turns.take(() => {
      this.assertOpen();
      const id = ++this.nextId;
      const answer = this.waiters.wait<EventOf<T>>(answerTo(answers, id), timeoutMs, `the answer to ${question} question ${id}`);
      this.socket.write(`${JSON.stringify({ type: question, id })}\n`);
      return answer;
    });
  }

  /** Asks NVDA's main thread for an answer within `timeoutMs`: a frozen NVDA, whose heartbeat still comes, gives none. */
  async ping(timeoutMs: number = this.options.stepTimeoutMs): Promise<void> {
    this.assertOpen();
    const id = ++this.nextPing;
    const answer = this.waiters.wait((event) => event.type === "pong" && event.id === id, timeoutMs, `NVDA's main thread to answer ping ${id}`);
    this.socket.write(`${JSON.stringify({ type: "ping", id })}\n`);
    await answer;
  }

  /** Calls `listener` with every event the add-on sends, heartbeats included, until the returned function is called. */
  onEvent(listener: Listener): OnEventResult {
    return this.listeners.add(listener);
  }

  /** What NVDA said in a `step`, every utterance, in order. Without a step: the last one pressed. */
  phraseLog(step: Step | undefined = this.lastStep): string[] {
    return (step?.utterances ?? []).map((utterance) => utterance.text);
  }

  /** Resolves when NVDA has nothing left to say, within `timeoutMs`. At once when it was already quiet. */
  async waitUntilIdle(timeoutMs: number = this.options.stepTimeoutMs): Promise<void> {
    this.assertOpen();
    if (!this.history.isBusy) return;
    await this.waiters.wait((event) => event.type === "idle", timeoutMs, "idle");
  }

  close(): void {
    this.listeners.clear();
    this.watchdog.stop();
    this.failure ??= new SpeechStreamError("the client is closed");
    this.waiters.rejectAll(this.failure);
    this.socket.destroy();
  }

  /**
   * Gathers what follows our key's gesture until `end` makes the step of it. An error naming the key, or lost events, reject.
   * @param commandId the key's id
   * @param what names the awaited end in the timeout's message
   * @param end makes the step once the event that ends it arrives
   */
  private collectUntil<T>(commandId: number, what: string, end: CollectUntilEnd<T>): Promise<T> {
    return this.waiters.wait<T>(matchStep(commandId, end), this.options.stepTimeoutMs, what);
  }

  private receive(chunk: Buffer): void {
    this.watchdog.heard();
    const lines = this.splitter.push(this.decoder.write(chunk));
    for (const line of lines) this.handleLine(line);
  }

  private handleLine(line: string): void {
    const event = this.readLine(line);
    if (event) this.deliver(event);
  }

  private readLine(line: string): StreamEvent | undefined {
    try {
      return parseEvent(line);
    } catch (error) {
      this.fail(new SpeechStreamError(`malformed line from the add-on: ${(error as Error).message}`));
      return undefined;
    }
  }

  private deliver(event: StreamEvent): void {
    this.history.record(event);
    this.waiters.offer(event);
    this.listeners.notify(event);
  }

  private fail(error: Error): void {
    if (this.failure) return;
    this.failure = error;
    this.listeners.clear();
    this.watchdog.stop();
    this.waiters.rejectAll(error);
    this.socket.destroy();
  }

  private assertOpen(): void {
    if (this.failure) throw this.failure;
  }
}
