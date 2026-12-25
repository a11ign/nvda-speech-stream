// The smoke test of OUR NVDA build (A11-814): the built nvda.exe starts with a configuration folder, the add-on in it says
// hello with the pinned version, and protocol 2 works against a real NVDA and a real document in Edge: a caret key, a silent
// key, a Tab, the focus asked for again (A11-973), a mode change, the mode reported for a page that focuses an editor on load (A11-903), and the recording's account of
// what changed on a page with more than 400 fields (A11-966). Then NVDA is started again with the recording off, and must
// still say that the buffer changed (A11-969).
// Run by `.github/workflows/build-nvda.yml` only; it needs Windows.
//
//   node test/built-nvda-smoke.mjs <nvda.exe> <config folder> <version>
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { closeEdge } from "./close-edge.mjs";
import { connectWithRetries, SMOKE_TOKEN } from "./connect-with-retries.mjs";
import { heardFromPage, loadedOrBroughtForward } from "./heard-from-page.mjs";

const [exe, config, version] = process.argv.slice(2);
assert.ok(exe && config && version, "usage: built-nvda-smoke.mjs <nvda.exe> <config folder> <version>");

const PAGE = `<!doctype html><html lang="en"><title>Smoke page</title>
<h1>Smoke heading</h1><p>A first paragraph.</p><p><a href="#there">Smoke link</a></p></html>`;
// The page of A11-903: it puts the focus in an empty editor as it loads, so NVDA is in focus mode on it.
const EDITOR_PAGE = `<!doctype html><html lang="en"><title>Editor page</title>
<h1>Editor heading</h1><p>A line above the editor.</p><div contenteditable="true" role="textbox" aria-label="Editor"></div>
<p>A line below the editor.</p><script>document.querySelector("[role=textbox]").focus();</script></html>`;
// The page of A11-966: more than 400 fields, then two parts that change once F8 is pressed, which is after the read has started.
// The frame's line gets one more character, once. The heading then gains and loses five, over and over.
const CHANGING_PAGE = `<!doctype html><html lang="en"><title>Changing page</title>
<h1>Changing heading</h1>${Array.from({ length: 450 }, (_, n) => `<p>Line ${n}</p>`).join("")}
<iframe title="Changing frame" srcdoc="<p id='grows' class='frame-line'>Frame line</p>"></iframe>
<h2 id="ticker" class="ticker-heading">Ticker</h2><p>After the ticker.</p>
<script>addEventListener("keydown", (event) => {
  if (event.key !== "F8" || window.changing) return;
  window.changing = true;
  document.querySelector("iframe").contentDocument.getElementById("grows").append("!");
  const ticker = document.getElementById("ticker");
  setTimeout(() => setInterval(() => (ticker.textContent = ticker.textContent === "Ticker" ? "Ticker more" : "Ticker"), 700), 1500);
});</script></html>`;
const CHANGING_MS = 7000;
/** Updates of the changing page to see with the recording off: more than the frame's one, so the heading's repeats too. */
const CHANGES_SEEN_OFF = 3;
const SETTINGS = join(config, "addons", "nvdaSpeechStream", "globalPlugins", "nvdaSpeechStream", "settings.json");
const BUFFER_ATTEMPTS = 5;
const REFRESH_MS = 3000;
const PAGE_LIMIT_MS = 90_000;
/** NVDA's own log, at debugWarning: a handler that raised or a main thread that froze is said there and nowhere else. */
const NVDA_LOG = join(mkdtempSync(join(tmpdir(), "smoke-nvda-log-")), "nvda.log");
const LOG_LINES = 200;
const HEARD_LIMIT_MS = 10_000;
const FOREGROUND_WINDOW = `Add-Type -Namespace Smoke -Name User -MemberDefinition '
[DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow();
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(System.IntPtr w, System.Text.StringBuilder t, int n);'
$title = New-Object System.Text.StringBuilder 256
[void][Smoke.User]::GetWindowText([Smoke.User]::GetForegroundWindow(), $title, 256)
$title.ToString()`;

/** Minimises and restores the Edge window showing `title`: a window already in front gives NVDA no new event otherwise. */
function bringForward(title) {
  const script = `Add-Type -Namespace Smoke -Name Window -MemberDefinition '
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr w, int command);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr w);'
$edge = Get-Process msedge | Where-Object { $_.MainWindowTitle -like '${title}*' } | Select-Object -First 1
if (-not $edge) { 'no window with that title'; exit }
[void][Smoke.Window]::ShowWindow($edge.MainWindowHandle, 6)
Start-Sleep -Milliseconds 500
[void][Smoke.Window]::ShowWindow($edge.MainWindowHandle, 9)
"restored, in front: $([Smoke.Window]::SetForegroundWindow($edge.MainWindowHandle))"`;
  let said;
  try {
    said = execFileSync("powershell", ["-NoProfile", "-Command", script], { encoding: "utf8" }).trim();
  } catch (error) {
    said = error.message; // thrown from a timer it would end the test with no account of why
  }
  console.log(`NVDA heard nothing from "${title}" in ${HEARD_LIMIT_MS / 1000} s; bringing its window to the front again: ${said}`);
}

function openEdge(html) {
  const folder = mkdtempSync(join(tmpdir(), "smoke-edge-"));
  const page = join(folder, "page.html");
  writeFileSync(page, html);
  const installed = [process.env["ProgramFiles(x86)"], process.env.ProgramFiles]
    .map((root) => join(root ?? "", "Microsoft", "Edge", "Application", "msedge.exe"))
    .find((path) => existsSync(path));
  assert.ok(installed, "no msedge.exe on this machine");
  return spawn(installed, [`--user-data-dir=${join(folder, "profile")}`, "--no-first-run", "--no-default-browser-check", "--new-window", pathToFileURL(page).href], { stdio: "ignore" });
}

/** Closes Edge and waits until NVDA reports the focus somewhere else, so that the next page's events all come later. */
async function closeAndWaitForFocus(client, seen, edge) {
  const afterSeq = seen.at(-1).seq;
  closeEdge(edge);
  return client.waitForNvdaEvent(["gainFocus"], { afterSeq, timeoutMs: PAGE_LIMIT_MS });
}

/** What the add-on sent since `after`, of one type. */
const since = (seen, after, type) => seen.filter((event) => event.seq > after && event.type === type);

async function caretKey(client) {
  const step = await client.pressScript("downArrow");
  console.log("downArrow:", JSON.stringify(client.phraseLog(step)));
  assert.ok(step.utterances.length >= 1, "NVDA said nothing for a caret key");
  assert.ok(step.utterances.every((u) => u.trigger.kind === "key" && u.trigger.commandId === step.commandId), "a caret key's speech is not tagged with it");
  assert.equal(step.done.mode, "browse", "a document just loaded, focus on its body, is read in browse mode");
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

/** The question a client asks when NVDA has no document (A11-973): asked in a page, it finds it, and the buffer stays ready. */
async function askForTheFocus(client, seen) {
  const answer = await client.askForFocus();
  console.log("focus asked for:", JSON.stringify([answer.source?.role, answer.source?.name, answer.inDocument]));
  assert.equal(answer.inDocument, true, "the focus found in a page is not in a web document");
  assert.ok(answer.source, "no focus object was found");
  await client.waitForSettled({ afterSeq: answer.seq });
  const line = await client.pressScript("downArrow");
  assert.equal(line.done.mode, "browse", "the buffer is not ready after the focus was taken again");
  assert.deepEqual(since(seen, answer.seq, "buffer").filter((event) => event.state !== "ready"), []);
}

async function modeChange(client, seen) {
  const step = await client.pressScript("NVDA+space");
  const sounds = since(seen, step.gesture.seq, "sound").map((event) => event.file);
  console.log("NVDA+space:", JSON.stringify(sounds));
  assert.deepEqual(sounds, ["focusMode.wav"], "the change to focus mode was not reported");
  assert.equal(step.done.mode, "focus", "the mode after the change");
}

async function pageLoaded(client, seen, afterSeq, title) {
  const loaded = await loadedOrBroughtForward(client.waitForBuffer({ afterSeq, timeoutMs: PAGE_LIMIT_MS }), {
    heard: () => heardFromPage(seen, afterSeq, title),
    bringForward: () => bringForward(title),
    limitMs: HEARD_LIMIT_MS,
  });
  await client.waitForSettled({ afterSeq: loaded.seq });
}

/** The mode NVDA says it is in now, after the browser events still on their way have had their time. */
async function modeNow(client, seen) {
  await new Promise((resolve) => setTimeout(resolve, 3000));
  await client.ping();
  return seen.filter((event) => event.type === "pong").at(-1).mode;
}

// The keys the worker pressed on 18181: NVDA+F5, then Escape at once. In focus mode NVDA has no script for NVDA+F5 and passes
// it to Edge. Whether Escape beats the new document's focus differs from run to run, so no mode is asserted here: only that
// the reported one agrees with where the next key reads from.
async function editorOnLoad(client, seen) {
  const refresh = await client.pressScript("NVDA+f5");
  await client.pressScript("escape");
  const mode = await modeNow(client, seen);
  console.log("editor page after NVDA+f5 and Escape:", mode, JSON.stringify(since(seen, refresh.gesture.seq, "sound").map((event) => event.file)));
  assert.ok(mode === "browse" || mode === "focus", `no mode on a loaded page: ${mode}`);
  const probe = await client.pressScript("downArrow");
  console.log("downArrow:", JSON.stringify(probe.utterances.map((u) => [u.text, u.source.how])));
  assert.ok(probe.utterances.length >= 1, "NVDA said nothing for the key after Escape");
  assert.ok(probe.utterances.every((u) => u.source.how === (mode === "browse" ? "caret" : "focus")), `the mode reported is ${mode}, and the key read from elsewhere`);
  await readFromTheTop(client, mode);
}

/** The remedy the worker applies: leave focus mode with the toggle, go to the top, and the page's lines are read. */
async function readFromTheTop(client, mode) {
  if (mode === "focus") await client.pressScript("NVDA+space");
  await client.pressScript("control+home");
  const line = await client.pressScript("downArrow");
  console.log("downArrow from the top:", JSON.stringify(client.phraseLog(line)));
  assert.equal(line.done.mode, "browse");
  assert.ok(client.phraseLog(line).join(" ").includes("A line above the editor."), "the page's own line was not read");
}

/**
 * True when a field around the change is the element, with its `class`: found by its `id`, or by its tag and node ID where
 * Edge gives no `id`.
 */
const names = (record, id, tag, className) =>
  record.controls.some(
    (c) => c.at <= record.offset && record.offset <= c.end && (c.id === id || (!c.id && c.tag === tag && Number.isInteger(c.node))) && c.class === className,
  );

function assertChangesNamed(records, counts) {
  const frame = records.filter((record) => record.inserted === "!");
  const gained = records.filter((record) => record.inserted === " more" && record.removed === "");
  const lost = records.filter((record) => record.removed === " more" && record.inserted === "");
  assert.equal(frame.length, 1, "the frame's one change");
  assert.ok(names(frame[0], "grows", "p", "frame-line"), "the frame's changed element is not named");
  assert.deepEqual([gained.length, lost.length], [1, 1], "the repeated change is kept once each way");
  assert.ok(names(gained[0], "ticker", "h2", "ticker-heading"), "the repeating element is not named");
  assert.ok(counts.some((count) => count.repeated > 0), "no repeat was counted");
}

/**
 * NVDA can call a long page ready while its buffer holds only the first part of it (70 of some 460 fields, seen on the CI
 * runner), so the buffer is refreshed until it reaches the page's last line.
 */
async function wholePageBuffered(client) {
  let end;
  for (let attempt = 1; attempt <= BUFFER_ATTEMPTS; attempt++) {
    end = client.phraseLog(await client.pressScript("control+end")).join(" ");
    console.log(`control+end, attempt ${attempt}:`, JSON.stringify(end));
    if (end.includes("After the ticker.")) return;
    await client.pressScript("NVDA+f5");
    await new Promise((resolve) => setTimeout(resolve, REFRESH_MS));
  }
  assert.fail(`the buffer never reached the page's last line; it ends at: ${end}`);
}

/** A read starts, the page then changes under it, and the next speech says where (A11-966). */
async function changingPage(client, seen) {
  await wholePageBuffered(client);
  await client.pressScript("control+home");
  const first = await client.pressScript("downArrow");
  const snapshot = since(seen, first.gesture.seq, "speech").map((event) => event.source.snapshot).find(Boolean);
  console.log("snapshot:", snapshot?.controls?.length, "fields,", snapshot?.controlsDropped, "dropped,", snapshot?.ms, "ms", snapshot?.error ?? "");
  assert.ok(snapshot.controls.length > 400 && snapshot.controlsDropped === 0, "the snapshot does not hold every field");
  await client.pressScript("f8");
  await new Promise((resolve) => setTimeout(resolve, CHANGING_MS));
  await client.pressScript("downArrow");
  const buffers = since(seen, first.gesture.seq, "speech").flatMap((event) => event.source.buffer ?? []);
  const records = buffers.flatMap((buffer) => buffer.around);
  for (const record of records) {
    const around = record.controls?.filter((c) => c.at <= record.offset && record.offset <= c.end);
    console.log("change:", JSON.stringify([record.offset, record.removed, record.inserted, record.error, around?.map((c) => [c.role, c.tag, c.id, c.class, c.docHandle, c.node])]));
  }
  console.log("changes counted:", JSON.stringify(buffers.map((buffer) => [buffer.aroundCounts, buffer.changeMs])));
  assertChangesNamed(records, buffers.map((buffer) => buffer.aroundCounts));
}

const FOCUS_LINES = /Starting freeze recovery|Recovered from freeze|CallCancelled|error executing event: gainFocus|nvdaSpeechStream:/;

/** For a run that passed too: what NVDA's watchdog did, and what the recording cost on NVDA's main thread (A11-964). */
function report(seen) {
  const lines = readFileSync(NVDA_LOG, "utf8").split("\n").filter((line) => FOCUS_LINES.test(line));
  console.log(`NVDA's log, freezes and lost focus: ${lines.length} lines\n${lines.join("\n")}`);
  const cost = (name, values) => console.log(`${name}: ${values.length} reads, most ${Math.max(0, ...values)} ms`);
  cost("bufferChange", seen.filter((event) => event.type === "bufferChange").map((event) => event.ms));
  cost("source.buffer", seen.flatMap((event) => event.source?.buffer?.ms ?? []));
  cost("source.snapshot", seen.flatMap((event) => event.source?.snapshot?.ms ?? []));
  cost("changes since the last speech, summed", seen.flatMap((event) => event.source?.buffer?.changeMs?.sum ?? []));
}

/** NVDA's focus object, as NVDA itself reports it on NVDA+tab. */
async function focusObject(client) {
  const step = await client.pressScript("NVDA+tab");
  return JSON.stringify(step.utterances.map((u) => ({ text: u.text, source: u.source })));
}

/** Every focus event and buffer state since the last page was opened, `afterSeq`. */
function pageEvents(seen, afterSeq) {
  const heard = seen.filter((event) => event.seq > afterSeq && (event.type === "event" || event.type === "buffer"));
  return `${heard.length} ${JSON.stringify(heard.map((event) => [event.type, event.name ?? event.state]))}`;
}

/** What a failed run cannot be explained without: whether NVDA still answers, what holds the focus, and NVDA's log. */
async function explain(client, seen, openedAfter) {
  const said = async (what, read) => {
    try {
      console.log(`${what}: ${await read()}`);
    } catch (error) {
      console.log(`${what}: unread, ${error.message}`);
    }
  };
  await said("events from the last page opened", () => pageEvents(seen, openedAfter));
  await said("NVDA's main thread", async () => (client ? (await client.ping(), "answers") : "never connected"));
  await said("foreground window", () => execFileSync("powershell", ["-NoProfile", "-Command", FOREGROUND_WINDOW], { encoding: "utf8" }).trim());
  await said("NVDA's focus object", () => focusObject(client));
  await said("NVDA's log, its end", () => `\n${readFileSync(NVDA_LOG, "utf8").split("\n").slice(-LOG_LINES).join("\n")}`);
}

const startNvda = () => spawn(exe, ["--config-path", config, `--log-file=${NVDA_LOG}`, "--log-level=15"], { stdio: "ignore" });

function quitNvda(started) {
  try {
    execFileSync(exe, ["--quit"], { timeout: 30_000 });
  } catch (error) {
    console.log(`quit: ${error.message}`);
    started.kill();
  }
}

/**
 * The settings a capture is compared with: no recording. Said outright, so a build with the recording on by default is
 * tried the same way. `bufferChange` must still come, with nothing read of the buffer (A11-969).
 */
async function changesWithTheRecordingOff() {
  writeFileSync(SETTINGS, JSON.stringify({ commands: true, bufferRecording: false, token: SMOKE_TOKEN }));
  const started = startNvda();
  const seen = [];
  let edge;
  let client;
  try {
    client = await connectWithRetries();
    client.onEvent((event) => event.type !== "heartbeat" && seen.push(event));
    assert.equal(client.hello.bufferChanges, true, "hello does not say that changes are sent");
    await client.ping();
    const before = (await client.pressScript("NVDA+f12")).done.seq;
    edge = openEdge(CHANGING_PAGE);
    await pageLoaded(client, seen, before, "Changing page");
    // `count` is the document's total, so the updates its loading made are not counted again.
    const page = since(seen, before, "buffer").findLast((event) => event.state === "ready").document;
    const loaded = Math.max(0, ...since(seen, before, "bufferChange").filter((event) => event.document === page).map((event) => event.count));
    const trigger = await client.pressScript("f8");
    await client.waitFor((event) => event.type === "bufferChange" && event.document === page && event.count >= loaded + CHANGES_SEEN_OFF, {
      afterSeq: trigger.gesture.seq,
      timeoutMs: PAGE_LIMIT_MS,
    });
    const line = await client.pressScript("downArrow");
    const changes = since(seen, trigger.gesture.seq, "bufferChange");
    console.log("recording off, changes:", JSON.stringify(changes.map((event) => [event.document, event.count, event.ms])));
    assert.ok(changes.every((event) => event.ms === null), "a change says it read something with the recording off");
    assert.ok(line.utterances.length >= 1, "NVDA said nothing for a caret key with the recording off");
    assert.ok(line.utterances.every((u) => !u.source.buffer), "speech holds the buffer with the recording off");
  } catch (error) {
    console.log("what the add-on sent with the recording off:");
    for (const event of seen) console.log(JSON.stringify(event));
    await explain(client, seen, 0);
    throw error;
  } finally {
    client?.close();
    closeEdge(edge);
    quitNvda(started);
  }
}

const started = startNvda();
const seen = [];
let edge;
let client;
let openedAfter = 0;
try {
  client = await connectWithRetries();
  client.onEvent((event) => event.type !== "heartbeat" && seen.push(event));
  console.log("hello:", JSON.stringify(client.hello));
  assert.equal(client.hello.nvda, version);
  await client.ping();
  // NVDA+F12 says the time: speech that does not depend on any window being open.
  const time = await client.pressScript("NVDA+f12");
  console.log("said:", JSON.stringify(client.phraseLog(time)));
  assert.ok(time.utterances.length >= 1, "NVDA said nothing for NVDA+F12");

  openedAfter = time.done.seq;
  edge = openEdge(PAGE);
  await pageLoaded(client, seen, openedAfter, "Smoke page");
  await caretKey(client);
  await silentKey(client);
  await tabKey(client, seen);
  await askForTheFocus(client, seen);
  await modeChange(client, seen);
  const focusBack = await closeAndWaitForFocus(client, seen, edge);
  openedAfter = focusBack.seq;
  edge = openEdge(EDITOR_PAGE);
  await pageLoaded(client, seen, openedAfter, "Editor page");
  await editorOnLoad(client, seen);
  openedAfter = (await closeAndWaitForFocus(client, seen, edge)).seq;
  edge = openEdge(CHANGING_PAGE);
  await pageLoaded(client, seen, openedAfter, "Changing page");
  await changingPage(client, seen);
  report(seen);
  console.log("smoke ok: hello, ping, a loaded buffer, a caret key, a silent key, a Tab, the focus asked for again, a mode change, an editor focused on load and a page that changes under a read");
  client.close();
} catch (error) {
  console.log("what the add-on sent:");
  for (const event of seen) console.log(JSON.stringify(event));
  await explain(client, seen, openedAfter);
  throw error;
} finally {
  closeEdge(edge);
  quitNvda(started);
}
await changesWithTheRecordingOff();
console.log("smoke ok: with the recording off, the changes of a page are sent and nothing of its buffer is");
