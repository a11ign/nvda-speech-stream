import { appendFileSync } from "node:fs";

import type { Clock, JsonlLogTarget,Sink } from "./log.types.ts";

/** One JSON object per line, each with the wall-clock time it was written. The drive's whole record of a run goes through here. */
export class JsonlLog {
  private readonly sink: Sink;
  private readonly clock: Clock;

  constructor(target: string | JsonlLogTarget, clock: Clock = Date.now) {
    this.sink = typeof target === "string" ? (line) => appendFileSync(target, line) : target;
    this.clock = clock;
  }

  write(kind: string, fields: Record<string, unknown> = {}): void {
    this.sink(`${JSON.stringify({ at: this.clock(), kind, ...fields })}\n`);
  }
}
