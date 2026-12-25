// A11-966 step 2's Chromium scan, no NVDA: load each pool page at 1920x1080, wait for `load`, then read the accessibility
// trees of the page and its frames once a second for 20 seconds. Raw DevTools protocol: no package is needed.
//   node measure/twenty_pages/scan_pages.mjs <headless shell> <frozen-pages.json> <out.json> <page server's address>
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [browser, pool, out, host] = process.argv.slice(2);
const LEFT_OUT = new Set([18117, 18135, 18174, 18182]);
const AT_ONCE = 4;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const pages = JSON.parse(readFileSync(pool, "utf8"))
  .sample.map((page) => ({ port: Number(new URL(page.url).port), category: page.category }))
  .filter((page) => !LEFT_OUT.has(page.port));

const child = spawn(browser, [
  "--remote-debugging-port=0", "--no-sandbox", // as Playwright launches it: this host allows no sandbox
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "scan-"))}`, "--window-size=1920,1080",
  `--host-resolver-rules=MAP capture-host ${host}` /* the shared page server's --bind */, "--disable-features=IsolateOrigins,site-per-process",
  "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "about:blank",
], { stdio: ["ignore", "ignore", "pipe"] });
const endpoint = await new Promise((resolve, reject) => {
  let said = "";
  child.stderr.on("data", (chunk) => {
    said += chunk;
    const found = said.match(/DevTools listening on (ws:\S+)/);
    if (found) resolve(found[1]);
  });
  child.on("exit", () => reject(new Error(said)));
});

const socket = new WebSocket(endpoint);
await new Promise((resolve) => (socket.onopen = resolve));
let lastId = 0;
const waiting = new Map();
const listeners = new Map();
socket.onmessage = ({ data }) => {
  const message = JSON.parse(data);
  if (message.id) {
    const { resolve, reject, timer } = waiting.get(message.id);
    waiting.delete(message.id);
    clearTimeout(timer);
    if (message.error) reject(new Error(message.error.message));
    else resolve(message.result);
  } else listeners.get(message.sessionId)?.(message.method, message.params);
};
const send = (method, params = {}, sessionId = undefined) =>
  new Promise((resolve, reject) => {
    const id = ++lastId;
    const timer = setTimeout(() => reject(new Error(`${method} timed out`)), 30_000);
    waiting.set(id, { resolve, reject, timer });
    socket.send(JSON.stringify({ id, method, params, sessionId }));
  });

const framesOf = (tree) => [tree.frame, ...(tree.childFrames ?? []).flatMap(framesOf)];

/** What a tree says: each unignored node's role, name and value. The root alone says nothing. */
const said = (nodes) =>
  nodes
    .filter((node) => !node.ignored && !["RootWebArea", "none", "generic", "InlineTextBox"].includes(node.role?.value))
    .map((node) => `${node.role?.value}|${node.name?.value ?? ""}|${node.value?.value ?? ""}`);

async function readTrees(sessionId) {
  const frames = framesOf((await send("Page.getFrameTree", {}, sessionId)).frameTree);
  const trees = [];
  for (const frame of frames) {
    try {
      trees.push({ frame, lines: said((await send("Accessibility.getFullAXTree", { frameId: frame.id }, sessionId)).nodes) });
    } catch (error) {
      trees.push({ frame, lines: null, error: error.message });
    }
  }
  return trees;
}

async function visible(sessionId, frameId) {
  try {
    const { backendNodeId } = await send("DOM.getFrameOwner", { frameId }, sessionId);
    const { model } = await send("DOM.getBoxModel", { backendNodeId }, sessionId);
    const { result } = await send("Runtime.callFunctionOn", {
      objectId: (await send("DOM.resolveNode", { backendNodeId }, sessionId)).object.objectId,
      functionDeclaration: "function () { return getComputedStyle(this).visibility; }", returnByValue: true,
    }, sessionId);
    return model.width > 1 && model.height > 1 && result.value === "visible";
  } catch {
    return false; // no box: not rendered
  }
}

async function scan({ port, category }) {
  const { browserContextId } = await send("Target.createBrowserContext");
  const { targetId } = await send("Target.createTarget", { url: "about:blank", browserContextId, newWindow: true });
  const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
  const requests = new Map();
  const failed = []; // {frameId, url, what}
  let loaded = false;
  listeners.set(sessionId, (method, params) => {
    if (method === "Page.loadEventFired") loaded = true;
    if (method === "Network.requestWillBeSent") requests.set(params.requestId, { frameId: params.frameId, url: params.request.url, type: params.type });
    if (method === "Network.responseReceived" && params.response.status === 404) failed.push({ frameId: params.frameId, url: params.response.url, type: params.type, what: 404 });
    if (method === "Network.loadingFailed" && !params.canceled) failed.push({ ...requests.get(params.requestId), what: params.errorText });
  });
  try {
    for (const domain of ["Page", "Network", "DOM", "Runtime", "Accessibility"]) await send(`${domain}.enable`, {}, sessionId);
    await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false }, sessionId);
    const { errorText } = await send("Page.navigate", { url: `http://capture-host:${port}/` }, sessionId);
    if (errorText) throw new Error(errorText); // a refused connection loads an error page, which would read as a still page
    for (let i = 0; i < 300 && !loaded; i++) await sleep(100);
    const hashes = [];
    let trees = [];
    const started = Date.now();
    for (let second = 0; second <= 20; second++) {
      await sleep(Math.max(0, started + second * 1000 - Date.now()));
      trees = await readTrees(sessionId);
      hashes.push(createHash("sha256").update(JSON.stringify(trees.map((tree) => tree.lines))).digest("hex").slice(0, 12));
    }
    await send("DOM.getDocument", { depth: -1, pierce: true }, sessionId);
    const broken = [];
    for (const { frame, lines, error } of trees.slice(1)) {
      // A frame's own files: its document request carries the frame's id, as do the files its document asks for.
      const missing = failed.filter((f) => f.frameId === frame.id || f.url === frame.unreachableUrl);
      if (!missing.length && !frame.unreachableUrl) continue;
      const empty = !lines?.length;
      const onlyError = !empty && lines.length <= 8 && /404|not found|error|can.t be reached|refused/i.test(lines.join(" "));
      broken.push({ url: frame.url, visible: await visible(sessionId, frame.id), empty, onlyError, error, lines: lines?.slice(0, 8), missing: missing.slice(0, 8) });
    }
    const changedAt = hashes.flatMap((hash, i) => (i > 1 && hash !== hashes[i - 1] ? [i] : []));
    return { port, category, loaded, frames: trees.length - 1, changedAfterTheFirstSecond: changedAt, frameFailures: broken };
  } finally {
    listeners.delete(sessionId);
    await send("Target.disposeBrowserContext", { browserContextId });
  }
}

const queue = [...pages];
const results = [];
await Promise.all(
  Array.from({ length: AT_ONCE }, async () => {
    while (queue.length) {
      const page = queue.shift();
      const result = await scan(page).catch((error) => ({ ...page, error: error.message }));
      results.push(result);
      console.log(results.length, JSON.stringify({ port: page.port, loaded: result.loaded, error: result.error, changed: result.changedAfterTheFirstSecond?.length, failures: result.frameFailures?.length }));
    }
  }),
);
writeFileSync(out, `${JSON.stringify({ read: new Date().toISOString(), pages: results.sort((a, b) => a.port - b.port) }, null, 1)}\n`);
socket.close();
child.kill();
