import type { Listener, OnEventResult } from "./client.types.ts";
import type { StreamEvent } from "./protocol.types.ts";

/** Those who asked to see every event. */
export class Listeners {
  private readonly listening = new Set<Listener>();

  /** Adds `listener`, and returns what removes it. */
  add(listener: Listener): OnEventResult {
    this.listening.add(listener);
    return () => this.listening.delete(listener);
  }

  /** Gives `event` to everyone who was listening when it arrived. */
  notify(event: StreamEvent): void {
    const listening = [...this.listening];
    for (const listener of listening) call(listener, event);
  }

  clear(): void {
    this.listening.clear();
  }
}

/** Calls `listener` with `event`. One that throws has a bug of its own, which must not stop the lines and steps behind it. */
function call(listener: Listener, event: StreamEvent): void {
  try {
    listener(event);
  } catch {
    // Swallowed on purpose: the other lines of the chunk, and a step waiting for one of them, still have to be served.
  }
}
