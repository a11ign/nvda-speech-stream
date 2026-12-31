/** The headless browser of the scan and its raw DevTools protocol socket: no package is needed. */
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

/**
 * Starts `browser` with a fresh profile and waits for it to say where its DevTools listens; `host` is the shared page
 * server's `--bind`, which `capture-host` resolves to. It runs without a sandbox, as Playwright launches it: this host
 * allows none.
 */
export async function launchBrowser(browser, host) {
  const profile = mkdtempSync(join(tmpdir(), "scan-"));
  const child = spawn(browser, [
    "--remote-debugging-port=0", "--no-sandbox",
    `--user-data-dir=${profile}`, "--window-size=1920,1080",
    `--host-resolver-rules=MAP capture-host ${host}`, "--disable-features=IsolateOrigins,site-per-process",
    "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "about:blank",
  ], { stdio: ["ignore", "ignore", "pipe"] });
  return { child, endpoint: await endpointOf(child) };
}

/** The address `child` prints for its DevTools. Rejects with all it said when it exits first. */
function endpointOf(child) {
  return new Promise((resolve, reject) => {
    let said = "";
    child.stderr.on("data", (chunk) => {
      said += chunk;
      const found = said.match(/DevTools listening on (ws:\S+)/);
      if (found) resolve(found[1]);
    });
    child.on("exit", () => reject(new Error(said)));
  });
}

/** One open DevTools socket: answers go back to their calls, events to the listener of their session. */
export class BrowserConnection {
  #socket;
  #lastId = 0;
  #waiting = new Map();
  #listeners = new Map();

  /** Takes over the messages of an open `socket`. */
  constructor(socket) {
    this.#socket = socket;
    socket.addEventListener("message", ({ data }) => this.#receive(JSON.parse(data)));
  }

  /** Opens the socket at `endpoint`. */
  static async open(endpoint) {
    const socket = new WebSocket(endpoint);
    await new Promise((resolve) => (socket.onopen = resolve));
    return new BrowserConnection(socket);
  }

  /** Calls `method` with `parameters`, on the session `sessionId` when there is one. Fails after 30 seconds. */
  send(method, parameters = {}, sessionId = undefined) {
    return new Promise((resolve, reject) => {
      const id = ++this.#lastId;
      const timer = setTimeout(() => reject(new Error(`${method} timed out`)), 30_000);
      this.#waiting.set(id, { resolve, reject, timer });
      this.#socket.send(JSON.stringify({ id, method, params: parameters, sessionId }));
    });
  }

  /** Gives every event of the session `sessionId` to `listener`, as its method and parameters. */
  listen(sessionId, listener) {
    this.#listeners.set(sessionId, listener);
  }

  /** Drops the events of the session `sessionId` from now on. */
  unlisten(sessionId) {
    this.#listeners.delete(sessionId);
  }

  close() {
    this.#socket.close();
  }

  #receive(message) {
    if (!message.id) {
      this.#listeners.get(message.sessionId)?.(message.method, message.params);
      return;
    }
    this.#answer(message);
  }

  #answer({ id, error, result }) {
    const { resolve, reject, timer } = this.#waiting.get(id);
    this.#waiting.delete(id);
    clearTimeout(timer);
    if (error) reject(new Error(error.message));
    else resolve(result);
  }
}
