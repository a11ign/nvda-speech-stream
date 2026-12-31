import type { FaultInjection } from "./fault-injection.ts";
import type { JsonlLog } from "./log.ts";
import type { FaultProxy } from "./proxy.ts";
import type { DriveClient } from "./run.types.ts";
import type { Helper } from "./tcp-helper.types.ts";

export type FaultKind = "kill" | "restart" | "cut" | "stall" | "suspend-before-key" | "suspend-on-gesture" | "suspend-after-utterance";

export type Via = "closed socket" | "heartbeat" | "step timeout" | "error event";

export type Outcome = "detected" | "silent" | "no-effect" | "uncounted";

export type ClosableClient = DriveClient & { close(): void; };

export interface FaultEnvironment {
  connect: () => Promise<ClosableClient>;
  proxy: FaultProxy;
  helper: Helper;
  log: JsonlLog;
  sleep: (ms: number) => Promise<void>;
  now: () => number;
  key: string;
  settleMs: number;
  /** The utterance lists of clean runs of this step, taken just before. */
  clean: string[][];
  suspendWatchMs?: number;
  recoverLimitMs?: number;
}

export interface FaultResult {
  fault: FaultKind;
  trial: number;
  outcome: Outcome;
  via: Via | null;
  secondsToDetect: number | null;
  content: string[] | null;
  error: string | null;
  /** Windows said the thread was not suspended: the trial does not count. */
  note?: string;
  /** Milliseconds until a new client connected and read a step again, or null if it never did within the limit. */
  recoveredMs: number | null;
}

export interface Suspended {
  confirmed: boolean;
  waitReason: string;
}

export type ArmTriggerResult = () => void;

export type ClassifyResult = { error: string | null; content: string[] | null; };

export type WithOutcomeVia = { outcome: Outcome; via: Via | null; };

export interface FaultTrial {
  fault: FaultKind;
  trial: number;
}

export interface StepOutcome extends ClassifyResult {
  /** When the step failed, or null if it did not. */
  failedAt: number | null;
}

export interface Observed {
  step: StepOutcome;
  injection: FaultInjection;
  isUnconfirmed: boolean;
}

/** What a result says of the fault's effect: nothing when the trial is not counted. */
export type Counted = WithOutcomeVia & { secondsToDetect: number | null; };
