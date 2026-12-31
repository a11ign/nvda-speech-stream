import type { Socket } from "node:net";
import type { StringDecoder } from "node:string_decoder";

import type { SpeechStreamError } from "./errors.ts";
import type { LineSplitter } from "./protocol.ts";
import type { EventOf, StreamEvent } from "./protocol.types.ts";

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
export type Said = Pick<Step, "commandId" | "gesture" | "utterances" | "cancels">;

/** One key up to `scriptDone`: what NVDA said while its script ran. Each utterance's `trigger` says what caused it. */
export interface ScriptStep extends Said {
  done: EventOf<"scriptDone">;
}

export interface WaitOptions {
  /** Only an event with a higher `seq` counts, whether it has already arrived or not. */
  afterSeq: number;
  timeoutMs?: number;
}

export interface Waiter {
  /** Returns true when `event` settled this waiter, which is then removed. */
  accept(event: StreamEvent): boolean;
  reject(error: Error): void;
}

export type Listener = (event: StreamEvent) => void;

export type WithEventExtra = { event: EventOf<"hello">; extra: string[]; };

export type WaitForMatch<T extends StreamEvent> = (event: StreamEvent) => event is T;

export type OnEventResult = () => void;

export type CollectUntilEnd<T> = (event: StreamEvent, said: Said) => T | undefined;

export type WaitMatch<T> = (event: StreamEvent) => T | boolean | undefined;

/** What reads the lines of a connection, from the first one on. */
export interface HelloSource {
  socket: Socket;
  splitter: LineSplitter;
  decoder: StringDecoder;
}

/** A connection that has said its hello. */
export interface Stream extends HelloSource {
  hello: EventOf<"hello">;
}

/** `extra` holds the lines that came in with the hello, still to be read. `options` has every default filled in. */
export type OpenedStream = { stream: Stream; extra: string[]; options: Required<ConnectOptions>; };

export type HelloDone = (result: { error?: Error; value?: WithEventExtra; }) => void;

export type Act<T> = () => Promise<T>;

export type AnswerType = "focusRetaken" | "near";

export type WaitLimit = { timeoutMs: number; what: string; };

export type Outcome<T> = { resolve: (value: T) => void; reject: (error?: Error) => void; };

export type Settle<T> = (error?: Error, value?: T) => void;

export type HelloLines = { first: string; extra: string[]; };

export type Leave = () => void;

export type SeenMatch<T> = (event: StreamEvent) => T | undefined;

export type OnSilence = (error: SpeechStreamError) => void;
