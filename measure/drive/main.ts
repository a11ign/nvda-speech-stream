/**
 * The drive (A11-799): our NVDA client presses every key. Started by a one-shot scheduled task on a box, interactive session, limited.
 *   node measure/drive/main.ts replay --url URL --plan FILE [--parts read-through,tab-walk] --out DIR [--pause 0]
 *   node measure/drive/main.ts pause  --url URL --tabs N [--parts tab-walk,down-arrows,letters] --out DIR
 *   node measure/drive/main.ts cancel --url URL --out DIR
 *   node measure/drive/main.ts faults --url URL --out DIR
 * Common: --port 6850 (the add-on) --token (the one in the add-on's settings.json) --helper 6860 (helper.ps1) --scratch DIR. Everything goes to one JSON-lines file in --out.
 */
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";

import { SpeechStreamClient } from "../../client/client.ts";
import { cancelSeries } from "./cancel.ts";
import { openEdge } from "./edge.ts";
import { FAULT_TIMES, runFault } from "./faults.ts";
import type { FaultEnvironment, FaultKind } from "./faults.types.ts";
import { JsonlLog } from "./log.ts";
import type { ModeRunner, Run } from "./main.types.ts";
import { chooseParts, generatedParts, parsePlan, toParts } from "./plan.ts";
import { FaultProxy } from "./proxy.ts";
import { PAUSE_MS, runPart } from "./run.ts";
import type { RunEnvironment } from "./run.types.ts";
import { TcpHelper } from "./tcp-helper.ts";

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));
const { positionals, values } = parseArgs({
  allowPositionals: true,
  options: { url: { type: "string" }, plan: { type: "string" }, out: { type: "string" }, scratch: { type: "string" }, port: { type: "string", default: "6850" }, helper: { type: "string", default: "6860" }, pause: { type: "string" }, tabs: { type: "string", default: "160" }, parts: { type: "string" }, key: { type: "string", default: "tab" }, token: { type: "string", default: "" } },
});
const mode = positionals[0];
if (!mode || !values.url || !values.out) throw new Error("usage: main.ts replay|pause|cancel|faults --url URL --out DIR");
mkdirSync(values.out, { recursive: true });
const log = new JsonlLog(join(values.out, `${mode}.jsonl`));
const port = Number(values.port);
const connect = (target = port) => SpeechStreamClient.connect({ port: target, token: values.token, connectTimeoutMs: 5000 });
const MODES = new Map<string, ModeRunner>([["replay", replay], ["pause", pauseWalk], ["cancel", cancelTest], ["faults", faultTest]]);

async function replay(run: Run, page: string): Promise<void> {
  const parts = toParts(parsePlan(readFileSync(values.plan ?? "", "utf8")));
  for (const part of chooseParts(parts, values.parts)) await runPart(run.env, page, part);
}

async function pauseWalk(run: Run, page: string): Promise<void> {
  const parts = generatedParts(Number(values.tabs));
  for (const part of chooseParts(parts, values.parts)) await runPart(run.env, page, part);
}

async function cancelTest(run: Run): Promise<void> {
  const helper = await TcpHelper.connect(run.helperPort);
  try {
    for (const key of ["downArrow", "tab", "h"]) await cancelSeries({ client: run.client, helper, log: run.log, sleep, now: run.env.now }, key);
  } finally {
    helper.close();
  }
}

/**
 * Three clean runs of the step first, so that a fault's content can be judged against them; then every fault the plan's number of times.
 * @param run the client, log and helper port of this run
 */
async function faultTest(run: Run): Promise<void> {
  const helper = await TcpHelper.connect(run.helperPort);
  const proxy = await FaultProxy.start({ port });
  try {
    await faultThrough(run, proxy, helper);
  } finally {
    await proxy.close();
    helper.close();
  }
}

async function faultThrough(run: Run, proxy: FaultProxy, helper: TcpHelper): Promise<void> {
  const key = values.key ?? "tab";
  const clean = await takeCleanRuns(run.client, key);
  await runEveryFault({ connect: () => connect(proxy.port), proxy, helper, log: run.log, sleep, now: run.env.now, key, settleMs: 250, clean });
}

/** Three presses of `key`. Closes `client` afterwards: from here on every step goes through the proxy, on a client of its own. */
async function takeCleanRuns(client: SpeechStreamClient, key: string): Promise<string[][]> {
  const clean: string[][] = [];
  for (let i = 0; i < 3; i++) clean.push(await cleanRun(client, key));
  client.close();
  return clean;
}

async function cleanRun(client: SpeechStreamClient, key: string): Promise<string[]> {
  const step = await client.press(key, { settleMs: 250 });
  return step.utterances.map((u) => u.text);
}

async function runEveryFault(environment: FaultEnvironment): Promise<void> {
  for (const kind of Object.keys(FAULT_TIMES) as FaultKind[]) await runTrials(environment, kind);
}

async function runTrials(environment: FaultEnvironment, kind: FaultKind): Promise<void> {
  for (let trial = 1; trial <= FAULT_TIMES[kind]; trial++) await runFault(environment, kind, trial);
}

async function recordRun(mode: string, run: Run, page: string): Promise<void> {
  run.log.write("start", { mode, page, nvda: run.client.hello.nvda });
  await runMode(mode, run, page);
  run.log.write("end", { mode });
}

async function runMode(mode: string, run: Run, page: string): Promise<void> {
  const runner = MODES.get(mode);
  if (!runner) throw new Error(`unknown mode ${mode}`);
  await runner(run, page);
}

const edge = await openEdge(values.url, { scratch: values.scratch ?? values.out });
const client = await connect();
const page = new URL(values.url).port || values.url;
const environment: RunEnvironment = { client, log, readyState: () => edge.readyState(), sleep, now: () => performance.now(), pauseMs: Number(values.pause ?? (mode === "pause" ? PAUSE_MS : 0)), resetFocus: () => edge.resetFocus() };
const run: Run = { client, env: environment, log, helperPort: Number(values.helper) };
try {
  await recordRun(mode, run, page);
} catch (error) {
  log.write("crash", { message: (error as Error).message });
  process.exitCode = 1;
} finally {
  client.close();
  await edge.close();
}
