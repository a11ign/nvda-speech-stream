import assert from "node:assert/strict";

import { since } from "./nvda-session.mjs";

const PAGE = `<!doctype html><html lang="en"><title>Smoke page</title>
<h1>Smoke heading</h1><p>A first paragraph.</p><p><a href="#there">Smoke link</a></p></html>`;

/**
 * A caret key, a silent key, a Tab, the focus asked for again (A11-973) and a mode change, on a page with a link.
 * @param session the connected run
 * @param after the `seq` past which the page's events count
 */
export async function checkSmokePage(session, after) {
  const { client, seen } = await session.openPage({ html: PAGE, title: "Smoke page", after });
  await caretKey(client);
  await silentKey(client);
  await tabKey(client, seen);
  await askForTheFocus(client, seen);
  await modeChange(client, seen);
}

async function caretKey(client) {
  const step = await client.pressScript("downArrow");
  console.log("downArrow:", JSON.stringify(client.phraseLog(step)));
  assert.ok(step.utterances.length > 0, "NVDA said nothing for a caret key");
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

/**
 * The question a client asks when NVDA has no document (A11-973): asked in a page, it finds it, and the buffer stays ready.
 * @param client the connected client
 * @param seen every event the client has had
 */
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
