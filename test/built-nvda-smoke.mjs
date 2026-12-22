// The smoke test of OUR NVDA build (A11-814): the built nvda.exe starts with a configuration folder, the add-on in it says
// hello with the pinned version, and protocol 2 works against a real NVDA and a real document in Edge: a caret key, a silent
// key, a Tab and a mode change. Run by `.github/workflows/build-nvda.yml` only; it needs Windows.
//
//   node test/built-nvda-smoke.mjs <nvda.exe> <config folder> <version>
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { connectWithRetries } from "./connect-with-retries.mjs";

const [exe, config, version] = process.argv.slice(2);
assert.ok(exe && config && version, "usage: built-nvda-smoke.mjs <nvda.exe> <config folder> <version>");

const PAGE = `<!doctype html><html lang="en"><title>Smoke page</title>
<h1>Smoke heading</h1><p>A first paragraph.</p><p><a href="#there">Smoke link</a></p></html>`;
const PAGE_LIMIT_MS = 90_000;

function openEdge() {
  const folder = mkdtempSync(join(tmpdir(), "smoke-edge-"));
  const page = join(folder, "page.html");
  writeFileSync(page, PAGE);
  const installed = [process.env["ProgramFiles(x86)"], process.env.ProgramFiles]
    .map((root) => join(root ?? "", "Microsoft", "Edge", "Application", "msedge.exe"))
    .find((path) => existsSync(path));
  assert.ok(installed, "no msedge.exe on this machine");
  return spawn(installed, [`--user-data-dir=${join(folder, "profile")}`, "--no-first-run", "--no-default-browser-check", "--new-window", pathToFileURL(page).href], { stdio: "ignore" });
}

/** What the add-on sent since `after`, of one type. */
const since = (seen, after, type) => seen.filter((event) => event.seq > after && event.type === type);

async function caretKey(client) {
  const step = await client.pressScript("downArrow");
  console.log("downArrow:", JSON.stringify(client.phraseLog(step)));
  assert.ok(step.utterances.length >= 1, "NVDA said nothing for a caret key");
  assert.ok(step.utterances.every((u) => u.trigger.kind === "key" && u.trigger.commandId === step.commandId), "a caret key's speech is not tagged with it");
}

async function silentKey(client) {
  const step = await client.pressScript("f13");
  assert.deepEqual(client.phraseLog(step), [], "F13 is bound to nothing");
  await client.waitForSettled({ afterSeq: step.done.seq });
}

async function tabKey(client, seen) {
  const step = await client.pressScript("tab");
  const focus = await client.waitForNvdaEvent(["gainFocus"], { afterSeq: step.gesture.seq });
  await client.waitForSettled({ afterSeq: focus.seq });
  const spoken = since(seen, step.gesture.seq, "speech");
  console.log("tab:", JSON.stringify(spoken.map((u) => [u.text, u.trigger])));
  assert.ok(spoken.some((u) => u.text.includes("Smoke link") && u.trigger.kind === "event"), "the link's speech is not tagged with the event that caused it");
}

async function modeChange(client, seen) {
  const step = await client.pressScript("NVDA+space");
  const sounds = since(seen, step.gesture.seq, "sound").map((event) => event.file);
  console.log("NVDA+space:", JSON.stringify(sounds));
  assert.deepEqual(sounds, ["focusMode.wav"], "the change to focus mode was not reported");
}

const started = spawn(exe, ["--config-path", config], { stdio: "ignore" });
const seen = [];
let edge;
try {
  const client = await connectWithRetries();
  client.onEvent((event) => event.type !== "heartbeat" && seen.push(event));
  console.log("hello:", JSON.stringify(client.hello));
  assert.equal(client.hello.nvda, version);
  await client.ping();
  // NVDA+F12 says the time: speech that does not depend on any window being open.
  const time = await client.pressScript("NVDA+f12");
  console.log("said:", JSON.stringify(client.phraseLog(time)));
  assert.ok(time.utterances.length >= 1, "NVDA said nothing for NVDA+F12");

  const before = time.done.seq;
  edge = openEdge();
  const loaded = await client.waitForBuffer({ afterSeq: before, timeoutMs: PAGE_LIMIT_MS });
  await client.waitForSettled({ afterSeq: loaded.seq });
  await caretKey(client);
  await silentKey(client);
  await tabKey(client, seen);
  await modeChange(client, seen);
  console.log("smoke ok: hello, ping, a loaded buffer, a caret key, a silent key, a Tab and a mode change");
  client.close();
} catch (error) {
  console.log("what the add-on sent:");
  for (const event of seen) console.log(JSON.stringify(event));
  throw error;
} finally {
  if (edge?.pid) execFileSync("taskkill", ["/pid", String(edge.pid), "/t", "/f"], { stdio: "ignore" });
  try {
    execFileSync(exe, ["--quit"], { timeout: 30_000 });
  } catch (error) {
    console.log(`quit: ${error.message}`);
    started.kill();
  }
}
