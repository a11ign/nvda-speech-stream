/**
 * A11-800, angles 2 and 3: drives a real NVDA on the Windows runner. NOT part of the worker.
 * For each hand-written page and each run: open the page in Edge, ask the probe add-on for the whole buffer in one go, then
 * walk the same page with real key presses (Control+Home, then ArrowDown) while the probe records what NVDA says, and write
 * the raw numbers to `buffer-probe-results.json`. `measure/architecture/buffer_compare.py` turns them into the report.
 */
import { writeFileSync } from "node:fs";

import { nvda } from "@guidepup/guidepup";

import { closeEdge } from "./edge-window.mjs";
import { measureRun } from "./measure-run.mjs";
import { ProbeMailbox } from "./probe-mailbox.mjs";

const RUNS = Number(process.env.PROBE_RUNS ?? 3);
const PAGES = ["plain", "nested", "dynamic"];
const OUT = process.env.PROBE_OUT ?? "buffer-probe-results.json";

const results = { startedAt: new Date().toISOString(), runs: [] };
const mailbox = ProbeMailbox.create();
await nvda.start();
try {
  await measurePages();
} finally {
  closeEdge();
  await nvda.stop();
}

/** Every run of every page, one at a time. */
async function measurePages() {
  for (const page of PAGES) {
    for (let run = 1; run <= RUNS; run++) keep(await measureRun(mailbox, page, run));
  }
}

/** Adds `entry` to the results, prints its line, and writes the file again so that a stopped job still leaves numbers. */
function keep(entry) {
  results.runs.push(entry);
  console.log(`${entry.page} run ${entry.run}: ${describe(entry)}`);
  writeFileSync(OUT, JSON.stringify(results));
}

/** The counts of `entry` in words, or the first line of its error. */
function describe(entry) {
  return entry.error ? "ERROR " + entry.error.split("\n", 1)[0] : `${entry.buffer.lines.length} lines, walk ${entry.walkWallMs} ms, ${entry.walk.utterances.length} utterances`;
}
