import assert from "node:assert/strict";

import { closeEdge } from "./close-edge.mjs";
import { inPage, openEdge, pageLoaded } from "./edge-page.mjs";

const DEVTOOLS_PORT = 9334;
const TITLE = "Keys page";
const ARRIVE_LIMIT_MS = 10_000;
const POLL_MS = 100;
/** Every key's default is prevented, so the focus stays in the field and the page does not move. */
const PAGE = `<!doctype html><html lang="en"><title>${TITLE}</title>
<input aria-label="Keys" value="some text" autofocus>
<script>window.keys = [];
addEventListener("keydown", (event) => {
  event.preventDefault();
  keys.push((event.code || "none") + ":" + event.location);
}, true);</script></html>`;
/** A US keyboard's `code:location` of what each key holds down, in order. */
const KEYBOARD = {
  tab: ["Tab:0"],
  "shift+tab": ["ShiftLeft:1", "Tab:0"],
  enter: ["Enter:0"],
  space: ["Space:0"],
  upArrow: ["ArrowUp:0"],
  downArrow: ["ArrowDown:0"],
  leftArrow: ["ArrowLeft:0"],
  rightArrow: ["ArrowRight:0"],
  home: ["Home:0"],
  end: ["End:0"],
  "control+home": ["ControlLeft:1", "Home:0"],
  a: ["KeyA:0"],
  1: ["Digit1:0"],
};

const onKeysPage = (expression) => inPage(DEVTOOLS_PORT, TITLE, expression);

/**
 * The physical key a page gets for each key the add-on presses, against a real NVDA, real Windows and a real Edge
 * (A11-1130): `KeyboardEvent.code` and `location` are a keyboard's, for the modifiers of a chord too. Before the fix every
 * `code` was empty, which the page writes down as "none". The whole check, in an Edge of its own.
 * @param client the connected client
 * @param seen every event the client has had, which grows as it has more
 */
export async function checkPhysicalKeys(client, seen) {
  const time = await client.pressScript("NVDA+f12");
  await onThePageOfItsOwn(client, seen, time.done.seq);
}

async function onThePageOfItsOwn(client, seen, before) {
  const edge = openEdge(PAGE, [`--remote-debugging-port=${DEVTOOLS_PORT}`]);
  try {
    await pageLoaded(client, seen, { afterSeq: before, title: TITLE });
    await checkKeys(client, seen);
  } finally {
    closeEdge(edge);
  }
}

/**
 * Escape is not asserted: in focus mode it is NVDA's own script where NVDA chose the mode, and then never reaches the page.
 * @param client the connected client
 * @param seen every event the client has had
 */
async function checkKeys(client, seen) {
  await focusMode(client, seen);
  await onKeysPage("keys.splice(0)");
  const got = await everyKeyArrived(client);
  console.log("physical keys:", JSON.stringify(got));
  assert.deepEqual(got, KEYBOARD, "a key did not reach the page as a keyboard's does");
  console.log("physical keys, escape:", JSON.stringify(await arrived(client, "escape", 1)));
}

async function everyKeyArrived(client) {
  const got = {};
  for (const [key, expected] of Object.entries(KEYBOARD)) got[key] = await arrived(client, key, expected.length);
  return got;
}

/**
 * In browse mode NVDA keeps most keys to itself.
 * @param client the connected client
 * @param seen every event the client has had
 */
async function focusMode(client, seen) {
  const mode = async () => {
    await client.ping();
    return seen.findLast((event) => event.type === "pong").mode;
  };
  if ((await mode()) !== "focus") await client.pressScript("NVDA+space");
  assert.equal(await mode(), "focus", "NVDA is not in focus mode on the text field");
}

/**
 * What the page wrote down for this key, taken from it once `count` keys are there or the time is up.
 * @param client the connected client
 * @param key the key to press
 * @param count how many physical keys it holds down
 */
async function arrived(client, key, count) {
  await client.pressScript(key);
  const until = Date.now() + ARRIVE_LIMIT_MS;
  while ((await onKeysPage("keys.length")) < count && Date.now() < until) await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  return onKeysPage("keys.splice(0)");
}
