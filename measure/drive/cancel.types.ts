import type { JsonlLog } from "./log.ts";
import type { DriveClient } from "./run.types.ts";
import type { Helper } from "./tcp-helper.types.ts";

export type CancelWay = "client" | "sendinput" | "none";

export interface CancelClient extends DriveClient {
  sendKey(key: string): number;
}

export interface CancelEnvironment {
  client: CancelClient;
  helper: Helper;
  log: JsonlLog;
  sleep: (ms: number) => Promise<void>;
  now: () => number;
  /** The long read: `NVDA+downArrow` (say all). */
  longKey?: string;
  watchMs?: number;
}

export interface KeyPress {
  way: CancelWay;
  key: string;
}

/** Which trial: the key, how it is pressed, and its number in the series. */
export interface TrialId extends KeyPress {
  trial: number;
}

export interface CancelTrial extends TrialId {
  /** A `cancel` event came after the key. */
  cancelled: boolean;
  /** The add-on's milliseconds from the key's `gesture` to the `cancel`. */
  cancelMs: number | null;
  /** The `cancel` came before any speech the key caused. Null when nothing was cancelled or nothing was said. */
  beforeNewSpeech: boolean | null;
  note?: string;
}

export type StartLongReadResult = { done: Promise<unknown>; speaking: boolean; };
