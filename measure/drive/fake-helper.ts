import type { FakeAddon } from "./fake.ts";
import type { SuspendPlan } from "./fake.types.ts";
import type { Helper } from "./tcp-helper.types.ts";

/** The helper's calls against `FakeAddon`, and a record of them. */
export class FakeHelper implements Helper {
  readonly calls: string[] = [];
  readonly plan: SuspendPlan = { suspendAs: "dead", confirm: true };

  private readonly addon: FakeAddon;

  constructor(addon: FakeAddon) {
    this.addon = addon;
  }

  async sendKey(name: string): Promise<void> {
    this.calls.push(`sendKey ${name}`);
  }

  async nvdaPid(): Promise<number> {
    return 1234;
  }

  async suspendMain() {
    this.calls.push("suspend");
    this.addon.state.suspension = this.plan.suspendAs;
    return { threadId: 7, confirmed: this.plan.confirm, waitReason: this.plan.confirm ? "Suspended" : "Executive" };
  }

  async resumeMain(): Promise<void> {
    this.calls.push("resume");
    this.addon.state.suspension = "none";
  }

  async killNvda(): Promise<void> {
    this.calls.push("kill");
    this.addon.state.accepting = false;
    this.addon.dropClients();
  }

  async restartNvda(): Promise<void> {
    this.calls.push("restart");
    this.addon.dropClients();
    this.addon.state.accepting = true;
  }
}
