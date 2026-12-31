import type { PressOptions, Step } from "../../client/client.types.ts";
import type { StreamEvent } from "../../client/protocol.types.ts";
import type { JsonlLog } from "./log.ts";

/** What the drive needs from the client: the real `SpeechStreamClient` is one, and the tests use a fake. */
export interface DriveClient {
  press(key: string, options?: PressOptions): Promise<Step>;
  waitUntilIdle(timeoutMs?: number): Promise<void>;
  onEvent(listener: (event: StreamEvent) => void): () => void;
}

export interface RunEnvironment {
  client: DriveClient;
  log: JsonlLog;
  readyState: () => Promise<string>;
  sleep: (ms: number) => Promise<void>;
  now: () => number;
  /** Pause mode: nothing is pressed for this long after each `idle`, and speech in it is late. 0 = back to back. */
  pauseMs: number;
  /** The worker's own focus reset, run before a part that needs it (a Tab walk). */
  resetFocus?: () => Promise<unknown>;
  pageLimitMs?: number;
}

export interface LateUtterance {
  text: string;
  /** Milliseconds after the step's `idle`, on the add-on's clock. */
  afterIdleMs: number;
}

export interface StepRecord {
  page: string;
  part: string;
  index: number;
  key: string;
  settleMs: number;
  policy: "idle" | "page";
  /** The key is not in the policy table, so it ended at 500 ms: the results name it. */
  named: boolean;
  utterances: string[];
  cancels: number;
  durationMs: number;
  late: LateUtterance[];
  pageWait?: { ok: boolean; waitedMs: number; lastState?: string; };
  error?: string;
}

export interface Part {
  name: string;
  keys: string[];
  /** Reset the document's focus the way the worker does before this part's first key. */
  resetFocusFirst?: boolean;
}

export interface PartResult {
  page: string;
  part: string;
  steps: StepRecord[];
  /** The part stopped at this step because the client failed. A page wait that ran out, or one step that timed out, does not stop it. */
  abortedAt: number | null;
}

/** Where in a run a step is. */
export interface StepPlace {
  page: string;
  part: string;
  index: number;
}
