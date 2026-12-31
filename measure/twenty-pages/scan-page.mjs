/** The scan of one pool page in its own browser context. `send` calls a DevTools method on the tab's session. */
import { createHash } from "node:crypto";

import { frameFailures } from "./frame-failures.mjs";
import { readTrees } from "./frame-trees.mjs";
import { PageEvents } from "./page-events.mjs";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Opens a tab for `page` on the browser `connection`, reads it, and throws its context away. */
export async function scanPage(connection, page) {
  const { browserContextId, sessionId } = await openTab(connection);
  const events = listenTo(connection, sessionId);
  try {
    const send = (method, parameters) => connection.send(method, parameters, sessionId);
    return await readPage(send, page, events);
  } finally {
    connection.unlisten(sessionId);
    await connection.send("Target.disposeBrowserContext", { browserContextId });
  }
}

/** A blank tab in a browser context of its own, attached to on `connection`. */
async function openTab(connection) {
  const { browserContextId } = await connection.send("Target.createBrowserContext");
  const { targetId } = await connection.send("Target.createTarget", { url: "about:blank", browserContextId, newWindow: true });
  const { sessionId } = await connection.send("Target.attachToTarget", { targetId, flatten: true });
  return { browserContextId, sessionId };
}

/** Records the events of the session `sessionId` of `connection` from now on. */
function listenTo(connection, sessionId) {
  const events = new PageEvents();
  connection.listen(sessionId, (method, parameters) => events.record(method, parameters));
  return events;
}

/** Loads `page` through `send` and reports, from its `events` and trees, what changed and what failed. */
async function readPage(send, page, events) {
  const { port, category } = page;
  await load(send, port, events);
  const { hashes, trees } = await watchTrees(send);
  await send("DOM.getDocument", { depth: -1, pierce: true });
  const broken = await frameFailures(send, trees, events.failed);
  const changedAt = hashes.flatMap((hash, i) => (i > 1 && hash !== hashes[i - 1] ? [i] : []));
  return { port, category, loaded: events.isLoaded, frames: trees.length - 1, changedAfterTheFirstSecond: changedAt, frameFailures: broken };
}

/**
 * Sends the tab, through `send`, to the page on `port` and waits up to 30 seconds for `load`, as `events` sees it. A
 * refused connection fails here: it loads an error page, which would read as a still page.
 */
async function load(send, port, events) {
  for (const domain of ["Page", "Network", "DOM", "Runtime", "Accessibility"]) await send(`${domain}.enable`);
  await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
  const { errorText } = await send("Page.navigate", { url: `http://capture-host:${port}/` });
  if (errorText) throw new Error(errorText);
  for (let i = 0; i < 300 && !events.isLoaded; i++) await sleep(100);
}

/** Reads the trees through `send` once a second for 20 seconds: a hash of what each reading says, and the last reading. */
async function watchTrees(send) {
  const hashes = [];
  let trees = [];
  const started = Date.now();
  for (let second = 0; second <= 20; second++) {
    trees = await readTreesAt(send, started + second * 1000);
    hashes.push(hashOf(trees));
  }
  return { hashes, trees };
}

/** Reads the trees through `send` at the time `due`, or at once when it has passed. */
async function readTreesAt(send, due) {
  await sleep(Math.max(0, due - Date.now()));
  return readTrees(send);
}

/** A short hash of what the `trees` say. */
function hashOf(trees) {
  const lines = JSON.stringify(trees.map((tree) => tree.lines));
  return createHash("sha256").update(lines).digest("hex").slice(0, 12);
}
