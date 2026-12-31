import { SpeechStreamError } from "./errors.ts";

export const SETTLE_MS_MAX = 5000;

/** The error for a `settleMs` the add-on would not take, or `undefined` when it is one it takes or none was given. */
export function settleRefusal(settleMs: number | undefined): SpeechStreamError | undefined {
  if (settleMs === undefined || isSettleWindow(settleMs)) return undefined;
  return new SpeechStreamError(`settleMs is a whole number from 0 to ${SETTLE_MS_MAX}, got ${String(settleMs)}`);
}

/** Whether `settleMs` is a whole number in the range the add-on takes. */
function isSettleWindow(settleMs: number): boolean {
  return Number.isSafeInteger(settleMs) && settleMs >= 0 && settleMs <= SETTLE_MS_MAX;
}
