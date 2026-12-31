import type { Act } from "./client.types.ts";

/** Runs what it is given one at a time, in the order given. A failure does not stop the ones behind it. */
export class Turns {
  private last: Promise<unknown> = Promise.resolve();

  /** Runs `act` once everything taken before it has ended, and answers as it does. */
  take<T>(act: Act<T>): Promise<T> {
    const run = runAfter(this.last, act);
    this.last = ignoreFailure(run);
    return run;
  }
}

/** Waits for `previous`, then runs `act`. */
async function runAfter<T>(previous: Promise<unknown>, act: Act<T>): Promise<T> {
  await previous;
  return act();
}

/** Resolves once `run` has ended, however it ended. */
async function ignoreFailure(run: Promise<unknown>): Promise<void> {
  try {
    await run;
  } catch {
    // The caller of `take` holds `run` and gets the rejection there.
  }
}
