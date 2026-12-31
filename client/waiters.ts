import type { Leave, Outcome, Settle, Waiter, WaitLimit, WaitMatch } from "./client.types.ts";
import { SpeechStreamError } from "./errors.ts";
import type { StreamEvent } from "./protocol.types.ts";

/** The waits that are still open, each ended by an event, its timeout or a failure of the stream. */
export class Waiters {
  private readonly waiting = new Set<Waiter>();

  /** Resolves with what `match` makes of the first event it accepts. `what` names the wait in the error after `timeoutMs`. */
  wait<T = StreamEvent>(match: WaitMatch<T>, timeoutMs: number, what: string): Promise<T> {
    return new Promise<T>((resolve, reject) => this.add(match, { timeoutMs, what }, { resolve, reject }));
  }

  /** Shows `event` to every wait that was open when it arrived. */
  offer(event: StreamEvent): void {
    const open = [...this.waiting];
    for (const waiter of open) waiter.accept(event);
  }

  /** Ends every open wait with `error`. */
  rejectAll(error: Error): void {
    const open = [...this.waiting];
    for (const waiter of open) waiter.reject(error);
  }

  /** Keeps a wait open until `match`, `limit` or a failure ends it, and passes the end on to `outcome`. */
  private add<T>(match: WaitMatch<T>, limit: WaitLimit, outcome: Outcome<T>): void {
    const timer = setTimeout(() => settle(new SpeechStreamError(`timed out after ${limit.timeoutMs} ms waiting for ${limit.what}`)), limit.timeoutMs);
    const settle = settlerFor(outcome, () => {
      clearTimeout(timer);
      this.waiting.delete(waiter);
    });
    const waiter: Waiter = { accept: (event) => tryMatch(event, match, settle), reject: (error) => settle(error) };
    this.waiting.add(waiter);
  }
}

/** A function that ends one wait: it calls `leave`, then resolves or rejects `outcome`. */
function settlerFor<T>(outcome: Outcome<T>, leave: Leave): Settle<T> {
  return (error, value) => {
    leave();
    if (error) outcome.reject(error);
    else outcome.resolve(value as T);
  };
}

/** Whether `event` ended the wait: `match` accepted it, or threw, which `settle` then passes on. */
function tryMatch<T>(event: StreamEvent, match: WaitMatch<T>, settle: Settle<T>): boolean {
  try {
    return settleIfMatched(match(event), settle);
  } catch (error) {
    settle(error as Error);
    return true;
  }
}

/** Ends the wait with `result` through `settle`, unless `result` is `undefined` or `false`: "not this event". */
function settleIfMatched<T>(result: T | boolean | undefined, settle: Settle<T>): boolean {
  if (result === undefined || result === false) return false;
  settle(undefined, result as T);
  return true;
}
