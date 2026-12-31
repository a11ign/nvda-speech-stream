import type { OnSilence } from "./client.types.ts";
import { SpeechStreamError } from "./errors.ts";

/** Notices a half-open socket: the add-on always sends something, and nothing for too long means nothing will come. */
export class Watchdog {
  private readonly timeoutMs: number;
  private readonly onSilence: OnSilence;
  private lastData = Date.now();
  private readonly timer: NodeJS.Timeout;

  /**
   * Watches from now on, without keeping the process alive.
   * @param timeoutMs the longest silence a live socket leaves
   * @param onSilence told every time the silence is found to be longer
   */
  constructor(timeoutMs: number, onSilence: OnSilence) {
    this.timeoutMs = timeoutMs;
    this.onSilence = onSilence;
    this.timer = setInterval(() => this.check(), Math.max(10, timeoutMs / 4));
    this.timer.unref();
  }

  /** Data has just arrived. */
  heard(): void {
    this.lastData = Date.now();
  }

  stop(): void {
    clearInterval(this.timer);
  }

  private check(): void {
    if (Date.now() - this.lastData > this.timeoutMs) {
      this.onSilence(new SpeechStreamError(`nothing from the add-on for ${this.timeoutMs} ms: the socket is half open`));
    }
  }
}
