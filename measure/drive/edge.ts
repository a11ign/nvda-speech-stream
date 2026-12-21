import { type ChildProcess, spawn } from "node:child_process";
import { cpSync, existsSync, mkdtempSync, rmSync } from "node:fs";
import { join } from "node:path";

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

export interface EdgeSession {
  child: ChildProcess;
  port: number;
  profile: string;
  /** `document.readyState` of the page's own frame. */
  readyState(): Promise<string>;
  /** The worker's focus reset, over CDP. */
  resetFocus(): Promise<unknown>;
  close(): Promise<void>;
}

// What the worker's reset does to the document (`FOCUS_RESET_EXPRESSION`): blur what holds focus, then focus and remove a temporary
// anchor at the top so Chromium's sequential-focus starting point is the document's start. Its focus-event listeners are not here:
// the drive installs none.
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

export function edgeExecutable(env: NodeJS.ProcessEnv = process.env): string {
  const candidates = [`${env["ProgramFiles(x86)"] ?? "C:\\Program Files (x86)"}\\Microsoft\\Edge\\Application\\msedge.exe`, `${env.ProgramFiles ?? "C:\\Program Files"}\\Microsoft\\Edge\\Application\\msedge.exe`];
  const found = candidates.find((path) => existsSync(path));
  if (!found) throw new Error("Edge is not installed where the worker looks for it");
  return found;
}

export function workerProfile(env: NodeJS.ProcessEnv = process.env): string {
  return `${env.LOCALAPPDATA ?? env.TEMP ?? ""}\\a11y-witness\\edge-profile`;
}

async function pageTarget(port: number): Promise<{ webSocketDebuggerUrl: string }> {
  const targets = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()) as { type: string; webSocketDebuggerUrl: string }[];
  const page = targets.find((target) => target.type === "page");
  if (!page) throw new Error("Edge has no page target yet");
  return page;
}

/** One Runtime.evaluate on the page target, through Node's own WebSocket. */
async function evaluate(port: number, expression: string): Promise<unknown> {
  const { webSocketDebuggerUrl } = await pageTarget(port);
  const socket = new WebSocket(webSocketDebuggerUrl);
  try {
    await new Promise<void>((resolve, reject) => {
      socket.addEventListener("open", () => resolve());
      socket.addEventListener("error", () => reject(new Error("CDP: cannot connect")));
    });
    return await new Promise<unknown>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("CDP: no answer in 5 s")), 5000);
      socket.addEventListener("message", (message) => {
        const reply = JSON.parse(String(message.data)) as { id?: number; result?: { result?: { value?: unknown }; exceptionDetails?: unknown } };
        if (reply.id !== 1) return;
        clearTimeout(timer);
        if (reply.result?.exceptionDetails) reject(new Error("CDP: the expression threw"));
        else resolve(reply.result?.result?.value);
      });
      socket.send(JSON.stringify({ id: 1, method: "Runtime.evaluate", params: { expression, returnByValue: true } }));
    });
  } finally {
    socket.close();
  }
}

/** Opens `url` in Edge with its own CDP port and a copy of the worker's profile. `close` removes the copy. */
export async function openEdge(url: string, options: { port?: number; scratch: string; sourceProfile?: string }): Promise<EdgeSession> {
  const port = options.port ?? 9333;
  const profile = mkdtempSync(join(options.scratch, "edge-profile-"));
  const source = options.sourceProfile ?? workerProfile();
  if (existsSync(source)) cpSync(source, profile, { recursive: true });
  const child = spawn(edgeExecutable(), [...EDGE_FLAGS, `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, `--app=${url}`], { stdio: "ignore" });
  const started = Date.now();
  for (;;) {
    try {
      await pageTarget(port);
      break;
    } catch (error) {
      if (Date.now() - started > 30_000) throw error;
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
  }
  return {
    child, port, profile,
    readyState: async () => String(await evaluate(port, "document.readyState")),
    resetFocus: () => evaluate(port, FOCUS_RESET),
    close: async () => {
      child.kill();
      await new Promise((resolve) => setTimeout(resolve, 500));
      rmSync(profile, { recursive: true, force: true });
    },
  };
}
