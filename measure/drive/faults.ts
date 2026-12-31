import { FaultInjection } from "./fault-injection.ts";
import type { ClassifyResult, ClosableClient, Counted, FaultEnvironment, FaultKind, FaultResult, FaultTrial, Observed, StepOutcome, Via, WithOutcomeVia } from "./faults.types.ts";

/** How many times each fault runs on one box (the plan's table). A silent fault is always run in full. */
export const FAULT_TIMES: Record<FaultKind, number> = { kill: 3, restart: 3, cut: 5, stall: 5, "suspend-before-key": 3, "suspend-on-gesture": 3, "suspend-after-utterance": 3 };
export const SUSPEND_WATCH_MS = 15_000;

/**
 * Runs one trial of one fault against one step, then puts things back and measures the recovery.
 * @param environment the client, proxy and helper the trial works through
 * @param fault what goes wrong
 * @param trial its number, from 1
 */
export async function runFault(environment: FaultEnvironment, fault: FaultKind, trial: number): Promise<FaultResult> {
  const observed = await observeFault(environment, { fault, trial });
  const result = judge(environment, { fault, trial }, observed);
  result.recoveredMs = await recover(environment, fault);
  environment.log.write("faultResult", { ...result });
  return result;
}

/**
 * Breaks things around one step of `environment`, as `fault` says, and keeps what the step did; `trial` is logged.
 * A fault that is still being applied finishes before anything is judged.
 */
async function observeFault(environment: FaultEnvironment, { fault, trial }: FaultTrial): Promise<Observed> {
  environment.proxy.heal();
  const client = await environment.connect();
  const injection = new FaultInjection(environment, fault, trial);
  const step = await pressUnderFault(environment, client, injection);
  await injection.finished();
  const isUnconfirmed = await releaseSuspension(environment, fault, injection);
  client.close();
  return { step, injection, isUnconfirmed };
}

async function pressUnderFault(environment: FaultEnvironment, client: ClosableClient, injection: FaultInjection): Promise<StepOutcome> {
  const disarm = injection.arm(client);
  try {
    if (injection.fault === "suspend-before-key") await injection.fire();
    return await pressStep(environment, client);
  } catch (error) {
    return { error: (error as Error).message, content: null, failedAt: environment.now() };
  } finally {
    disarm();
  }
}

async function pressStep(environment: FaultEnvironment, client: ClosableClient): Promise<StepOutcome> {
  const step = await client.press(environment.key, { settleMs: environment.settleMs });
  return { error: null, content: step.utterances.map((u) => u.text), failedAt: null };
}

function judge(environment: FaultEnvironment, { fault, trial }: FaultTrial, { step, injection, isUnconfirmed }: Observed): FaultResult {
  const { error, content, failedAt } = step;
  const verdict = classify({ error, content }, environment.clean);
  const counted: Counted = isUnconfirmed
    ? { outcome: "uncounted", via: null, secondsToDetect: null }
    : { ...verdict, secondsToDetect: injection.secondsUntil(failedAt) };
  const result: FaultResult = { fault, trial, ...counted, content, error, recoveredMs: null };
  if (isUnconfirmed) result.note = `Windows did not report the main thread as suspended (${injection.waitReason()})`;
  return result;
}

/**
 * Detected: the client reported an error. Silent: the step finished normally but its utterances are none of the clean runs'.
 * No effect: it finished normally with the same content as a clean run. Not detected is never "no effect" by default.
 * @param result the step's error, or what it said
 * @param clean the utterance lists of the clean runs
 */
export function classify(result: ClassifyResult, clean: string[][]): WithOutcomeVia {
  if (result.error !== null) return { outcome: "detected", via: viaOf(result.error) };
  const isSame = clean.some((run) => run.length === result.content?.length && run.every((text, i) => text === result.content?.[i]));
  return { outcome: isSame ? "no-effect" : "silent", via: null };
}

/** Which of the client's three checks an error came from, told by its `message`. */
export function viaOf(message: string): Via {
  if (/half open/.test(message)) return "heartbeat";
  if (/timed out after/.test(message)) return "step timeout";
  if (/closed|socket error|cannot connect/.test(message)) return "closed socket";
  return "error event";
}

/**
 * A suspended thread is watched for longer than the step timeout, then resumed. Returns true when Windows never confirmed the suspension.
 * @param environment where the watch is slept and the thread resumed
 * @param fault only the suspend faults have a thread to resume
 * @param injection what Windows answered when the thread was suspended
 */
async function releaseSuspension(environment: FaultEnvironment, fault: FaultKind, injection: FaultInjection): Promise<boolean> {
  if (!fault.startsWith("suspend")) return false;
  await environment.sleep(environment.suspendWatchMs ?? SUSPEND_WATCH_MS);
  await resume(environment);
  return !injection.isConfirmed();
}

async function resume(environment: FaultEnvironment): Promise<void> {
  try {
    await environment.helper.resumeMain();
  } catch (error) {
    environment.log.write("resumeError", { message: (error as Error).message });
  }
}

/**
 * After a fault: put NVDA and the socket back if the fault broke them, then time how long a new client takes to read a step.
 * @param environment the proxy to heal, the helper and the way to connect
 * @param fault a `kill` leaves NVDA to be started again
 */
async function recover(environment: FaultEnvironment, fault: FaultKind): Promise<number | null> {
  const started = environment.now();
  environment.proxy.heal();
  if (fault === "kill") await restart(environment);
  return timeUntilReadable(environment, started);
}

async function restart(environment: FaultEnvironment): Promise<void> {
  try {
    await environment.helper.restartNvda();
  } catch (error) {
    environment.log.write("restartError", { message: (error as Error).message });
  }
}

async function timeUntilReadable(environment: FaultEnvironment, started: number): Promise<number | null> {
  const limit = environment.recoverLimitMs ?? 60_000;
  while (environment.now() - started < limit) {
    const took = await readAgain(environment, started);
    if (took !== null) return took;
  }
  return null;
}

/** Milliseconds since `started` when a new client of `environment` read a step, or null, after a pause, when it could not. */
async function readAgain(environment: FaultEnvironment, started: number): Promise<number | null> {
  try {
    const client = await environment.connect();
    return await readAndClose(environment, client, started);
  } catch {
    await environment.sleep(500);
    return null;
  }
}

async function readAndClose(environment: FaultEnvironment, client: ClosableClient, started: number): Promise<number> {
  try {
    await client.press(environment.key, { settleMs: environment.settleMs });
    return environment.now() - started;
  } finally {
    client.close();
  }
}
