/** How each key's step ends (A11-799). One table: the drive asks it before every key, and the tests read it. */

import type { Policy } from "./policy.types.ts";

export const FAST_SETTLE_MS = 250;
export const OTHER_SETTLE_MS = 500;
export const PAGE_QUIET_MS = 500;
export const PAGE_LIMIT_MS = 30_000;

const ARROWS = new Set(["uparrow", "downarrow", "leftarrow", "rightarrow"]);
const PAGE_KEYS = new Set(["enter", "control+home", "control+end", "nvda+f5"]);

/** Policy for a `key` named the way NVDA names it (`tab`, `shift+h`, `NVDA+tab`, `control+home`). Case does not matter. */
export function policyFor(key: string): Policy {
  const name = key.trim().toLowerCase();
  if (PAGE_KEYS.has(name)) return { kind: "page", settleMs: OTHER_SETTLE_MS };
  if (isFastKey(name)) return { kind: "idle", settleMs: FAST_SETTLE_MS, named: false };
  return { kind: "idle", settleMs: OTHER_SETTLE_MS, named: true };
}

/** Whether the lower-case `name` is in the fast row. `shift+tab` and `shift+<arrow>` are in it too: the shift is part of the step, not a different kind of key. */
function isFastKey(name: string): boolean {
  const bare = name.startsWith("shift+") ? name.slice("shift+".length) : name;
  return bare === "tab" || name === "nvda+tab" || ARROWS.has(bare) || /^[a-z]$/.test(bare);
}

/** Opening a page is not a key: it always waits for the page. */
export const OPEN_PAGE: Policy = { kind: "page", settleMs: OTHER_SETTLE_MS };
