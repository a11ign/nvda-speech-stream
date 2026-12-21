import type { PressOptions, Step } from "../../client/client.ts";
import type { EventOf, StreamEvent } from "../../client/protocol.ts";
import type { JsonlLog } from "./log.ts";
import { waitForPage } from "./pagewait.ts";
import { policyFor } from "./policy.ts";

export const PAUSE_MS = 750;

/** What the drive needs from the client: the real `SpeechStreamClient` is one, and the tests use a fake. */
export interface DriveClient {
  press(key: string, options?: PressOptions): Promise<Step>;
  waitUntilIdle(timeoutMs?: number): Promise<void>;
  onEvent(listener: (event: StreamEvent) => void): () => void;
}

export interface RunEnv {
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
  pageWait?: { ok: boolean; waitedMs: number; lastState?: string };
  error?: string;
}

export interface Part {
  name: string;
  keys: string[];
  /** Reset the document's focus the way the worker does before this part's first key. */
  resetFocusFirst?: boolean;
}

/** One key under the policy, then the pause. A step that fails is recorded with its error and returned: the caller decides whether to go on. */
export async function runStep(env: RunEnv, page: string, part: string, index: number, key: string): Promise<StepRecord> {
  const policy = policyFor(key);
  const record: StepRecord = { page, part, index, key, settleMs: policy.settleMs, policy: policy.kind, named: policy.kind === "idle" && policy.named, utterances: [], cancels: 0, durationMs: 0, late: [] };
  try {
    env.log.write("key", { page, part, index, key, settleMs: policy.settleMs });
    const step = await env.client.press(key, { settleMs: policy.settleMs });
    record.utterances = step.utterances.map((u) => u.text);
    record.cancels = step.cancels;
    record.durationMs = step.durationMs;
    if (policy.kind === "page") {
      const wait = await waitForPage({ readyState: env.readyState, settle: (t) => env.client.waitUntilIdle(t), sleep: env.sleep, now: env.now, limitMs: env.pageLimitMs });
      record.pageWait = wait.ok ? { ok: true, waitedMs: wait.waitedMs } : { ok: false, waitedMs: wait.waitedMs, lastState: wait.lastState };
      if (!wait.ok) record.error = `page wait ran out after ${wait.waitedMs} ms (readyState ${wait.lastState})`;
    }
    if (env.pauseMs > 0) record.late = await pause(env, step.idle);
  } catch (error) {
    record.error = (error as Error).message;
  }
  env.log.write("step", { ...record });
  return record;
}

/** Presses nothing for `pauseMs` after an idle. Every utterance that arrives is late: the step said it was done. */
async function pause(env: RunEnv, idle: EventOf<"idle">): Promise<LateUtterance[]> {
  const late: LateUtterance[] = [];
  const stop = env.client.onEvent((event) => {
    if (event.type === "speech" && event.t >= idle.t) late.push({ text: event.text, afterIdleMs: Math.round((event.t - idle.t) * 10) / 10 });
  });
  try {
    await env.sleep(env.pauseMs);
  } finally {
    stop();
  }
  return late;
}

export interface PartResult {
  page: string;
  part: string;
  steps: StepRecord[];
  /** The part stopped at this step because the client failed. A page wait that ran out, or one step that timed out, does not stop it. */
  abortedAt: number | null;
}

/** Runs a part's keys in order. Stops when the client itself fails (closed, half open, timed out): a later key would only repeat the error. */
export async function runPart(env: RunEnv, page: string, part: Part): Promise<PartResult> {
  const steps: StepRecord[] = [];
  if (part.resetFocusFirst && env.resetFocus) env.log.write("resetFocus", { page, part: part.name, result: await env.resetFocus().catch((e) => ({ error: (e as Error).message })) });
  let timedOutBefore = false;
  for (const [index, key] of part.keys.entries()) {
    const record = await runStep(env, page, part.name, index, key);
    steps.push(record);
    // One step that never went quiet (a key that starts a long read) is a failed step, and the next key goes on. A closed or half-open
    // socket, or a second step in a row that timed out, is the client failing: a later key would only repeat the error.
    const timedOut = /timed out after/.test(record.error ?? "");
    if (record.error && !record.pageWait && !(timedOut && !timedOutBefore)) return { page, part: part.name, steps, abortedAt: index };
    timedOutBefore = timedOut;
  }
  return { page, part: part.name, steps, abortedAt: null };
}
