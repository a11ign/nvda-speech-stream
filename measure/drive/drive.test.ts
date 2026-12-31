import assert from "node:assert/strict";
import { afterEach, describe, test } from "node:test";

import { SpeechStreamClient } from "../../client/client.ts";
import type { StreamEvent } from "../../client/protocol.types.ts";
import { agreed, cancelSeries, cancelTrial, readWindow } from "./cancel.ts";
import type { CancelTrial } from "./cancel.types.ts";
import type { AllCancelledOf, EventFields, Open, Prepared, TrialShape } from "./drive.types.ts";
import { FakeAddon } from "./fake.ts";
import { FakeHelper } from "./fake-helper.ts";
import { classify, FAULT_TIMES, runFault, viaOf } from "./faults.ts";
import type { FaultKind } from "./faults.types.ts";
import { JsonlLog } from "./log.ts";
import { waitForPage } from "./pagewait.ts";
import { policyFor } from "./policy.ts";
import { FaultProxy } from "./proxy.ts";
import { runPart } from "./run.ts";
import type { RunEnvironment } from "./run.types.ts";

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));
/** By now the step's idle has arrived and the pause is running. */
const INTO_THE_PAUSE_MS = 120;
const doNothing = () => undefined;

const clock = () => {
  let now = 0;
  return { now: () => now, sleep: async (ms: number) => void (now += ms) };
};

describe("the settle policy", () => {
  const table: [string, string, number, boolean?][] = [
    ["tab", "idle", 250], ["shift+tab", "idle", 250], ["downArrow", "idle", 250], ["upArrow", "idle", 250], ["leftArrow", "idle", 250],
    ["rightArrow", "idle", 250], ["h", "idle", 250], ["K", "idle", 250], ["shift+h", "idle", 250], ["NVDA+tab", "idle", 250],
    ["enter", "page", 500], ["control+home", "page", 500], ["Control+End", "page", 500], ["NVDA+f5", "page", 500],
    ["escape", "idle", 500, true], ["NVDA+t", "idle", 500, true], ["NVDA+upArrow", "idle", 500, true], ["f6", "idle", 500, true], ["space", "idle", 500, true],
  ];
  for (const [key, kind, settleMs, named] of table) {
    test(`${key} ends as ${kind} at ${settleMs} ms${named ? ", and is named in the results" : ""}`, () => {
      const policy = policyFor(key);
      assert.equal(policy.kind, kind);
      assert.equal(policy.settleMs, settleMs);
      assert.equal(policy.kind === "idle" && policy.named, named ?? false);
    });
  }
});

describe("the page wait", () => {
  test("complete, then quiet, then complete still: done", async () => {
    const time = clock();
    const states = ["loading", "interactive", "complete", "complete"];
    const result = await waitForPage({ ...time, readyState: async () => states.shift() ?? "complete", settle: async () => undefined });
    assert.equal(result.ok, true);
    assert.ok(result.waitedMs >= 500);
  });

  test("a page that never completes runs out at the limit and says what it last saw", async () => {
    const time = clock();
    const result = await waitForPage({ ...time, readyState: async () => "loading", settle: async () => undefined, limitMs: 30_000 });
    assert.deepEqual([result.ok, result.waitedMs >= 30_000], [false, true]);
    assert.equal(!result.ok && result.lastState, "loading");
  });

  test("a page that goes back to loading during the quiet window is waited for again", async () => {
    const time = clock();
    const states = ["complete", "loading", "loading", "complete", "complete"];
    const result = await waitForPage({ ...time, readyState: async () => states.shift() ?? "complete", settle: async () => undefined });
    assert.equal(result.ok, true);
    assert.equal(states.length, 0);
  });

  test("a page that is complete but whose NVDA never goes quiet is a failed wait, never a success", async () => {
    const time = clock();
    const result = await waitForPage({ ...time, readyState: async () => "complete", settle: async () => { throw new Error("timed out after 29500 ms waiting for idle"); }, limitMs: 5000 });
    assert.equal(result.ok, false);
    assert.equal(!result.ok && result.lastState, "complete, but NVDA never went quiet");
  });

  test("CDP that cannot answer counts as not complete, never as complete", async () => {
    const time = clock();
    const result = await waitForPage({ ...time, readyState: async () => { throw new Error("no target"); }, settle: async () => undefined, limitMs: 1000 });
    assert.deepEqual([result.ok, !result.ok && result.lastState], [false, "unreadable"]);
  });
});

const open: Open[] = [];
afterEach(async () => {
  for (const item of open.splice(0)) await item.close();
});

describe("a step under the policy", () => {
  test("each key travels with its window, and a page key waits for the page", async () => {
    const bench = await rig();
    const client = await bench.connect();
    const environment: RunEnvironment = { client, log: bench.log, readyState: async () => "complete", sleep, now: () => performance.now(), pauseMs: 0 };
    const result = await runPart(environment, "18117", { name: "p", keys: ["tab", "enter", "escape"] });
    client.close();
    assert.deepEqual(bench.addon.settleSeen, [250, 500, 500]);
    assert.deepEqual(result.steps.map((s) => [s.policy, s.named]), [["idle", false], ["page", false], ["idle", true]]);
    assert.equal(result.steps[1]?.pageWait?.ok, true);
    assert.equal(result.abortedAt, null);
  });

  test("a page wait that runs out is a failed step, and the part goes on", async () => {
    const bench = await rig();
    const client = await bench.connect();
    const environment: RunEnvironment = { client, log: bench.log, readyState: async () => "loading", sleep, now: () => performance.now(), pauseMs: 0, pageLimitMs: 300 };
    const result = await runPart(environment, "p", { name: "p", keys: ["enter", "tab"] });
    client.close();
    assert.match(result.steps[0]?.error ?? "", /page wait ran out/);
    assert.equal(result.steps[0]?.pageWait?.ok, false);
    assert.equal(result.steps.length, 2);
    assert.equal(result.abortedAt, null);
  });

  test("in pause mode an utterance after idle is late, with how late; back to back it would not be seen", async () => {
    const bench = await rig();
    const client = await bench.connect();
    const environment: RunEnvironment = { client, log: bench.log, readyState: async () => "complete", sleep, now: () => performance.now(), pauseMs: 200 };
    const socketSide = [...bench.addon.sockets][0];
    const press = runPart(environment, "p", { name: "p", keys: ["tab"] });
    await sleep(INTO_THE_PAUSE_MS);
    socketSide?.write(bench.addon.line("speech", { raw: "['late']", strings: ["late"], text: "late", commands: [], priority: "NORMAL", trigger: { kind: "unknown" }, source: { how: "focus", role: null, states: [], name: null, ms: 0 } }));
    const finished = await press;
    const [step] = finished.steps;
    client.close();
    assert.deepEqual(step?.late.map((utterance) => utterance.text), ["late"]);
    assert.ok((step?.late[0]?.afterIdleMs ?? -1) >= 0);
    assert.deepEqual(step?.utterances, ["first", "second"]);
  });

  test("with no pause nothing is counted late", async () => {
    const bench = await rig();
    const client = await bench.connect();
    const environment: RunEnvironment = { client, log: bench.log, readyState: async () => "complete", sleep, now: () => performance.now(), pauseMs: 0 };
    const result = await runPart(environment, "p", { name: "p", keys: ["tab"] });
    client.close();
    assert.deepEqual(result.steps[0]?.late, []);
  });

  test("a client that fails stops the part at that key", async () => {
    const bench = await rig();
    const client = await bench.connect();
    bench.addon.state.suspension = "dead";
    const environment: RunEnvironment = { client, log: bench.log, readyState: async () => "complete", sleep, now: () => performance.now(), pauseMs: 0 };
    const result = await runPart(environment, "p", { name: "p", keys: ["tab", "tab", "tab"] });
    client.close();
    assert.equal(result.abortedAt, 0);
    assert.equal(result.steps.length, 1);
  });

  test("the focus reset runs once, before the first key of the part that asks for it", async () => {
    const bench = await rig();
    const client = await bench.connect();
    const order: string[] = [];
    const environment: RunEnvironment = { client, log: bench.log, readyState: async () => "complete", sleep, now: () => performance.now(), pauseMs: 0, resetFocus: async () => void order.push("reset") };
    const origin = bench.log.write.bind(bench.log);
    bench.log.write = (kind, fields) => (kind === "key" && order.push("key"), origin(kind, fields));
    await runPart(environment, "p", { name: "tab walk", keys: ["tab", "NVDA+tab"], resetFocusFirst: true });
    client.close();
    assert.deepEqual(order, ["reset", "key", "key"]);
  });
});

describe("a part whose step never goes quiet", () => {
  test("one step that never goes quiet is a failed step and the part goes on; a second one in a row stops it", async () => {
    const calls: string[] = [];
    const slow = new Set(["a", "c", "d"]);
    const client = {
      press: async (key: string) => {
        calls.push(key);
        if (slow.has(key)) throw new Error("timed out after 10000 ms waiting for idle after key 1");
        return { utterances: [], cancels: 0, durationMs: 1, idle: { type: "idle", t: 0, seq: 0 } };
      },
      waitUntilIdle: async () => undefined,
      onEvent: () => doNothing,
    } as unknown as RunEnvironment["client"];
    const environment: RunEnvironment = { client, log: new JsonlLog(() => undefined), readyState: async () => "complete", sleep, now: () => performance.now(), pauseMs: 0 };
    const result = await runPart(environment, "p", { name: "p", keys: ["a", "b", "c", "d", "e"] });
    assert.deepEqual(calls, ["a", "b", "c", "d"]);
    assert.equal(result.abortedAt, 3);
  });
});

describe("the proxy", () => {
  test("it passes data, cuts every connection, and passes data again after heal", async () => {
    const bench = await rig();
    const first = await bench.connect();
    const before = await first.press("tab");
    assert.equal(before.utterances.length, 2);
    bench.proxy.cut();
    await assert.rejects(first.press("tab"), /closed|socket error/);
    await assert.rejects(bench.connect(), /closed before hello|cannot connect|no hello/);
    bench.proxy.heal();
    const second = await bench.connect();
    const after = await second.press("tab");
    assert.equal(after.utterances.length, 2);
    second.close();
  });

  test("a stalled connection stays open and says nothing, which the client finds through its heartbeat", async () => {
    const bench = await rig();
    const client = await bench.connect();
    bench.proxy.stall();
    await assert.rejects(client.press("tab"), /half open/);
    client.close();
  });
});

describe("classifying a fault", () => {
  test("an error is detected, and says which check found it", () => {
    assert.deepEqual(classify({ error: "the speech stream closed", content: null }, [["a"]]), { outcome: "detected", via: "closed socket" });
    assert.equal(viaOf("nothing from the add-on for 3000 ms: the socket is half open"), "heartbeat");
    assert.equal(viaOf("timed out after 10000 ms waiting for idle after key 1"), "step timeout");
    assert.equal(viaOf("command: not a JSON line"), "error event");
  });

  test("a step that finished with another content than every clean run is silent; the same content is no effect", () => {
    assert.equal(classify({ error: null, content: ["a"] }, [["a", "b"], ["a", "b"]]).outcome, "silent");
    assert.equal(classify({ error: null, content: [] }, [["a", "b"]]).outcome, "silent");
    assert.equal(classify({ error: null, content: ["a", "b"] }, [["a"], ["a", "b"]]).outcome, "no-effect");
  });

  test("the plan's counts per fault", () => {
    assert.deepEqual(FAULT_TIMES, { kill: 3, restart: 3, cut: 5, stall: 5, "suspend-before-key": 3, "suspend-on-gesture": 3, "suspend-after-utterance": 3 });
  });
});

async function trial(fault: FaultKind, { utterances, ...plan }: Prepared = {}) {
  const bench = await rig();
  Object.assign(bench.helper.plan, plan);
  if (utterances) bench.addon.state.utterances = utterances;
  const environment = { connect: bench.connect, proxy: bench.proxy, helper: bench.helper, log: bench.log, sleep, now: () => performance.now(), key: "tab", settleMs: 250, clean: [["first", "second"]], suspendWatchMs: 1600, recoverLimitMs: 5000 };
  return { bench, result: await runFault(environment, fault, 1) };
}

async function rig() {
  const addon = new FakeAddon();
  const port = await addon.listen();
  const proxy = await FaultProxy.start({ port });
  const helper = new FakeHelper(addon);
  const lines: string[] = [];
  const log = new JsonlLog((line) => {
    lines.push(line);
  });
  open.push(addon, proxy);
  const connect = async () => SpeechStreamClient.connect({ port: proxy.port, token: "drive-token", connectTimeoutMs: 800, heartbeatTimeoutMs: 400, stepTimeoutMs: 1200 });
  return { addon, proxy, helper, log, lines, connect };
}

describe("each fault against a fake add-on", () => {
  for (const fault of ["kill", "restart", "cut"] as const) {
    test(`${fault}: detected through the closed socket, and a new client reads a step afterwards`, async () => {
      const { result, bench } = await trial(fault);
      assert.deepEqual([result.outcome, result.via], ["detected", "closed socket"]);
      assert.ok((result.secondsToDetect ?? -1) >= 0 && (result.secondsToDetect ?? 9) < 2);
      assert.ok(result.recoveredMs !== null && result.recoveredMs < 5000);
      if (fault !== "cut") assert.ok(bench.helper.calls.includes(fault));
    });
  }

  test("stall: detected through the heartbeat", async () => {
    const { result } = await trial("stall");
    assert.deepEqual([result.outcome, result.via], ["detected", "heartbeat"]);
    assert.ok(result.recoveredMs !== null);
  });

  test("suspend with the whole process stopped (no heartbeat, no idle): detected, and the thread is resumed", async () => {
    const { result, bench } = await trial("suspend-on-gesture");
    assert.equal(result.outcome, "detected");
    assert.ok(["heartbeat", "step timeout"].includes(result.via ?? ""));
    assert.deepEqual(bench.helper.calls.filter((c) => c === "suspend" || c === "resume"), ["suspend", "resume"]);
  });

  test("suspend where idle and heartbeats still come but the speech does not: SILENT", async () => {
    const { result } = await trial("suspend-after-utterance", { suspendAs: "idle-only", utterances: ["first"] });
    assert.equal(result.outcome, "silent");
    assert.deepEqual(result.content, ["first"]);
    assert.equal(result.secondsToDetect, null);
  });

  test("suspend before the key with the add-on still answering idle: silent, with no speech at all", async () => {
    const { result } = await trial("suspend-before-key", { suspendAs: "idle-only" });
    assert.deepEqual([result.outcome, result.content], ["silent", []]);
  });

  test("a suspension Windows does not confirm is not counted", async () => {
    const { result } = await trial("suspend-on-gesture", { confirm: false });
    assert.equal(result.outcome, "uncounted");
    assert.match(result.note ?? "", /did not report the main thread as suspended/);
  });

  test("a fault that changes nothing is no effect, never detected", async () => {
    const { result } = await trial("suspend-after-utterance", { suspendAs: "none" });
    assert.deepEqual([result.outcome, result.via], ["no-effect", null]);
  });
});

const event = (type: string, seq: number, fields: EventFields) => ({ v: 1, seq, type, ...fields }) as unknown as StreamEvent;

const trialOf = (way: CancelTrial["way"], { isCancelled, note }: TrialShape): CancelTrial => ({ way, key: "tab", trial: 1, cancelled: isCancelled, cancelMs: null, beforeNewSpeech: isCancelled ? true : null, ...(note && { note }) });

describe("the cancel test", () => {
  test("cancel before the new speech, and how long after the key", () => {
    const seen = [event("gesture", 1, { t: 100, key: "tab", isModifier: false, commandId: 3 }), event("cancel", 2, { t: 112.34 }), event("speech", 3, { t: 130 })];
    assert.deepEqual(readWindow(seen, "client"), { cancelled: true, cancelMs: 12.3, beforeNewSpeech: true });
  });

  test("a cancel that comes after the new speech says so", () => {
    const seen = [event("gesture", 1, { t: 100, key: "tab", isModifier: false, commandId: null }), event("speech", 2, { t: 105 }), event("cancel", 3, { t: 110 })];
    assert.equal(readWindow(seen, "sendinput").beforeNewSpeech, false);
  });

  test("no cancel is none; the control way has no key to measure from", () => {
    assert.deepEqual(readWindow([event("speech", 1, { t: 5 })], "none"), { cancelled: false, cancelMs: null, beforeNewSpeech: null });
    assert.deepEqual(readWindow([event("cancel", 1, { t: 5 })], "none"), { cancelled: true, cancelMs: null, beforeNewSpeech: null });
  });

  test("a key is agreed when the last 5 of every way give one answer, and a trial with a note does not count", () => {
    const ways = ["client", "sendinput", "none"] as const;
    const all = (n: number, cancelledOf: AllCancelledOf) => Array.from({ length: n }, () => ways.map((w) => trialOf(w, { isCancelled: cancelledOf(w) }))).flat();
    assert.equal(agreed(all(5, (w) => w !== "none")), true);
    assert.equal(agreed(all(4, (w) => w !== "none")), false);
    assert.equal(agreed([...all(4, (w) => w !== "none"), trialOf("none", { isCancelled: false, note: "not speaking" }), trialOf("client", { isCancelled: true }), trialOf("sendinput", { isCancelled: true })]), false);
  });

  test("a trial runs against the fake add-on: the client key and SendInput each reach NVDA, the control way presses nothing", async () => {
    const bench = await rig();
    const client = await bench.connect();
    const environment = { client, helper: bench.helper, log: bench.log, sleep, now: () => performance.now(), watchMs: 150 };
    bench.addon.state.utterances = ["a", "b", "c"];
    const viaClient = await cancelTrial(environment, { way: "client", key: "downArrow", trial: 1 });
    await cancelTrial(environment, { way: "sendinput", key: "downArrow", trial: 1 });
    const none = await cancelTrial(environment, { way: "none", key: "downArrow", trial: 1 });
    client.close();
    assert.ok(bench.addon.keysSeen.includes("downArrow"));
    assert.deepEqual(bench.helper.calls, ["sendKey downArrow"]);
    assert.equal(none.cancelled, false, "the fake never cancels, so the control arm sees none: the trial machinery works, the answer is the live run's");
    assert.equal(viaClient.cancelled, false);
  });

  test("a series stops early once 5 of each way agree", async () => {
    const bench = await rig();
    const client = await bench.connect();
    const environment = { client, helper: bench.helper, log: bench.log, sleep, now: () => performance.now(), watchMs: 30 };
    const trials = await cancelSeries(environment, "downArrow");
    client.close();
    assert.equal(trials.length, 15, "5 rounds of 3 ways, not 10 of 3");
  });
});

describe("the log", () => {
  test("every record is one JSON line with its time and kind", () => {
    const lines: string[] = [];
    new JsonlLog((line) => {
      lines.push(line);
    }, () => 42).write("step", { key: "tab" });
    assert.deepEqual(JSON.parse(lines[0] ?? ""), { at: 42, kind: "step", key: "tab" });
    assert.ok(lines[0]?.endsWith("\n"));
  });
});
