import type { StreamEvent } from "../../client/protocol.types.ts";
import type { ArmTriggerResult, FaultEnvironment, FaultKind, Suspended } from "./faults.types.ts";
import type { DriveClient } from "./run.types.ts";

/** One trial's fault: when it fires, that it is applied once however often it is asked, and what it did. */
export class FaultInjection {
  readonly fault: FaultKind;
  private readonly environment: FaultEnvironment;
  private readonly trial: number;
  private faultAt: number | null = null;
  private suspended: Suspended | null = null;
  private fired: Promise<void> | null = null;

  constructor(environment: FaultEnvironment, fault: FaultKind, trial: number) {
    this.environment = environment;
    this.fault = fault;
    this.trial = trial;
  }

  /**
   * Fires the fault when the step on `client` reaches its trigger: our key's `gesture`, or, for `suspend-after-utterance`, its first
   * utterance. `suspend-before-key` is not armed: the caller fires it. Returns what disarms it.
   */
  arm(client: DriveClient): ArmTriggerResult {
    if (this.fault === "suspend-before-key") return () => undefined;
    const trigger = this.fault === "suspend-after-utterance" ? "speech" : "gesture";
    let isCommandSeen = false;
    return client.onEvent((event: StreamEvent) => {
      if (event.type === "gesture" && event.commandId !== null) isCommandSeen = true;
      if (isCommandSeen && !this.fired && event.type === trigger) void this.fire();
    });
  }

  fire(): Promise<void> {
    this.fired ??= this.applyOrLog();
    return this.fired;
  }

  /** The application still under way or done, or null when the fault never fired. */
  finished(): Promise<void> | null {
    return this.fired;
  }

  isConfirmed(): boolean {
    return this.suspended?.confirmed === true;
  }

  waitReason(): string {
    return this.suspended?.waitReason ?? "no answer";
  }

  /** Seconds from the fault to `failedAt`, to the hundredth; null when the step did not fail or the fault never fired. */
  secondsUntil(failedAt: number | null): number | null {
    if (failedAt === null || this.faultAt === null) return null;
    return Math.round(((failedAt - this.faultAt) / 1000) * 100) / 100;
  }

  private async applyOrLog(): Promise<void> {
    try {
      await this.apply();
    } catch (error) {
      this.environment.log.write("faultError", { fault: this.fault, trial: this.trial, message: (error as Error).message });
    }
  }

  private async apply(): Promise<void> {
    this.faultAt = this.environment.now();
    this.environment.log.write("fault", { fault: this.fault, trial: this.trial });
    if (this.fault.startsWith("suspend")) this.suspended = await this.environment.helper.suspendMain();
    else await this.breakLink();
  }

  private async breakLink(): Promise<void> {
    const { helper, proxy } = this.environment;
    if (this.fault === "cut" || this.fault === "stall") proxy[this.fault]();
    else await (this.fault === "kill" ? helper.killNvda() : helper.restartNvda());
  }
}
