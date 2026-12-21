import type { Part } from "./run.ts";

/** A replay plan: the keys guidepup pressed on one page, in parts. Written by `measure/drive_compare.py plans`, read here. Never committed. */
export interface ReplayPlan {
  page: string;
  parts: { name: string; keys: string[] }[];
}

export function parsePlan(text: string): ReplayPlan {
  const value = JSON.parse(text) as Partial<ReplayPlan>;
  if (typeof value.page !== "string" || !Array.isArray(value.parts)) throw new Error("a replay plan has a page and parts");
  for (const part of value.parts) {
    if (typeof part?.name !== "string" || !Array.isArray(part.keys) || !part.keys.every((k) => typeof k === "string" && k.length > 0)) throw new Error("a part has a name and a list of key names");
  }
  return value as ReplayPlan;
}

/** The Tab walk is the part that needs the focus reset first, as the worker does before its first Tab. */
export function toParts(plan: ReplayPlan): Part[] {
  return plan.parts.map((part) => ({ ...part, resetFocusFirst: part.name === "tab-walk" }));
}

/** Letters pressed for the letter sweep of a page not in A11-794's set: heading, link, button, landmark, form field, table, list. */
export const SWEEP_LETTERS = ["h", "k", "b", "d", "f", "t", "l", "e", "x", "g", "n", "c", "i", "v", "m", "o", "r", "s", "u", "w", "z", "a", "j", "p", "q", "y"];

/** Pause-mode parts for a page nobody has recorded: Tab with `NVDA+tab` after each, then down arrows, then letters. */
export function generatedParts(tabStops: number, downArrows = 100, letters = 60): Part[] {
  const tabs = Array.from({ length: tabStops }, () => ["tab", "NVDA+tab"]).flat();
  const down = Array.from({ length: downArrows }, () => "downArrow");
  const sweep = Array.from({ length: letters }, (_, i) => SWEEP_LETTERS[i % SWEEP_LETTERS.length] as string);
  return [
    { name: "tab-walk", keys: tabs, resetFocusFirst: true },
    { name: "down-arrows", keys: down },
    { name: "letters", keys: sweep },
  ];
}
