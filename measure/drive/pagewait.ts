import { PAGE_LIMIT_MS, PAGE_QUIET_MS } from "./policy.ts";

export interface PageWaitEnv {
  /** `document.readyState` of the page's own frame, or a rejection when CDP cannot answer. */
  readyState: () => Promise<string>;
  /** Resolves when NVDA has nothing left to say (the client's `waitUntilIdle`). */
  settle: (timeoutMs: number) => Promise<void>;
  sleep: (ms: number) => Promise<void>;
  now: () => number;
  quietMs?: number;
  limitMs?: number;
  pollMs?: number;
}

export type PageWaitResult = { ok: true; waitedMs: number } | { ok: false; reason: "timeout"; waitedMs: number; lastState: string };

/**
 * The page wait: `complete`, then `quietMs` with NVDA quiet, then `complete` still. A wait that runs out is a failed step, never a
 * silent one: the caller records it. A page that is `complete` when the key was pressed (Enter that did nothing) costs one quiet window.
 */
export async function waitForPage(env: PageWaitEnv): Promise<PageWaitResult> {
  const quiet = env.quietMs ?? PAGE_QUIET_MS;
  const limit = env.limitMs ?? PAGE_LIMIT_MS;
  const poll = env.pollMs ?? 50;
  const started = env.now();
  let last = "unknown";
  const read = async (): Promise<string> => (last = await env.readyState().catch(() => "unreadable"));
  while (env.now() - started < limit) {
    if ((await read()) === "complete") {
      await env.sleep(quiet);
      const left = Math.max(1, limit - (env.now() - started));
      await env.settle(left).catch(() => undefined); // a settle that runs out shows as the limit below
      if ((await read()) === "complete") return { ok: true, waitedMs: env.now() - started };
    } else {
      await env.sleep(poll);
    }
  }
  return { ok: false, reason: "timeout", waitedMs: env.now() - started, lastState: last };
}
