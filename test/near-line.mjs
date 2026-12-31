import assert from "node:assert/strict";

import { closeEdge } from "./close-edge.mjs";
import { inPage, openEdge, pageLoaded } from "./edge-page.mjs";

const DEVTOOLS_PORT = 9333;
const PIXELS_OFF = 2;
const SCROLL = 100;
const MOVED_MS = 1500;
const PAGE = `<!doctype html><html lang="en"><title>Near page</title>
<style>body { margin: 0 } p { width: 300px; height: 20px; margin: 0 0 0 16px }</style>
<div style="height: 160px"></div><p id="first">First near line.</p><div style="height: 60px"></div><p id="second">Second near line.</p>
<p>Third near line.</p>Loose near line.<br>Another loose line.<div style="height: 3000px"></div></html>`;
/** The box around both paragraphs as the page measures it, in the physical pixels of its viewport. */
const BOTH_LINES = `(() => {
  const [a, b] = ["first", "second"].map((id) => document.getElementById(id).getBoundingClientRect());
  const px = (css) => Math.round(css * devicePixelRatio);
  const left = px(Math.min(a.left, b.left)), top = px(Math.min(a.top, b.top));
  return { left, top, width: px(Math.max(a.right, b.right)) - left, height: px(Math.max(a.bottom, b.bottom)) - top };
})()`;

const afterItMoved = () => new Promise((resolve) => setTimeout(resolve, MOVED_MS));

const onNearPage = (expression) => inPage(DEVTOOLS_PORT, "Near page", expression);

/**
 * `near` against a real NVDA and a real Edge (A11-1091): the rectangle it gives is where the page itself says the caret's line
 * and the next one are, before and after the page is scrolled, and asking moves nothing and says nothing. The whole check, in
 * an Edge of its own.
 * @param client the connected client
 * @param seen every event the client has had, which grows as it has more
 */
export async function checkNearLine(client, seen) {
  assert.equal(client.hello.nearLine, true, "hello does not say the question is taken");
  const time = await client.pressScript("NVDA+f12");
  await onThePageOfItsOwn(client, seen, time.done.seq);
}

async function onThePageOfItsOwn(client, seen, before) {
  const edge = openEdge(PAGE, [`--remote-debugging-port=${DEVTOOLS_PORT}`]);
  try {
    await pageLoaded(client, seen, { afterSeq: before, title: "Near page" });
    await checkLines(client, seen);
  } finally {
    closeEdge(edge);
  }
}

async function checkLines(client, seen) {
  await client.pressScript("control+home");
  await afterItMoved();
  const still = await checkAtTheTop(client, seen);
  await checkScrolled(client, still);
  await sayOutOfSight(client);
  const next = await client.pressScript("downArrow");
  assert.match(client.phraseLog(next).join(" "), /Second near line/, "asking moved the caret");
  await looseLines(client);
}

/**
 * What asking made NVDA say would be sent before its answer, so speech is looked for from just before the question. The ping
 * queues behind the question on NVDA's main thread: speech still queued there has been sent by the time it answers.
 * @param client the connected client
 * @param seen every event the client has had
 */
async function checkAtTheTop(client, seen) {
  const asked = seen.at(-1).seq;
  const still = await agreesWithThePage(client, "at the top");
  assert.equal(still.wholeDocument, undefined, "paragraphs of their own are not the document");
  await client.ping();
  assert.deepEqual(seen.filter((event) => event.seq > asked && event.type === "speech"), [], "asking said something");
  return still;
}

async function checkScrolled(client, still) {
  await onNearPage(`scrollTo(0, ${SCROLL})`);
  await afterItMoved();
  const scrolled = await agreesWithThePage(client, "scrolled");
  assert.notEqual(scrolled.rect.top, still.rect.top, "the page was not scrolled, so the check above showed nothing");
}

/**
 * Not asserted: what Edge gives for lines scrolled out of sight is for the client's rule to read (A11-1091, step 2).
 * @param client the connected client
 */
async function sayOutOfSight(client) {
  await onNearPage("scrollTo(0, 1500)");
  await afterItMoved();
  console.log("near, both lines out of sight:", JSON.stringify(await client.askNear()), "the page:", JSON.stringify(await onNearPage(BOTH_LINES)));
}

/**
 * Lines that no element of their own holds: the rectangle is the document's, and the answer says so. Starts on line two.
 * @param client the connected client
 */
async function looseLines(client) {
  await client.pressScript("downArrow");
  const onto = await client.pressScript("downArrow");
  assert.match(client.phraseLog(onto).join(" "), /Loose near line/, "the caret is not on the loose text");
  await afterItMoved();
  const answer = await client.askNear();
  console.log("near, text directly in the body:", JSON.stringify(answer));
  assert.equal(answer.wholeDocument, true, "the answer does not say its rectangle is the document's");
  assert.deepEqual(answer.rect, answer.focus.rect, "the rectangle is not the document's, which has the focus");
}

/**
 * Asks where the next line is, and checks the answer against what the page measures.
 * @param client the connected client
 * @param when where the page stands, for the messages
 */
async function agreesWithThePage(client, when) {
  const [answer, page] = [await client.askNear(), await onNearPage(BOTH_LINES)];
  console.log(`near, ${when}:`, JSON.stringify(answer), "the page:", JSON.stringify(page));
  assert.ok(answer.rect, `no rectangle: ${answer.reason}`);
  for (const side of ["left", "top", "width", "height"]) {
    assert.ok(Math.abs(answer.rect[side] - page[side]) <= PIXELS_OFF, `${when}: ${side} is ${answer.rect[side]}, the page says ${page[side]}`);
  }
  assert.match(answer.text, /Second near line/);
  assert.ok(answer.focus.states.length > 0 && answer.focus.rect, `the focus has no states or no place: ${JSON.stringify(answer.focus)}`);
  return answer;
}
