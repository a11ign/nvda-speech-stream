import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

import { loadedOrBroughtForward, pageThereAt, upTo } from "./heard-from-page.mjs";

export const PAGE_LIMIT_MS = 90_000;
const THERE_LIMIT_MS = 10_000;
const DEVTOOLS_LIMIT_MS = 10_000;

/**
 * A generated page in Edge for the Windows smoke tests. Needs Windows.
 * @param html the page
 * @param flags further arguments for Edge
 */
export function openEdge(html, flags = []) {
  const folder = mkdtempSync(join(tmpdir(), "smoke-edge-"));
  const page = join(folder, "page.html");
  writeFileSync(page, html);
  const installed = [process.env["ProgramFiles(x86)"], process.env.ProgramFiles]
    .map((root) => join(root ?? "", "Microsoft", "Edge", "Application", "msedge.exe"))
    .find((path) => existsSync(path));
  assert.ok(installed, "no msedge.exe on this machine");
  return spawn(installed, [`--user-data-dir=${join(folder, "profile")}`, "--no-first-run", "--no-default-browser-check", "--new-window", ...flags, pathToFileURL(page).href], { stdio: "ignore" });
}

/**
 * One expression evaluated in the page titled `title`, over the DevTools socket of an Edge opened with `port`.
 * @param port the Edge's remote debugging port
 * @param title the page's title
 * @param expression the JavaScript to evaluate
 */
export async function inPage(port, title, expression) {
  const socket = new WebSocket(await debuggerUrl(port, title));
  try {
    return await evaluated(socket, expression);
  } finally {
    socket.close();
  }
}

async function debuggerUrl(port, title) {
  const response = await fetch(`http://127.0.0.1:${port}/json/list`);
  const targets = await response.json();
  const page = targets.find((target) => target.type === "page" && target.title === title);
  assert.ok(page, "DevTools lists no page with the test's title");
  return page.webSocketDebuggerUrl;
}

function evaluated(socket, expression) {
  return new Promise((resolve, reject) => {
    setTimeout(() => reject(new Error(`DevTools did not answer in ${DEVTOOLS_LIMIT_MS} ms`)), DEVTOOLS_LIMIT_MS).unref();
    socket.addEventListener("error", () => reject(new Error("the DevTools socket failed")));
    socket.addEventListener("message", ({ data }) => resolve(JSON.parse(data).result.result.value));
    socket.addEventListener("open", () => socket.send(JSON.stringify({ id: 1, method: "Runtime.evaluate", params: { expression, returnByValue: true } })));
  });
}

/**
 * The mode after a reload, made at `reloadedAt`, of the page titled `title`. No mode: NVDA has no live document. The worker
 * then asks for the focus, and so does this (A11-1075). The queued focus is taken before the page is waited for, and only what
 * came since the reload counts: the old document's events do not.
 * @param client the connected client
 * @param seen every event the client has had
 * @param reload the reload that was made
 * @param reload.reloadedAt the `seq` at which it was made
 * @param reload.title the title of the reloaded page
 * @param reload.modeNow asks NVDA which mode it is in
 * @param reload.front as for `pageLoaded`
 */
export async function modeAfterReload(client, seen, { reloadedAt, title, modeNow, front }) {
  const mode = await modeNow();
  if (mode !== null) return mode;
  console.log("no mode after the reload; asking for the focus");
  const answer = await client.askForFocus();
  assert.equal(answer.inDocument, true, "the focus found in a page is not in a web document");
  await client.waitForSettled({ afterSeq: answer.seq });
  await pageLoaded(client, seen, { afterSeq: reloadedAt, title, front });
  return modeNow();
}

/**
 * Waits until NVDA has the page titled `title` and has settled. A nameless document's ready buffer, or the window's name, is
 * not the page (A11-1075).
 * @param client the connected client
 * @param seen every event the client has had
 * @param page the page waited for
 * @param page.afterSeq the `seq` past which events count
 * @param page.title how its document name starts
 * @param page.front how its window is brought forward, and when: the tests give their own
 */
export async function pageLoaded(client, seen, { afterSeq, title, front = { bringForward, limitMs: THERE_LIMIT_MS } }) {
  let thereAt = null;
  const waited = client.waitFor((event) => (thereAt = pageThereAt(upTo(seen, event), afterSeq, title)) !== null, { afterSeq, timeoutMs: PAGE_LIMIT_MS }, `the page "${title}"`);
  await loadedOrBroughtForward(waited, {
    there: () => pageThereAt(seen, afterSeq, title) !== null,
    bringForward: () => front.bringForward(title),
    limitMs: front.limitMs,
  });
  await client.waitForSettled({ afterSeq: thereAt });
}

/** Minimises and restores the Edge window showing `title`: a window already in front gives NVDA no new event otherwise. */
function bringForward(title) {
  const said = powershellSaid(restoreScript(title));
  console.log(`NVDA did not have "${title}" in ${THERE_LIMIT_MS / 1000} s; bringing its window to the front again: ${said}`);
}

function restoreScript(title) {
  return `Add-Type -Namespace Smoke -Name Window -MemberDefinition '
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr w, int command);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr w);'
$edge = Get-Process msedge | Where-Object { $_.MainWindowTitle -like '${title}*' } | Select-Object -First 1
if (-not $edge) { 'no window with that title'; exit }
[void][Smoke.Window]::ShowWindow($edge.MainWindowHandle, 6)
Start-Sleep -Milliseconds 500
[void][Smoke.Window]::ShowWindow($edge.MainWindowHandle, 9)
"restored, in front: $([Smoke.Window]::SetForegroundWindow($edge.MainWindowHandle))"`;
}

/**
 * A failure is given as its message: thrown from a timer it would end the test with no account of why.
 * @param script the PowerShell to run
 */
function powershellSaid(script) {
  try {
    return execFileSync("powershell", ["-NoProfile", "-Command", script], { encoding: "utf8" }).trim();
  } catch (error) {
    return error.message;
  }
}
