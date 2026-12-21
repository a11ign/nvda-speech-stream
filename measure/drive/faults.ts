import type { StreamEvent } from "../../client/protocol.ts";
import type { Helper } from "./helper.ts";
import type { JsonlLog } from "./log.ts";
import type { DriveClient } from "./run.ts";
import type { FaultProxy } from "./proxy.ts";

export type FaultKind = "kill" | "restart" | "cut" | "stall" | "suspend-before-key" | "suspend-on-gesture" | "suspend-after-utterance";
export type Via = "closed socket" | "heartbeat" | "step timeout" | "error event";
export type Outcome = "detected" | "silent" | "no-effect" | "uncounted";

/** How many times each fault runs on one box (the plan's table). A silent fault is always run in full. */
export const FAULT_TIMES: Record<FaultKind, number> = { kill: 3, restart: 3, cut: 5, stall: 5, "suspend-before-key": 3, "suspend-on-gesture": 3, "suspend-after-utterance": 3 };
export const SUSPEND_WATCH_MS = 15_000;

/** Which of the client's three checks an error came from. */
export function viaOf(message: string): Via {
  if (/half open/.test(message)) return "heartbeat";
  if (/timed out after/.test(message)) return "step timeout";
  if (/closed|socket error|cannot connect/.test(message)) return "closed socket";
  return "error event";
}

/**
 * Detected: the client reported an error. Silent: the step finished normally but its utterances are none of the clean runs'.
 * No effect: it finished normally with the same content as a clean run. Not detected is never "no effect" by default.
 */
export function classify(result: { error: string | null; content: string[] | null }, clean: string[][]): { outcome: Outcome; via: Via | null } {
  if (result.error !== null) return { outcome: "detected", via: viaOf(result.error) };
  const same = clean.some((run) => run.length === result.content?.length && run.every((text, i) => text === result.content?.[i]));
  return { outcome: same ? "no-effect" : "silent", via: null };
}

export interface FaultEnv {
  connect: () => Promise<DriveClient & { close(): void }>;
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

interface Applied {
  faultAt: number | null;
  suspended: { confirmed: boolean; waitReason: string } | null;
  fired: Promise<void> | null;
}

/** Applies the fault once, however often it is asked. What it did is kept in `state`. */
function applier(env: FaultEnv, fault: FaultKind, trial: number, state: Applied): () => Promise<void> {
  return () => {
    state.fired ??= (async () => {
      state.faultAt = env.now();
      env.log.write("fault", { fault, trial });
      if (fault === "kill") await env.helper.killNvda();
      else if (fault === "restart") await env.helper.restartNvda();
      else if (fault === "cut") env.proxy.cut();
      else if (fault === "stall") env.proxy.stall();
      else state.suspended = await env.helper.suspendMain();
    })().catch((error) => env.log.write("faultError", { fault, trial, message: (error as Error).message }));
    return state.fired;
  };
}

/** Fires the fault when the step reaches its trigger: our key's `gesture`, or, for `suspend-after-utterance`, its first utterance. */
function armTrigger(client: DriveClient, fault: FaultKind, state: Applied, fire: () => Promise<void>): () => void {
  if (fault === "suspend-before-key") return () => undefined;
  const trigger = fault === "suspend-after-utterance" ? "speech" : "gesture";
  let commandSeen = false;
  return client.onEvent((event: StreamEvent) => {
    if (event.type === "gesture" && event.commandId !== null) commandSeen = true;
    if (commandSeen && !state.fired && event.type === trigger) void fire();
  });
}

/** Runs one trial of one fault against one step, then puts things back and measures the recovery. */
export async function runFault(env: FaultEnv, fault: FaultKind, trial: number): Promise<FaultResult> {
  env.proxy.heal();
  const client = await env.connect();
  // One object, so that what the closures set is what the code below reads (a plain `let` is narrowed to its first value).
  const state: Applied = { faultAt: null, suspended: null, fired: null };
  const fire = applier(env, fault, trial, state);
  const stop = armTrigger(client, fault, state, fire);
  let error: string | null = null;
  let content: string[] | null = null;
  let failedAt: number | null = null;
  try {
    if (fault === "suspend-before-key") await fire();
    const step = await client.press(env.key, { settleMs: env.settleMs });
    content = step.utterances.map((u) => u.text);
  } catch (e) {
    error = (e as Error).message;
    failedAt = env.now();
  } finally {
    stop();
  }
  await state.fired; // a fault that is still being applied finishes before anything is judged
  const unconfirmed = await releaseSuspension(env, fault, state);
  client.close();
  const verdict = classify({ error, content }, env.clean);
  const counted = !unconfirmed && failedAt !== null && state.faultAt !== null;
  const result: FaultResult = {
    fault, trial,
    outcome: unconfirmed ? "uncounted" : verdict.outcome,
    via: unconfirmed ? null : verdict.via,
    secondsToDetect: counted ? Math.round((((failedAt as number) - (state.faultAt as number)) / 1000) * 100) / 100 : null,
    content, error,
    recoveredMs: null,
  };
  if (unconfirmed) result.note = `Windows did not report the main thread as suspended (${state.suspended?.waitReason ?? "no answer"})`;
  result.recoveredMs = await recover(env, fault);
  env.log.write("faultResult", { ...result });
  return result;
}

/** A suspended thread is watched for longer than the step timeout, then resumed. Returns true when Windows never confirmed the suspension. */
async function releaseSuspension(env: FaultEnv, fault: FaultKind, state: Applied): Promise<boolean> {
  if (!fault.startsWith("suspend")) return false;
  await env.sleep(env.suspendWatchMs ?? SUSPEND_WATCH_MS);
  await env.helper.resumeMain().catch((e) => env.log.write("resumeError", { message: (e as Error).message }));
  return !state.suspended?.confirmed;
}

/** After a fault: put NVDA and the socket back if the fault broke them, then time how long a new client takes to read a step. */
async function recover(env: FaultEnv, fault: FaultKind): Promise<number | null> {
  const started = env.now();
  const limit = env.recoverLimitMs ?? 60_000;
  env.proxy.heal();
  if (fault === "kill") await env.helper.restartNvda().catch((e) => env.log.write("restartError", { message: (e as Error).message }));
  while (env.now() - started < limit) {
    try {
      const client = await env.connect();
      try {
        await client.press(env.key, { settleMs: env.settleMs });
        return env.now() - started;
      } finally {
        client.close();
      }
    } catch {
      await env.sleep(500);
    }
  }
  return null;
}
