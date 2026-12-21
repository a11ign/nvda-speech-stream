// A11-800, angles 2 and 3: drives a real NVDA on the Windows runner. NOT part of the worker.
// For each hand-written page and each run: open the page in Edge, ask the probe add-on for the whole buffer in one go, then
// walk the same page with real key presses (Control+Home, then ArrowDown) while the probe records what NVDA says, and write
// the raw numbers to `buffer-probe-results.json`. `measure/architecture/buffer_compare.py` turns them into the report.
import { nvda } from "@guidepup/guidepup";
import { spawn, execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, rmSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const RUNS = Number(process.env.PROBE_RUNS ?? 3);
const PAGES = ["plain", "nested", "dynamic"];
const FOLDER = join(tmpdir(), "bufferprobe");
const OUT = process.env.PROBE_OUT ?? "buffer-probe-results.json";
const EDGE = process.env.EDGE_PATH ?? "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
let counter = 0;

async function ask(cmd, timeoutMs = 20000) {
  const number = String(++counter);
  rmSync(join(FOLDER, `out-${number}.json`), { force: true });
  writeFileSync(join(FOLDER, `cmd-${number}.json`), JSON.stringify({ cmd }));
  const until = Date.now() + timeoutMs;
  while (Date.now() < until) {
    const path = join(FOLDER, `out-${number}.json`);
    if (existsSync(path)) return JSON.parse(readFileSync(path, "utf8"));
    await sleep(50);
  }
  throw new Error(`the probe add-on did not answer "${cmd}" in ${timeoutMs} ms`);
}

function openEdge(page) {
  const url = pathToFileURL(resolve("measure/architecture/buffer_probe/pages", `${page}.html`)).href;
  const edge = spawn(EDGE, ["--new-window", "--force-renderer-accessibility", "--no-first-run", url], { stdio: "ignore", detached: true });
  edge.on("error", (error) => console.log(`could not start Edge at ${EDGE}: ${error.message}`));
  edge.unref();
}

function closeEdge() {
  try { execFileSync("taskkill", ["/IM", "msedge.exe", "/F"], { stdio: "ignore" }); } catch { /* none running */ }
}

/** Wait for the page to be NVDA's browse-mode document; nudge the focus into the page a bounded number of times. */
async function reachDocument(page) {
  for (let attempt = 0; attempt < 4; attempt++) {
    await sleep(attempt === 0 ? 6000 : 2000);
    const state = await ask("state");
    if (state.ok && state.hasBrowseDocument) return state;
    await nvda.press("F6");
  }
  throw new Error(`NVDA never showed ${page} as a browse-mode document`);
}

/** One run of one page: the one-go read, the real-key walk, and the buffer again. Errors are kept in the entry, not thrown. */
async function measureRun(page, run) {
closeEdge();
openEdge(page);
const entry = { page, run };
try {
  entry.stateBefore = await reachDocument(page);
  // The one-go read first, with no key pressed: the page is exactly as it loaded.
  entry.buffer = await ask("buffer");
  const lineCount = entry.buffer.lines?.length ?? 0;
  // The walk: real key presses, one per line, recorded by the probe from NVDA's own speech hook.
  await ask("walk-start");
  const walkBegan = Date.now();
  await nvda.press("Control+Home");
  for (let i = 1; i < lineCount; i++) await nvda.press("ArrowDown");
  entry.walkWallMs = Date.now() - walkBegan;
  entry.walkKeys = lineCount;
  await sleep(1500);
  entry.walk = await ask("walk-stop");
  // And the buffer once more, after the walk: did walking change what is in it?
  entry.bufferAfter = await ask("buffer");
} catch (error) {
  entry.error = String(error?.stack ?? error).slice(0, 1500);
}
return entry;
}

const describe = (entry) =>
entry.error ? "ERROR " + entry.error.split("\n")[0] : `${entry.buffer.lines.length} lines, walk ${entry.walkWallMs} ms, ${entry.walk.utterances.length} utterances`;

const results = { startedAt: new Date().toISOString(), runs: [] };
mkdirSync(FOLDER, { recursive: true });
await nvda.start();
try {
  for (const page of PAGES) {
    for (let run = 1; run <= RUNS; run++) {
      const entry = await measureRun(page, run);
      results.runs.push(entry);
      console.log(`${page} run ${run}: ${describe(entry)}`);
      writeFileSync(OUT, JSON.stringify(results));
    }
  }
} finally {
  closeEdge();
  await nvda.stop();
}
