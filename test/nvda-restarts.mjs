import assert from "node:assert/strict";

import { CHANGING_PAGE } from "./changing-page.mjs";
import { SMOKE_TOKEN } from "./connect-with-retries.mjs";
import { PAGE_LIMIT_MS, pageLoaded } from "./edge-page.mjs";
import { NvdaSession, since } from "./nvda-session.mjs";
import { recordMadePage } from "./a11-1297-record.mjs";
import { checkTreeRecord } from "./tree-record.mjs";

/** Updates of the changing page to see with the recording off: more than the frame's one, so the heading's repeats too. */
const CHANGES_SEEN_OFF = 3;

/**
 * The settings a capture is compared with: no recording. Said outright, so a build with the recording on by default is
 * tried the same way. `bufferChange` must still come, with nothing read of the buffer (A11-969).
 * @param nvda our built NVDA, started again here
 */
export async function changesWithTheRecordingOff(nvda) {
  nvda.writeSettings({ commands: true, bufferRecording: false, token: SMOKE_TOKEN });
  await recordingOffRun(new NvdaSession(nvda));
}

async function recordingOffRun(session) {
  try {
    const connection = await session.connect();
    await checkRecordingOff(session, connection);
  } catch (error) {
    await session.explainFailure("what the add-on sent with the recording off:");
    throw error;
  } finally {
    session.end();
  }
}

async function checkRecordingOff(session, { client, seen }) {
  assert.equal(client.hello.bufferChanges, true, "hello does not say that changes are sent");
  await client.ping();
  const time = await client.pressScript("NVDA+f12");
  const before = time.done.seq;
  session.showPage(CHANGING_PAGE);
  await pageLoaded(client, seen, { afterSeq: before, title: "Changing page" });
  const trigger = await changeThePage(client, seen, before);
  const line = await client.pressScript("downArrow");
  assertNothingReadOfTheBuffer(since(seen, trigger.gesture.seq, "bufferChange"), line);
}

/**
 * `count` is the document's total, so the updates its loading made are not counted again.
 * @param client the connected client
 * @param seen every event the client has had
 * @param before the `seq` from which the page's own events come
 */
async function changeThePage(client, seen, before) {
  const page = since(seen, before, "buffer").findLast((event) => event.state === "ready").document;
  const loaded = Math.max(0, ...since(seen, before, "bufferChange").filter((event) => event.document === page).map((event) => event.count));
  const trigger = await client.pressScript("f8");
  await client.waitFor((event) => event.type === "bufferChange" && event.document === page && event.count >= loaded + CHANGES_SEEN_OFF, {
    afterSeq: trigger.gesture.seq,
    timeoutMs: PAGE_LIMIT_MS,
  });
  return trigger;
}

function assertNothingReadOfTheBuffer(changes, line) {
  console.log("recording off, changes:", JSON.stringify(changes.map((event) => [event.document, event.count, event.ms])));
  assert.ok(changes.every((event) => event.ms === null), "a change says it read something with the recording off");
  assert.ok(line.utterances.length > 0, "NVDA said nothing for a caret key with the recording off");
  assert.ok(line.utterances.every((u) => !u.source.buffer), "speech holds the buffer with the recording off");
}

/**
 * `treeRecording` alone, in an NVDA of its own, and every event of it kept in a file (A11-1139).
 * @param nvda our built NVDA, started again here
 */
export async function treeRecordingOn(nvda) {
  nvda.writeSettings({ commands: true, treeRecording: true, token: SMOKE_TOKEN });
  await treeRecordingRun(new NvdaSession(nvda));
}

async function treeRecordingRun(session) {
  try {
    const connection = await session.connect();
    await checkTree(connection);
  } catch (error) {
    await session.explainFailure("what the add-on sent with the tree recording on:");
    throw error;
  } finally {
    session.end();
  }
}

async function checkTree({ client, seen }) {
  await client.ping();
  await checkTreeRecord(client, seen, process.env.TREE_RECORD ?? "tree-record.jsonl");
  await recordMadePage(client, seen, "record");
}
