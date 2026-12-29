// A generated page in Edge for the Windows smoke tests, and the wait for NVDA to have it. Needs Windows.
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

/** Minimises and restores the Edge window showing `title`: a window already in front gives NVDA no new event otherwise. */
function bringForward(title) {
  const script = `Add-Type -Namespace Smoke -Name Window -MemberDefinition '
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr w, int command);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr w);'
$edge = Get-Process msedge | Where-Object { $_.MainWindowTitle -like '${title}*' } | Select-Object -First 1
if (-not $edge) { 'no window with that title'; exit }
[void][Smoke.Window]::ShowWindow($edge.MainWindowHandle, 6)
Start-Sleep -Milliseconds 500
[void][Smoke.Window]::ShowWindow($edge.MainWindowHandle, 9)
"restored, in front: $([Smoke.Window]::SetForegroundWindow($edge.MainWindowHandle))"`;
  let said;
  try {
    said = execFileSync("powershell", ["-NoProfile", "-Command", script], { encoding: "utf8" }).trim();
  } catch (error) {
    said = error.message; // thrown from a timer it would end the test with no account of why
  }
  console.log(`NVDA did not have "${title}" in ${THERE_LIMIT_MS / 1000} s; bringing its window to the front again: ${said}`);
}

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

/** One expression evaluated in the page titled `title`, over the DevTools socket of an Edge opened with `port`. */
export async function inPage(port, title, expression) {
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const page = targets.find((target) => target.type === "page" && target.title === title);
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

/** `front` is how the window is brought forward, and when: the tests give their own. */
export async function pageLoaded(client, seen, afterSeq, title, front = { bringForward, limitMs: THERE_LIMIT_MS }) {
  let thereAt = null;
  const there = (event) => (thereAt = pageThereAt(upTo(seen, event), afterSeq, title)) !== null;
  await loadedOrBroughtForward(client.waitFor(there, { afterSeq, timeoutMs: PAGE_LIMIT_MS }, `the page "${title}"`), {
    // The same test as the wait's: a nameless document's ready buffer, or the window's name, is not the page (A11-1075).
    there: () => pageThereAt(seen, afterSeq, title) !== null,
    bringForward: () => front.bringForward(title),
    limitMs: front.limitMs,
  });
  await client.waitForSettled({ afterSeq: thereAt });
}

/**
 * The mode after a reload, made at `reloadedAt`, of the page titled `title`. No mode: NVDA has no live document. The worker
 * then asks for the focus, and so does this (A11-1075).
 */
export async function modeAfterReload(client, seen, { reloadedAt, title, modeNow, front }) {
  const mode = await modeNow();
  if (mode !== null) return mode;
  console.log("no mode after the reload; asking for the focus");
  const answer = await client.askForFocus();
  assert.equal(answer.inDocument, true, "the focus found in a page is not in a web document");
  await client.waitForSettled({ afterSeq: answer.seq }); // first, so that the queued focus has been taken
  await pageLoaded(client, seen, reloadedAt, title, front); // since the reload: the old document's events do not count
  return modeNow();
}
