// `near` against a real NVDA and a real Edge (A11-1091): the rectangle it gives is where the page itself says the caret's line
// and the next one are, before and after the page is scrolled, and asking moves nothing and says nothing.
import assert from "node:assert/strict";
import { closeEdge } from "./close-edge.mjs";
import { openEdge, pageLoaded } from "./edge-page.mjs";

const DEVTOOLS_PORT = 9333;
const PIXELS_OFF = 2;
const SCROLL = 100;
const MOVED_MS = 1500;
const DEVTOOLS_LIMIT_MS = 10_000;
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

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** One expression evaluated in the page, over its DevTools socket. */
async function inPage(expression) {
  const targets = await (await fetch(`http://127.0.0.1:${DEVTOOLS_PORT}/json/list`)).json();
  const page = targets.find((target) => target.type === "page" && target.title === "Near page");
  assert.ok(page, "DevTools lists no page with the test's title");
  const socket = new WebSocket(page.webSocketDebuggerUrl);
  try {
    return await new Promise((resolve, reject) => {
      setTimeout(() => reject(new Error(`DevTools did not answer in ${DEVTOOLS_LIMIT_MS} ms`)), DEVTOOLS_LIMIT_MS).unref();
      socket.addEventListener("error", () => reject(new Error("the DevTools socket failed")));
      socket.addEventListener("message", ({ data }) => resolve(JSON.parse(data).result.result.value));
      socket.addEventListener("open", () => socket.send(JSON.stringify({ id: 1, method: "Runtime.evaluate", params: { expression, returnByValue: true } })));
    });
  } finally {
    socket.close();
  }
}

async function agreesWithThePage(client, when) {
  const [answer, page] = [await client.askNear(), await inPage(BOTH_LINES)];
  console.log(`near, ${when}:`, JSON.stringify(answer), "the page:", JSON.stringify(page));
  assert.ok(answer.rect, `no rectangle: ${answer.reason}`);
  for (const side of ["left", "top", "width", "height"]) {
    assert.ok(Math.abs(answer.rect[side] - page[side]) <= PIXELS_OFF, `${when}: ${side} is ${answer.rect[side]}, the page says ${page[side]}`);
  }
  assert.match(answer.text, /Second near line/);
  assert.ok(answer.focus.states.length > 0 && answer.focus.rect, `the focus has no states or no place: ${JSON.stringify(answer.focus)}`);
  return answer;
}

/** Lines that no element of their own holds: the rectangle is the document's, and the answer says so. Starts on line two. */
async function looseLines(client) {
  await client.pressScript("downArrow");
  const onto = await client.pressScript("downArrow");
  assert.match(client.phraseLog(onto).join(" "), /Loose near line/, "the caret is not on the loose text");
  await sleep(MOVED_MS);
  const answer = await client.askNear();
  console.log("near, text directly in the body:", JSON.stringify(answer));
  assert.equal(answer.wholeDocument, true, "the answer does not say its rectangle is the document's");
  assert.deepEqual(answer.rect, answer.focus.rect, "the rectangle is not the document's, which has the focus");
}

/** The whole check, in an Edge of its own. `seen` is every event the client has had, and grows as it has more. */
export async function checkNearLine(client, seen) {
  assert.equal(client.hello.nearLine, true, "hello does not say the question is taken");
  const before = (await client.pressScript("NVDA+f12")).done.seq;
  const edge = openEdge(PAGE, [`--remote-debugging-port=${DEVTOOLS_PORT}`]);
  try {
    await pageLoaded(client, seen, before, "Near page");
    await client.pressScript("control+home");
    await sleep(MOVED_MS);
    const asked = seen.at(-1).seq; // what asking made NVDA say would be sent before its answer, so it is looked for from here
    const still = await agreesWithThePage(client, "at the top");
    assert.equal(still.wholeDocument, undefined, "paragraphs of their own are not the document");
    await client.ping(); // behind the question on NVDA's main thread: speech still queued there has been sent by now
    assert.deepEqual(seen.filter((event) => event.seq > asked && event.type === "speech"), [], "asking said something");
    await inPage(`scrollTo(0, ${SCROLL})`);
    await sleep(MOVED_MS);
    const scrolled = await agreesWithThePage(client, "scrolled");
    assert.notEqual(scrolled.rect.top, still.rect.top, "the page was not scrolled, so the check above showed nothing");
    // Not asserted: what Edge gives for lines scrolled out of sight is for the client's rule to read (A11-1091, step 2).
    await inPage("scrollTo(0, 1500)");
    await sleep(MOVED_MS);
    console.log("near, both lines out of sight:", JSON.stringify(await client.askNear()), "the page:", JSON.stringify(await inPage(BOTH_LINES)));
    const next = await client.pressScript("downArrow");
    assert.match(client.phraseLog(next).join(" "), /Second near line/, "asking moved the caret");
    await looseLines(client);
  } finally {
    closeEdge(edge);
  }
}
