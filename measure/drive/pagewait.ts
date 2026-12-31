import type { PageLook, PageWaitEnvironment, PageWaitResult } from "./pagewait.types.ts";
import { PAGE_LIMIT_MS, PAGE_QUIET_MS } from "./policy.ts";

/**
 * The page wait: `complete`, then `quietMs` with NVDA quiet, then `complete` still. A wait that runs out is a failed step, never a
 * silent one: the caller records it. A page that is `complete` when the key was pressed (Enter that did nothing) costs one quiet window.
 * @param environment the page, NVDA and the clock, with the limits of the wait
 */
export async function waitForPage(environment: PageWaitEnvironment): Promise<PageWaitResult> {
  const limit = environment.limitMs ?? PAGE_LIMIT_MS;
  const started = environment.now();
  let look: PageLook = { isDone: false, lastState: "unknown" };
  while (!look.isDone && environment.now() - started < limit) look = await lookAtPage(environment, started);
  if (look.isDone) return { ok: true, waitedMs: environment.now() - started };
  return { ok: false, reason: "timeout", waitedMs: environment.now() - started, lastState: look.lastState };
}

/**
 * One round of the wait on `environment` that began at `started`. When NVDA never goes quiet (or the client fails) the page is not done, however
 * complete it says it is: the limit ends the wait.
 */
async function lookAtPage(environment: PageWaitEnvironment, started: number): Promise<PageLook> {
  const before = await readState(environment);
  if (before !== "complete") return waitToLookAgain(environment, before);
  await environment.sleep(environment.quietMs ?? PAGE_QUIET_MS);
  const left = Math.max(1, (environment.limitMs ?? PAGE_LIMIT_MS) - (environment.now() - started));
  if (!(await isQuietWithin(environment, left))) return waitToLookAgain(environment, "complete, but NVDA never went quiet");
  const after = await readState(environment);
  return { isDone: after === "complete", lastState: after };
}

async function readState(environment: PageWaitEnvironment): Promise<string> {
  try {
    return await environment.readyState();
  } catch {
    return "unreadable";
  }
}

async function isQuietWithin(environment: PageWaitEnvironment, timeoutMs: number): Promise<boolean> {
  try {
    await environment.settle(timeoutMs);
    return true;
  } catch {
    return false;
  }
}

async function waitToLookAgain(environment: PageWaitEnvironment, lastState: string): Promise<PageLook> {
  await environment.sleep(environment.pollMs ?? 50);
  return { isDone: false, lastState };
}
