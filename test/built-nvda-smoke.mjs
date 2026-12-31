import assert from "node:assert/strict";

import { checkChangingPage } from "./changing-page.mjs";
import { checkEditorPage } from "./editor-page.mjs";
import { checkNearLine } from "./near-line.mjs";
import { changesWithTheRecordingOff, treeRecordingOn } from "./nvda-restarts.mjs";
import { builtNvda, NvdaSession } from "./nvda-session.mjs";
import { checkPhysicalKeys } from "./physical-keys.mjs";
import { checkSmokePage } from "./smoke-page.mjs";

/**
 * The smoke test of OUR NVDA build (A11-814): the built nvda.exe starts with a configuration folder, the add-on in it says
 * hello with the pinned version, and protocol 2 works against a real NVDA and a real document in Edge: a caret key, a silent
 * key, a Tab, the focus asked for again (A11-973), a mode change, the mode reported for a page that focuses an editor on load
 * (A11-903), and the recording's account of what changed on a page with more than 400 fields (A11-966), and where the next line
 * is (A11-1091), and the physical key each pressed key reaches the page with (A11-1130). Then NVDA is started again with the
 * recording off, and must still say that the buffer changed (A11-969), and a third time with `treeRecording` on, whose record
 * is kept (A11-1139). Run by `.github/workflows/build-nvda.yml` only; it needs Windows.
 *
 *   node test/built-nvda-smoke.mjs <nvda.exe> <config folder> <version>
 *
 * The tree record is written to TREE_RECORD, `tree-record.jsonl` by default.
 */
const [exe, config, version] = process.argv.slice(2);
assert.ok(exe && config && version, "usage: built-nvda-smoke.mjs <nvda.exe> <config folder> <version>");

const nvda = builtNvda(exe, config);
const session = new NvdaSession(nvda);
try {
  await checkWithTheRecordingOn(session);
} catch (error) {
  await session.explainFailure("what the add-on sent:");
  throw error;
} finally {
  session.quit();
}
await changesWithTheRecordingOff(nvda);
console.log("smoke ok: with the recording off, the changes of a page are sent and nothing of its buffer is");
await treeRecordingOn(nvda);
console.log("smoke ok: with the tree recording on, each buffer's markup travels once with the speech and the focus chain is Edge's");

async function checkWithTheRecordingOn(run) {
  const { client, seen } = await run.connect();
  const spoken = await checkHello(client);
  await checkPages(run, spoken.done.seq);
  await checkNearLine(client, seen);
  await checkPhysicalKeys(client, seen);
  run.report();
  console.log("smoke ok: hello, ping, a loaded buffer, a caret key, a silent key, a Tab, the focus asked for again, a mode change, an editor focused on load, a page that changes under a read, what is near the next line and the physical key of each key pressed");
  client.close();
}

/**
 * NVDA+F12 says the time: speech that does not depend on any window being open.
 * @param client the connected client
 */
async function checkHello(client) {
  console.log("hello:", JSON.stringify(client.hello));
  assert.equal(client.hello.nvda, version);
  await client.ping();
  const time = await client.pressScript("NVDA+f12");
  console.log("said:", JSON.stringify(client.phraseLog(time)));
  assert.ok(time.utterances.length > 0, "NVDA said nothing for NVDA+F12");
  return time;
}

async function checkPages(run, after) {
  await checkSmokePage(run, after);
  await checkEditorPage(run);
  await checkChangingPage(run);
  await run.closeAndWaitForFocus();
}
