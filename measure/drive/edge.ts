import { type ChildProcess, spawn } from "node:child_process";
import { cpSync, existsSync, mkdtempSync, rmSync } from "node:fs";
import { join } from "node:path";

import type { EdgeSession, OpenEdgeOptions, PageTargetResult, Reply,Target } from "./edge.types.ts";

/**
 * Edge for the drive: the flags the worker launches it with (`screenreader-worker/src/browsers.ts`, at the commit the report names),
 * written out here because a repository uses another only through its published package (ADR 0045). Its own CDP port and a COPY of
 * the worker's profile: no first-run screen, and the worker's profile is never touched.
 */
export const EDGE_FLAGS = [
  "--no-first-run", "--no-default-browser-check", "--window-size=1920,1080", "--start-maximized", "--disable-session-crashed-bubble",
  "--disable-features=msEdgeWelcomePage,AutofillServerCommunication,AutofillAddressProfileSavePrompt,AutofillEnableAccountWalletStorage,msEdgeImageMagnifyUI",
  "--disable-sync", "--disable-background-networking", "--disable-save-password-bubble",
  "--force-prefers-reduced-motion", "--disable-smooth-scrolling",
];

/**
 * What the worker's reset does to the document (`FOCUS_RESET_EXPRESSION`): blur what holds focus, then focus and remove a temporary
 * anchor at the top so Chromium's sequential-focus starting point is the document's start. Its focus-event listeners are not here:
 * the drive installs none.
 */
const FOCUS_RESET = `(() => {
  const el = document.activeElement;
  const hadFocus = !!el && el !== document.body;
  let startMoved = false;
  if (hadFocus) el.blur();
  if (document.body) {
    const anchor = document.createElement("span");
    anchor.setAttribute("tabindex", "-1");
    document.body.insertBefore(anchor, document.body.firstChild);
    try { anchor.focus({ preventScroll: true }); startMoved = document.activeElement === anchor; anchor.blur(); } finally { anchor.remove(); }
  }
  return { blurred: hadFocus, startMoved };
})()`;

/**
 * Opens `url` in Edge with its own CDP port and a copy of the worker's profile. `close` removes the copy.
 * @param url the page to open
 * @param options the CDP port, where the copy goes, and which profile is copied
 */
export async function openEdge(url: string, options: OpenEdgeOptions): Promise<EdgeSession> {
  const port = options.port ?? 9333;
  const profile = copyProfile(options);
  const child = spawn(edgeExecutable(), [...EDGE_FLAGS, `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, `--app=${url}`], { stdio: "ignore" });
  await waitForPageTarget(port);
  return edgeSession(child, port, profile);
}

function copyProfile(options: OpenEdgeOptions): string {
  const profile = mkdtempSync(join(options.scratch, "edge-profile-"));
  const source = options.sourceProfile ?? workerProfile();
  if (existsSync(source)) cpSync(source, profile, { recursive: true });
  return profile;
}

async function waitForPageTarget(port: number): Promise<void> {
  const started = Date.now();
  while (await isPageTargetMissing(port, started)) await delay(250);
}

/** Throws the last failure once Edge has had 30 s since `started` to show a page on `port`. */
async function isPageTargetMissing(port: number, started: number): Promise<boolean> {
  try {
    await pageTarget(port);
    return false;
  } catch (error) {
    if (Date.now() - started > 30_000) throw error;
    return true;
  }
}

function edgeSession(child: ChildProcess, port: number, profile: string): EdgeSession {
  return {
    child, port, profile,
    readyState: async () => String(await evaluate(port, "document.readyState")),
    resetFocus: () => evaluate(port, FOCUS_RESET),
    close: async () => {
      child.kill();
      await delay(500);
      rmSync(profile, { recursive: true, force: true });
    },
  };
}

function delay(ms: number): Promise<void> {
  return new Promise<void>((resolve) => setTimeout(resolve, ms));
}

async function pageTarget(port: number): Promise<PageTargetResult> {
  const response = await fetch(`http://127.0.0.1:${port}/json`);
  const targets = (await response.json()) as Target[];
  const page = targets.find((target) => target.type === "page");
  if (!page) throw new Error("Edge has no page target yet");
  return page;
}

/** One Runtime.evaluate of `expression` on the page target of the Edge at CDP `port`, through Node's own WebSocket. */
async function evaluate(port: number, expression: string): Promise<unknown> {
  const { webSocketDebuggerUrl } = await pageTarget(port);
  const socket = new WebSocket(webSocketDebuggerUrl);
  try {
    await opened(socket);
    return await evaluateOn(socket, expression);
  } finally {
    socket.close();
  }
}

function opened(socket: WebSocket): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    socket.addEventListener("open", () => resolve());
    socket.addEventListener("error", () => reject(new Error("CDP: cannot connect")));
  });
}

async function evaluateOn(socket: WebSocket, expression: string): Promise<unknown> {
  const reply = await replyTo(socket, JSON.stringify({ id: 1, method: "Runtime.evaluate", params: { expression, returnByValue: true } }));
  if (reply.result?.exceptionDetails) throw new Error("CDP: the expression threw");
  return reply.result?.result?.value;
}

/** Sends `request`, whose id must be 1, on `socket`, and waits 5 s for the message that answers it. */
function replyTo(socket: WebSocket, request: string): Promise<Reply> {
  return new Promise<Reply>((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("CDP: no answer in 5 s")), 5000);
    socket.addEventListener("message", (message) => {
      const reply = JSON.parse(String(message.data)) as Reply;
      if (reply.id !== 1) return;
      clearTimeout(timer);
      resolve(reply);
    });
    socket.send(request);
  });
}

export function workerProfile(environment: NodeJS.ProcessEnv = process.env): string {
  return String.raw`${environment.LOCALAPPDATA ?? environment.TEMP ?? ""}\a11y-witness\edge-profile`;
}

export function edgeExecutable(environment: NodeJS.ProcessEnv = process.env): string {
  const candidates = [String.raw`${environment["ProgramFiles(x86)"] ?? "C:\\Program Files (x86)"}\Microsoft\Edge\Application\msedge.exe`, String.raw`${environment.ProgramFiles ?? "C:\\Program Files"}\Microsoft\Edge\Application\msedge.exe`];
  const found = candidates.find((path) => existsSync(path));
  if (!found) throw new Error("Edge is not installed where the worker looks for it");
  return found;
}
