import type { Part, PartResult, RunEnvironment, StepPlace, StepRecord } from "./run.types.ts";
import { StepRecording } from "./step-recording.ts";

export const PAUSE_MS = 750;

/**
 * Runs a part's keys in order. Stops when the client itself fails (closed, half open, timed out): a later key would only repeat the error.
 * @param environment the client, the page, the log and the clock
 * @param page which page the steps are recorded under
 * @param part the keys, and whether the focus is reset before them
 */
export async function runPart(environment: RunEnvironment, page: string, part: Part): Promise<PartResult> {
  if (part.resetFocusFirst && environment.resetFocus) environment.log.write("resetFocus", { page, part: part.name, result: await resetFocus(environment) });
  return pressKeys(environment, page, part);
}

async function resetFocus(environment: RunEnvironment): Promise<unknown> {
  try {
    return await environment.resetFocus?.();
  } catch (error) {
    return { error: (error as Error).message };
  }
}

async function pressKeys(environment: RunEnvironment, page: string, part: Part): Promise<PartResult> {
  const steps: StepRecord[] = [];
  for (const [index, key] of part.keys.entries()) {
    steps.push(await runStep(environment, { page, part: part.name, index }, key));
    if (isClientFailing(steps)) return { page, part: part.name, steps, abortedAt: index };
  }
  return { page, part: part.name, steps, abortedAt: null };
}

/**
 * Whether the last of `steps` ends the part. One step that never went quiet (a key that starts a long read) is a failed step, and the next key goes on. A closed or half-open
 * socket, or a second step in a row that timed out, is the client failing: a later key would only repeat the error.
 */
function isClientFailing(steps: StepRecord[]): boolean {
  const last = steps.at(-1);
  if (!last?.error || last.pageWait) return false;
  return !isTimedOut(last) || isTimedOut(steps.at(-2));
}

function isTimedOut(record: StepRecord | undefined): boolean {
  return /timed out after/.test(record?.error ?? "");
}

/**
 * One key under the policy, then the pause. A step that fails is recorded with its error and returned: the caller decides whether to go on.
 * @param environment the client, the page, the log and the clock
 * @param place the page, part and position the step is recorded under
 * @param key named the way NVDA names it
 */
export async function runStep(environment: RunEnvironment, place: StepPlace, key: string): Promise<StepRecord> {
  return new StepRecording(environment, place, key).run();
}
