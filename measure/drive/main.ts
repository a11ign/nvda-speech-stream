// The drive (A11-799): our NVDA client presses every key. Started by a one-shot scheduled task on a box, interactive session, limited.
//   node measure/drive/main.ts replay --url URL --plan FILE [--parts read-through,tab-walk] --out DIR [--pause 0]
//   node measure/drive/main.ts pause  --url URL --tabs N [--parts tab-walk,down-arrows,letters] --out DIR
//   node measure/drive/main.ts cancel --url URL --out DIR
//   node measure/drive/main.ts faults --url URL --out DIR
// Common: --port 6850 (the add-on) --helper 6860 (helper.ps1) --scratch DIR. Everything goes to one JSON-lines file in --out.
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { SpeechStreamClient } from "../../client/client.ts";
import { cancelSeries } from "./cancel.ts";
import { openEdge } from "./edge.ts";
import { FAULT_TIMES, type FaultKind, runFault } from "./faults.ts";
import { TcpHelper } from "./helper.ts";
import { JsonlLog } from "./log.ts";
import { generatedParts, parsePlan, toParts } from "./plan.ts";
import { FaultProxy } from "./proxy.ts";
import { PAUSE_MS, runPart, type RunEnv } from "./run.ts";

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));
const { positionals, values } = parseArgs({
  allowPositionals: true,
  options: { url: { type: "string" }, plan: { type: "string" }, out: { type: "string" }, scratch: { type: "string" }, port: { type: "string", default: "6850" }, helper: { type: "string", default: "6860" }, pause: { type: "string" }, tabs: { type: "string", default: "160" }, parts: { type: "string" }, key: { type: "string", default: "tab" } },
});
const mode = positionals[0];
if (!mode || !values.url || !values.out) throw new Error("usage: main.ts replay|pause|cancel|faults --url URL --out DIR");
mkdirSync(values.out, { recursive: true });
const log = new JsonlLog(join(values.out, `${mode}.jsonl`));
const port = Number(values.port);
const connect = (target = port) => SpeechStreamClient.connect({ port: target, connectTimeoutMs: 5000 });

interface Run {
  client: SpeechStreamClient;
  env: RunEnv;
  log: JsonlLog;
  helperPort: number;
}

/** The parts `--parts` names, in the plan's order. A name no part has is a mistake, not an empty run. */
function chosen<T extends { name: string }>(parts: T[]): T[] {
  if (values.parts === undefined) return parts;
  const names = values.parts.split(",");
  const unknown = names.filter((name) => !parts.some((part) => part.name === name));
  if (unknown.length > 0) throw new Error(`--parts names no part: ${unknown.join(", ")} (this run has ${parts.map((part) => part.name).join(", ")})`);
  return parts.filter((part) => names.includes(part.name));
}

async function replay(run: Run, page: string): Promise<void> {
  const parts = toParts(parsePlan(readFileSync(values.plan ?? "", "utf8")));
  for (const part of chosen(parts)) await runPart(run.env, page, part);
}

async function pauseWalk(run: Run, page: string): Promise<void> {
  for (const part of chosen(generatedParts(Number(values.tabs)))) await runPart(run.env, page, part);
}

async function cancelTest(run: Run): Promise<void> {
  const helper = await TcpHelper.connect(run.helperPort);
  try {
    for (const key of ["downArrow", "tab", "h"]) await cancelSeries({ client: run.client, helper, log: run.log, sleep, now: run.env.now }, key);
  } finally {
    helper.close();
  }
}

/** Three clean runs of the step first, so that a fault's content can be judged against them; then every fault the plan's number of times. */
async function faultTest(run: Run): Promise<void> {
  const helper = await TcpHelper.connect(run.helperPort);
  const proxy = await FaultProxy.start({ port });
  const key = values.key ?? "tab";
  try {
    const clean: string[][] = [];
    for (let i = 0; i < 3; i++) clean.push((await run.client.press(key, { settleMs: 250 })).utterances.map((u) => u.text));
    run.client.close();
    const faultEnv = { connect: () => connect(proxy.port), proxy, helper, log: run.log, sleep, now: run.env.now, key, settleMs: 250, clean };
    for (const kind of Object.keys(FAULT_TIMES) as FaultKind[]) for (let trial = 1; trial <= FAULT_TIMES[kind]; trial++) await runFault(faultEnv, kind, trial);
  } finally {
    await proxy.close();
    helper.close();
  }
}

const edge = await openEdge(values.url, { scratch: values.scratch ?? values.out });
const client = await connect();
const page = new URL(values.url).port || values.url;
const env: RunEnv = { client, log, readyState: () => edge.readyState(), sleep, now: () => performance.now(), pauseMs: Number(values.pause ?? (mode === "pause" ? PAUSE_MS : 0)), resetFocus: () => edge.resetFocus() };
const run: Run = { client, env, log, helperPort: Number(values.helper) };
try {
  log.write("start", { mode, page, nvda: client.hello.nvda });
  if (mode === "replay") await replay(run, page);
  else if (mode === "pause") await pauseWalk(run, page);
  else if (mode === "cancel") await cancelTest(run);
  else if (mode === "faults") await faultTest(run);
  else throw new Error(`unknown mode ${mode}`);
  log.write("end", { mode });
} catch (error) {
  log.write("crash", { message: (error as Error).message });
  process.exitCode = 1;
} finally {
  client.close();
  await edge.close();
}
