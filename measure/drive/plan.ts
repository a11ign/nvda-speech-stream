import type { ReplayPlan, WithName } from "./plan.types.ts";
import type { Part } from "./run.types.ts";

export function parsePlan(text: string): ReplayPlan {
  const value = JSON.parse(text) as Partial<ReplayPlan>;
  if (typeof value.page !== "string" || !Array.isArray(value.parts)) throw new TypeError("a replay plan has a page and parts");
  for (const part of value.parts) {
    if (typeof part?.name !== "string" || !Array.isArray(part.keys) || part.keys.some((k) => !(typeof k === "string" && k.length > 0))) throw new Error("a part has a name and a list of key names");
  }
  return value as ReplayPlan;
}

/** The parts of `plan`. The Tab walk is the one that needs the focus reset first, as the worker does before its first Tab. */
export function toParts(plan: ReplayPlan): Part[] {
  return plan.parts.map((part) => ({ ...part, resetFocusFirst: part.name === "tab-walk" }));
}

/** Letters pressed for the letter sweep of a page not in A11-794's set: heading, link, button, landmark, form field, table, list. */
export const SWEEP_LETTERS = ["h", "k", "b", "d", "f", "t", "l", "e", "x", "g", "n", "c", "i", "v", "m", "o", "r", "s", "u", "w", "z", "a", "j", "p", "q", "y"];

/**
 * Pause-mode parts for a page nobody has recorded: Tab with `NVDA+tab` after each, then down arrows, then letters.
 * @param tabStops how many times Tab is pressed
 * @param downArrows how many times the down arrow is pressed
 * @param letters how many letters of `SWEEP_LETTERS` are pressed, going round again when they run out
 */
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

/**
 * The parts `--parts` names (comma separated), in the plan's order; all of them when it is absent. A name no part has is a mistake, not an empty run.
 * @param parts every part this run has
 * @param option the value of `--parts`
 */
export function chooseParts<T extends WithName>(parts: T[], option: string | undefined): T[] {
  if (option === undefined) return parts;
  const names = option.split(",");
  const unknown = names.filter((name) => parts.every((part) => part.name !== name));
  if (unknown.length > 0) throw new Error(`--parts names no part: ${unknown.join(", ")} (this run has ${parts.map((part) => part.name).join(", ")})`);
  return parts.filter((part) => names.includes(part.name));
}
