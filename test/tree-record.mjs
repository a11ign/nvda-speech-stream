import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { inflateSync } from "node:zlib";

import { closeEdge } from "./close-edge.mjs";
import { openEdge, pageLoaded } from "./edge-page.mjs";

const CHANGED = "After the change.";
const PICTURE = "data:image/gif;base64,R0lGODlhAQABAIAAAP///wAAACH5BAEAAAAALAAAAAABAAEAAAICRAEAOw==";
const PAGE = `<!doctype html><html lang="en"><title>Tree page</title>
<h1>Tree heading</h1>
<ul><li><a href="#one">First tree link</a></li><li><a href="#two">Second tree link</a></li></ul>
<a href="#picture"><img src="${PICTURE}" alt="Tree picture" width="40" height="40"></a>
<button></button>
<iframe title="Tree frame" srcdoc="<a href='#framed'>Framed link</a>"></iframe>
<p id="live" aria-live="polite">Before the change.</p>
<script>addEventListener("keydown", (event) => {
  if (event.key === "F8") document.getElementById("live").textContent = "${CHANGED}";
});</script></html>`;
const LINES = 8;
const VK_F8 = 0x77;
const READ_ATTEMPTS = 5;
const RETRY_MS = 500;

const unpack = (record) => inflateSync(Buffer.from(record.packed, "base64")).toString("utf8");
const speechSince = (seen, after) => seen.filter((event) => event.seq > after && event.type === "speech");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * `treeRecording` against a real NVDA and a real Edge (A11-1139): the buffer's markup travels once with the speech, before and
 * after a change, and the focus chain holds what Edge answers. Every event is written to a file, which the build keeps: it is
 * real NVDA evidence of the record's format. The page is generated here, so the file holds no page's text but this one's.
 * The whole check, in an Edge of its own.
 * @param client the connected client
 * @param seen every event the client has had, all of them written to `path`
 * @param path the file the events are written to
 */
export async function checkTreeRecord(client, seen, path) {
  const time = await client.pressScript("NVDA+f12");
  await onThePageOfItsOwn(client, seen, { before: time.done.seq, path });
}

async function onThePageOfItsOwn(client, seen, { before, path }) {
  const edge = openEdge(PAGE);
  try {
    await pageLoaded(client, seen, { afterSeq: before, title: "Tree page" });
    await checkRecord(client, seen, before);
  } finally {
    writeEvents(seen, path);
    closeEdge(edge);
  }
}

async function checkRecord(client, seen, before) {
  const { report, last } = await pressThrough(client, seen);
  const speech = speechSince(seen, before).filter((event) => event.seq <= last.seq);
  assert.deepEqual(seen.filter((event) => event.type === "error"), [], "the add-on reported an error");
  assertStates(speech, assertBuffers(speech));
  assertFocus(report);
  assertOrder(client.hello, seen.filter((event) => event.seq > before));
}

/**
 * The order of events (A11-1296), which only a real NVDA shows to be hooked: its reads, and the keys its hook sees. F8 is no
 * NVDA script, so NVDA sends it on to the page through its own keyboard hook.
 * @param hello what the add-on said of itself
 * @param events the events of this check's own steps
 */
function assertOrder(hello, events) {
  assert.equal(hello.eventOrder, true, "the add-on could not hook NVDA's keys and reads");
  const kinds = new Set(events.filter((event) => event.type === "read").map((event) => event.kind));
  assert.deepEqual([...kinds].toSorted((a, b) => a.localeCompare(b)), ["fields", "search", "text"], "a kind of NVDA's reads was not seen");
  const f8 = events.filter((event) => event.type === "rawKey" && event.vkCode === VK_F8).map((event) => event.pressed);
  assert.deepEqual(f8, [true, false], "the hook did not see F8 go down and up");
  const unmoded = events.filter((event) => ["gesture", "speech", "read"].includes(event.type) && !("mode" in event));
  assert.deepEqual(unmoded, [], "an event of the order has no mode");
}

function writeEvents(seen, path) {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, seen.map((event) => `${JSON.stringify(event)}\n`).join(""));
}

function assertFocus(report) {
  const chain = report.source.focus;
  console.log("focus chain:", JSON.stringify(chain));
  const [link] = chain.objects;
  assert.equal(link.errors, undefined, "the focus could not be asked everything");
  assert.equal(link.name, "First tree link");
  assert.match(link.attributes, /tag:a;/);
  assert.equal(link.location.length, 4);
  assert.ok(Number.isSafeInteger(link.uniqueID) && Number.isSafeInteger(link.msaaStates) && Number.isSafeInteger(link.ia2States));
  assert.ok(chain.objects.length > 1 && chain.omitted === 0, "the chain has no ancestors, or was cut");
}

function assertStates(speech, numbers) {
  const states = speech.flatMap((event) => [event.source.tree.before, event.source.tree.now]).filter(Boolean);
  assert.deepEqual(states.filter((state) => state.error), [], "a state could not be read");
  assert.ok(states.every((state) => numbers.has(state.buffer)), "a state names a buffer that was never sent");
  assert.ok(speech.some((event) => event.source.tree.before && event.source.tree.now), "no speech holds both states");
}

function assertBuffers(speech) {
  const buffers = speech.flatMap((event) => event.source.tree.buffers);
  const markups = buffers.map(unpack);
  const sizes = buffers.map((each) => [each.number, each.bytes, each.packed.length, each.readMs, each.packMs]);
  console.log("buffers [number, bytes, packed, readMs, packMs]:", JSON.stringify(sizes));
  assert.equal(new Set(buffers.map((each) => each.number)).size, buffers.length, "a buffer was sent twice");
  assert.ok(markups.filter(Boolean).every((markup) => /^<control [^>]*controlIdentifier_ID=/.test(markup)), "a markup does not start with its control field");
  assert.ok(markups.some((markup) => /IAccessible2::attribute_tag="button"/.test(markup)), "the nameless button is not in the markup");
  assert.ok(markups.some((markup) => markup.includes("Before the change.")), "the page's text is not in the markup");
  assert.ok(markups.at(-1).includes(CHANGED), "the change was not read again");
  return new Set(buffers.map((each) => each.number));
}

async function pressThrough(client, seen) {
  await client.pressScript("control+home");
  for (let line = 0; line < LINES; line++) await client.pressScript("downArrow");
  await client.pressScript("b");
  await client.pressScript("control+home");
  const tab = await client.pressScript("tab");
  const focus = await client.waitForNvdaEvent(["gainFocus"], { afterSeq: tab.gesture.seq });
  await client.waitForSettled({ afterSeq: focus.seq });
  const report = await client.pressScript("NVDA+tab");
  const last = await readTheChange(client);
  return { report: speechSince(seen, report.gesture.seq)[0], last };
}

/**
 * Presses F8 and reads the last line until NVDA's own line is what the page then says, and gives that speech. A
 * `bufferChange` after the key is no sign of it: the frame's late load made one 2 ms after the key, before Edge had it
 * (run 52664222347). Nor is the live region's announcement, which is not the key's script (`inScript`).
 * @param client the connected client
 * @param wait how the next read is waited for: the test gives its own
 */
export async function readTheChange(client, wait = sleep) {
  await client.pressScript("f8");
  for (let attempt = 1; attempt <= READ_ATTEMPTS; attempt++) {
    const line = await changedLineOrWait(client, wait);
    if (line) return line;
  }
  assert.fail(`NVDA's last line never read "${CHANGED}" in ${READ_ATTEMPTS} reads`);
}

async function changedLineOrWait(client, wait) {
  const read = await client.pressScript("control+end");
  const line = read.utterances.find((utterance) => utterance.inScript && utterance.text.includes(CHANGED));
  if (!line) await wait(RETRY_MS);
  return line;
}
