import assert from "node:assert/strict";

import { modeAfterReload } from "./edge-page.mjs";
import { since } from "./nvda-session.mjs";

/** The page of A11-903: it puts the focus in an empty editor as it loads, so NVDA is in focus mode on it. */
const EDITOR_PAGE = `<!doctype html><html lang="en"><title>Editor page</title>
<h1>Editor heading</h1><p>A line above the editor.</p><div contenteditable="true" role="textbox" aria-label="Editor"></div>
<p>A line below the editor.</p><script>document.querySelector("[role=textbox]").focus();</script></html>`;

/**
 * Closes the page that is open, then checks the mode NVDA reports for a page that focuses an editor on load (A11-903).
 * @param session the connected run, with a page open
 */
export async function checkEditorPage(session) {
  const focusBack = await session.closeAndWaitForFocus();
  const { client, seen } = await session.openPage({ html: EDITOR_PAGE, title: "Editor page", after: focusBack.seq });
  await editorOnLoad(client, seen);
}

/**
 * The keys the worker pressed on 18181: NVDA+F5, then Escape at once. In focus mode NVDA has no script for NVDA+F5 and passes
 * it to Edge. Whether Escape beats the new document's focus differs from run to run, so no mode is asserted here: only that
 * the reported one agrees with where the next key reads from.
 * @param client the connected client
 * @param seen every event the client has had
 */
async function editorOnLoad(client, seen) {
  const refresh = await client.pressScript("NVDA+f5");
  await client.pressScript("escape");
  const mode = await modeAfterReload(client, seen, { reloadedAt: refresh.gesture.seq, title: "Editor page", modeNow: () => modeNow(client, seen) });
  console.log("editor page after NVDA+f5 and Escape:", mode, JSON.stringify(since(seen, refresh.gesture.seq, "sound").map((event) => event.file)));
  assert.ok(mode === "browse" || mode === "focus", `no mode on a loaded page: ${mode}`);
  const probe = await client.pressScript("downArrow");
  console.log("downArrow:", JSON.stringify(probe.utterances.map((u) => [u.text, u.source.how])));
  assert.ok(probe.utterances.length > 0, "NVDA said nothing for the key after Escape");
  assert.ok(probe.utterances.every((u) => u.source.how === (mode === "browse" ? "caret" : "focus")), `the mode reported is ${mode}, and the key read from elsewhere`);
  await readFromTheTop(client, mode);
}

/**
 * The mode NVDA says it is in now, after the browser events still on their way have had their time.
 * @param client the connected client
 * @param seen every event the client has had
 */
async function modeNow(client, seen) {
  await new Promise((resolve) => setTimeout(resolve, 3000));
  await client.ping();
  return seen.findLast((event) => event.type === "pong").mode;
}

/**
 * The remedy the worker applies: leave focus mode with the toggle, go to the top, and the page's lines are read.
 * @param client the connected client
 * @param mode the mode NVDA is in now
 */
async function readFromTheTop(client, mode) {
  if (mode === "focus") await client.pressScript("NVDA+space");
  await client.pressScript("control+home");
  const line = await client.pressScript("downArrow");
  console.log("downArrow from the top:", JSON.stringify(client.phraseLog(line)));
  assert.equal(line.done.mode, "browse");
  assert.ok(client.phraseLog(line).join(" ").includes("A line above the editor."), "the page's own line was not read");
}
