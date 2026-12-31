import type { Step } from "../../client/client.types.ts";
import type { EventOf } from "../../client/protocol.types.ts";
import { waitForPage } from "./pagewait.ts";
import { policyFor } from "./policy.ts";
import type { Policy } from "./policy.types.ts";
import type { LateUtterance, RunEnvironment, StepPlace, StepRecord } from "./run.types.ts";

/** One step's record, filled in as the step goes, so that a step that fails part of the way keeps what it had. */
export class StepRecording {
  private readonly environment: RunEnvironment;
  private readonly policy: Policy;
  private readonly record: StepRecord;

  constructor(environment: RunEnvironment, { page, part, index }: StepPlace, key: string) {
    this.environment = environment;
    this.policy = policyFor(key);
    const named = this.policy.kind === "idle" && this.policy.named;
    this.record = { page, part, index, key, settleMs: this.policy.settleMs, policy: this.policy.kind, named, utterances: [], cancels: 0, durationMs: 0, late: [] };
  }

  async run(): Promise<StepRecord> {
    await this.attempt();
    this.environment.log.write("step", { ...this.record });
    return this.record;
  }

  private async attempt(): Promise<void> {
    try {
      await this.press();
    } catch (error) {
      this.record.error = (error as Error).message;
    }
  }

  private async press(): Promise<void> {
    const { page, part, index, key, settleMs } = this.record;
    this.environment.log.write("key", { page, part, index, key, settleMs });
    const step = await this.environment.client.press(key, { settleMs });
    this.note(step);
    if (this.policy.kind === "page") await this.waitForPageLoad();
    if (this.environment.pauseMs > 0) this.record.late = await pause(this.environment, step.idle);
  }

  private note(step: Step): void {
    this.record.utterances = step.utterances.map((u) => u.text);
    this.record.cancels = step.cancels;
    this.record.durationMs = step.durationMs;
  }

  private async waitForPageLoad(): Promise<void> {
    const { readyState, client, sleep, now, pageLimitMs } = this.environment;
    const wait = await waitForPage({ readyState, settle: (t) => client.waitUntilIdle(t), sleep, now, limitMs: pageLimitMs });
    this.record.pageWait = wait.ok ? { ok: true, waitedMs: wait.waitedMs } : { ok: false, waitedMs: wait.waitedMs, lastState: wait.lastState };
    if (!wait.ok) this.record.error = `page wait ran out after ${wait.waitedMs} ms (readyState ${wait.lastState})`;
  }
}

/** Presses nothing for `pauseMs` of `environment` after an `idle`. Every utterance that arrives is late: the step said it was done. */
async function pause(environment: RunEnvironment, idle: EventOf<"idle">): Promise<LateUtterance[]> {
  const late: LateUtterance[] = [];
  const stop = environment.client.onEvent((event) => {
    if (event.type === "speech" && event.t >= idle.t) late.push({ text: event.text, afterIdleMs: Math.round((event.t - idle.t) * 10) / 10 });
  });
  try {
    await environment.sleep(environment.pauseMs);
    return late;
  } finally {
    stop();
  }
}
