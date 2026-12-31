import { execFileSync, spawn } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { closeEdge } from "./close-edge.mjs";
import { connectWithRetries, keepEvents } from "./connect-with-retries.mjs";
import { openEdge, PAGE_LIMIT_MS, pageLoaded } from "./edge-page.mjs";

const LOG_LINES = 200;
const FOREGROUND_WINDOW = `Add-Type -Namespace Smoke -Name User -MemberDefinition '
[DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow();
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(System.IntPtr w, System.Text.StringBuilder t, int n);'
$title = New-Object System.Text.StringBuilder 256
[void][Smoke.User]::GetWindowText([Smoke.User]::GetForegroundWindow(), $title, 256)
$title.ToString()`;

/**
 * Our built NVDA: its settings, how it is started and quit, and its own log, at debugWarning. A handler that raised or a main
 * thread that froze is said there and nowhere else.
 * @param exe the built `nvda.exe`
 * @param config the configuration folder it starts with, which holds the add-on
 */
export function builtNvda(exe, config) {
  const settings = join(config, "addons", "nvdaSpeechStream", "globalPlugins", "nvdaSpeechStream", "settings.json");
  const logFolder = mkdtempSync(join(tmpdir(), "smoke-nvda-log-"));
  const log = join(logFolder, "nvda.log");
  return {
    log,
    writeSettings: (values) => writeFileSync(settings, JSON.stringify(values)),
    start: () => spawn(exe, ["--config-path", config, `--log-file=${log}`, "--log-level=15"], { stdio: "ignore" }),
    quit: (started) => quit(exe, started),
  };
}

function quit(exe, started) {
  try {
    execFileSync(exe, ["--quit"], { timeout: 30_000 });
  } catch (error) {
    console.log(`quit: ${error.message}`);
    started.kill();
  }
}

/**
 * One run of our NVDA, started at once: what it sends, the Edge open beside it, and where its last page starts. `connect` and
 * `openPage` answer with the `client` and with `seen`, every event it has had, which grows as it has more.
 */
export class NvdaSession {
  #nvda;
  #started;
  #seen = [];
  #client = undefined;
  #edge = undefined;
  #openedAfter = 0;

  /** @param nvda our built NVDA, from `builtNvda` */
  constructor(nvda) {
    this.#nvda = nvda;
    this.#started = nvda.start();
  }

  /** Connects to NVDA and keeps every event it sends from then on. */
  async connect() {
    this.#client = await connectWithRetries();
    keepEvents(this.#client, this.#seen);
    return { client: this.#client, seen: this.#seen };
  }

  /**
   * Opens a page in Edge and waits until NVDA has it.
   * @param page what is opened
   * @param page.html the page
   * @param page.title its title
   * @param page.after the `seq` past which its events count
   */
  async openPage({ html, title, after }) {
    this.#openedAfter = after;
    this.showPage(html);
    await pageLoaded(this.#client, this.#seen, { afterSeq: after, title });
    return { client: this.#client, seen: this.#seen };
  }

  /**
   * Opens a page in Edge, and does not wait for it.
   * @param html the page
   */
  showPage(html) {
    this.#edge = openEdge(html);
  }

  /** Closes Edge and waits until NVDA reports the focus somewhere else, so that the next page's events all come later. */
  async closeAndWaitForFocus() {
    const afterSeq = this.#seen.at(-1).seq;
    this.closeEdge();
    return this.#client.waitForNvdaEvent(["gainFocus"], { afterSeq, timeoutMs: PAGE_LIMIT_MS });
  }

  /**
   * What a failed run cannot be explained without: every event, whether NVDA still answers, what holds the focus, and NVDA's
   * log.
   * @param heading what is printed above the events
   */
  async explainFailure(heading) {
    console.log(heading);
    for (const event of this.#seen) console.log(JSON.stringify(event));
    await explain({ log: this.#nvda.log, client: this.#client, seen: this.#seen, openedAfter: this.#openedAfter });
  }

  /** For a run that passed too: what NVDA's watchdog did, and what the recording cost on NVDA's main thread (A11-964). */
  report() {
    report(this.#nvda.log, this.#seen);
  }

  /** Closes the client, where there is one, then Edge, and quits NVDA. */
  end() {
    this.#client?.close();
    this.quit();
  }

  /** Closes Edge, where there is one, and quits NVDA. */
  quit() {
    this.closeEdge();
    this.#nvda.quit(this.#started);
  }

  closeEdge() {
    closeEdge(this.#edge);
  }
}

/**
 * What the add-on sent after a `seq`, of one type.
 * @param seen every event of the run
 * @param after the `seq` they come after
 * @param type the events' `type`
 */
export const since = (seen, after, type) => seen.filter((event) => event.seq > after && event.type === type);

async function explain({ log, client, seen, openedAfter }) {
  await say("events from the last page opened", () => pageEvents(seen, openedAfter));
  await say("NVDA's main thread", async () => (client ? (await client.ping(), "answers") : "never connected"));
  await say("foreground window", () => execFileSync("powershell", ["-NoProfile", "-Command", FOREGROUND_WINDOW], { encoding: "utf8" }).trim());
  await say("NVDA's focus object", () => focusObject(client));
  await say("NVDA's log, its end", () => `\n${readFileSync(log, "utf8").split("\n").slice(-LOG_LINES).join("\n")}`);
}

async function say(what, read) {
  console.log(`${what}: ${await readOrWhyNot(read)}`);
}

/**
 * A part that cannot be read says why in its place, so that the parts after it are still printed.
 * @param read reads the part
 */
async function readOrWhyNot(read) {
  try {
    return await read();
  } catch (error) {
    return `unread, ${error.message}`;
  }
}

/**
 * NVDA's focus object, as NVDA itself reports it on NVDA+tab.
 * @param client the connected client
 */
async function focusObject(client) {
  const step = await client.pressScript("NVDA+tab");
  return JSON.stringify(step.utterances.map((u) => ({ text: u.text, source: u.source })));
}

/**
 * Every focus event and buffer state since the last page was opened, `afterSeq`.
 * @param seen every event of the run
 */
function pageEvents(seen, afterSeq) {
  const heard = seen.filter((event) => event.seq > afterSeq && (event.type === "event" || event.type === "buffer"));
  return `${heard.length} ${JSON.stringify(heard.map((event) => [event.type, event.name ?? event.state]))}`;
}

const FOCUS_LINES = /Starting freeze recovery|Recovered from freeze|CallCancelled|error executing event: gainFocus|nvdaSpeechStream:/;

function report(log, seen) {
  const lines = readFileSync(log, "utf8").split("\n").filter((line) => FOCUS_LINES.test(line));
  console.log(`NVDA's log, freezes and lost focus: ${lines.length} lines\n${lines.join("\n")}`);
  sayCost("bufferChange", seen.filter((event) => event.type === "bufferChange").map((event) => event.ms));
  sayCost("source.buffer", seen.flatMap((event) => event.source?.buffer?.ms ?? []));
  sayCost("source.snapshot", seen.flatMap((event) => event.source?.snapshot?.ms ?? []));
  sayCost("changes since the last speech, summed", seen.flatMap((event) => event.source?.buffer?.changeMs?.sum ?? []));
}

function sayCost(name, values) {
  console.log(`${name}: ${values.length} reads, most ${Math.max(0, ...values)} ms`);
}
