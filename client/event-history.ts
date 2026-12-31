import type { SeenMatch } from "./client.types.ts";
import type { StreamEvent } from "./protocol.types.ts";

/** How many events a wait can look back over: a whole page load is far fewer. */
const HISTORY_LIMIT = 2000;

/** What the stream has said so far: its latest events, and whether NVDA is still speaking. */
export class EventHistory {
  private readonly events: StreamEvent[] = [];
  private busy = false;

  /** Whether something was said or started since the last idle. */
  get isBusy(): boolean {
    return this.busy;
  }

  /** Takes in `event`. A heartbeat is not kept. */
  record(event: StreamEvent): void {
    if (event.type === "gesture" || event.type === "speech" || event.type === "cancel") this.busy = true;
    else if (event.type === "idle") this.busy = false;
    if (event.type !== "heartbeat") this.keep(event);
  }

  /** The events kept whose `seq` is `seq` or lower. */
  upTo(seq: number): StreamEvent[] {
    return this.events.filter((event) => event.seq <= seq);
  }

  /** What `seen` makes of the first event kept that it accepts, already resolved, or `undefined` when it accepts none. */
  first<T>(seen: SeenMatch<T>): Promise<T> | undefined {
    for (const event of this.events) {
      const found = seen(event);
      if (found) return Promise.resolve(found);
    }
    return undefined;
  }

  private keep(event: StreamEvent): void {
    this.events.push(event);
    if (this.events.length > HISTORY_LIMIT) this.events.shift();
  }
}
