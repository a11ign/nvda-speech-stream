export interface PageWaitEnvironment {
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

export type PageWaitResult = { ok: true; waitedMs: number; } | { ok: false; reason: "timeout"; waitedMs: number; lastState: string; };

export interface PageLook {
  isDone: boolean;
  lastState: string;
}
