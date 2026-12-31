import assert from "node:assert/strict";

import { since } from "./nvda-session.mjs";

const LONG_LINES = Array.from({ length: 450 }, (_, n) => `<p>Line ${n}</p>`).join("");
/**
 * The page of A11-966: more than 400 fields, then two parts that change once F8 is pressed, which is after the read has started.
 * The frame's line gets one more character, once. The heading then gains and loses five, over and over.
 */
export const CHANGING_PAGE = `<!doctype html><html lang="en"><title>Changing page</title>
<h1>Changing heading</h1>${LONG_LINES}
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
const BUFFER_ATTEMPTS = 5;
const REFRESH_MS = 3000;
const LAST_LINE = "After the ticker.";

/**
 * Closes the page that is open, then checks the recording's account of what changed under a read (A11-966).
 * @param session the connected run, with a page open
 */
export async function checkChangingPage(session) {
  const focusBack = await session.closeAndWaitForFocus();
  const { client, seen } = await session.openPage({ html: CHANGING_PAGE, title: "Changing page", after: focusBack.seq });
  await changingPage(client, seen);
}

/**
 * A read starts, the page then changes under it, and the next speech says where (A11-966).
 * @param client the connected client
 * @param seen every event the client has had
 */
async function changingPage(client, seen) {
  await wholePageBuffered(client);
  await client.pressScript("control+home");
  const first = await client.pressScript("downArrow");
  assertWholeSnapshot(since(seen, first.gesture.seq, "speech"));
  await changeUnderTheRead(client);
  const buffers = since(seen, first.gesture.seq, "speech").flatMap((event) => event.source.buffer ?? []);
  checkTheAccount(buffers);
}

async function changeUnderTheRead(client) {
  await client.pressScript("f8");
  await new Promise((resolve) => setTimeout(resolve, CHANGING_MS));
  await client.pressScript("downArrow");
}

function checkTheAccount(buffers) {
  const records = buffers.flatMap((buffer) => buffer.around);
  for (const record of records) sayChange(record);
  console.log("changes counted:", JSON.stringify(buffers.map((buffer) => [buffer.aroundCounts, buffer.changeMs])));
  assertChangesNamed(records, buffers.map((buffer) => buffer.aroundCounts));
}

/**
 * NVDA can call a long page ready while its buffer holds only the first part of it (70 of some 460 fields, seen on the CI
 * runner), so the buffer is refreshed until it reaches the page's last line.
 * @param client the connected client
 */
async function wholePageBuffered(client) {
  let end;
  for (let attempt = 1; attempt <= BUFFER_ATTEMPTS; attempt++) {
    end = await bufferEndRefreshedIfShort(client, attempt);
    if (end.includes(LAST_LINE)) return;
  }
  assert.fail(`the buffer never reached the page's last line; it ends at: ${end}`);
}

async function bufferEndRefreshedIfShort(client, attempt) {
  const end = client.phraseLog(await client.pressScript("control+end")).join(" ");
  console.log(`control+end, attempt ${attempt}:`, JSON.stringify(end));
  if (!end.includes(LAST_LINE)) await refreshBuffer(client);
  return end;
}

async function refreshBuffer(client) {
  await client.pressScript("NVDA+f5");
  await new Promise((resolve) => setTimeout(resolve, REFRESH_MS));
}

function assertWholeSnapshot(speech) {
  const snapshot = speech.map((event) => event.source.snapshot).find(Boolean);
  console.log("snapshot:", snapshot?.controls?.length, "fields,", snapshot?.controlsDropped, "dropped,", snapshot?.ms, "ms", snapshot?.error ?? "");
  assert.ok(snapshot.controls.length > 400 && snapshot.controlsDropped === 0, "the snapshot does not hold every field");
}

function sayChange(record) {
  const around = record.controls?.filter((c) => c.at <= record.offset && record.offset <= c.end);
  console.log("change:", JSON.stringify([record.offset, record.removed, record.inserted, record.error, around?.map((c) => [c.role, c.tag, c.id, c.class, c.docHandle, c.node])]));
}

function assertChangesNamed(records, counts) {
  const frame = records.filter((record) => record.inserted === "!");
  const gained = records.filter((record) => record.inserted === " more" && record.removed === "");
  const lost = records.filter((record) => record.removed === " more" && record.inserted === "");
  assert.equal(frame.length, 1, "the frame's one change");
  assert.ok(names(frame[0], { id: "grows", tag: "p", className: "frame-line" }), "the frame's changed element is not named");
  assert.deepEqual([gained.length, lost.length], [1, 1], "the repeated change is kept once each way");
  assert.ok(names(gained[0], { id: "ticker", tag: "h2", className: "ticker-heading" }), "the repeating element is not named");
  assert.ok(counts.some((count) => count.repeated > 0), "no repeat was counted");
}

/**
 * True when a field around the change is the element, with its `class`: found by its `id`, or by its tag and node ID where
 * Edge gives no `id`.
 * @param record one change, with the fields around it
 * @param element what is looked for
 * @param element.id its `id`
 * @param element.tag its tag name
 * @param element.className its `class`
 */
const names = (record, { id, tag, className }) =>
  record.controls.some(
    (c) => c.at <= record.offset && record.offset <= c.end && (c.id === id || (!c.id && c.tag === tag && Number.isSafeInteger(c.node))) && c.class === className,
  );
