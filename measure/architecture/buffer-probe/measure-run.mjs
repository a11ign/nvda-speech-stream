/** One run of one page. `mailbox` carries the commands to the probe add-on inside NVDA. */
import { nvda } from "@guidepup/guidepup";

import { closeEdge, openEdge } from "./edge-window.mjs";

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

/**
 * The entry for run number `run` of `page`, asked through `mailbox`: the one-go read, the real-key walk, and the buffer
 * again. Errors are kept in the entry, not thrown.
 */
export async function measureRun(mailbox, page, run) {
  closeEdge();
  openEdge(page);
  return new PageRun(mailbox, { page, run }).measure();
}

/** One run on the open page. Its entry fills as the readings come, so that an error keeps what was already read. */
class PageRun {
  #mailbox;
  #entry;

  /** Starts from `entry`, which names the page and the run, and asks through `mailbox`. */
  constructor(mailbox, entry) {
    this.#mailbox = mailbox;
    this.#entry = entry;
  }

  /** Reads and walks the page; an error stops the filling and is kept in the entry. */
  async measure() {
    try {
      await this.#readAndWalk();
      return this.#entry;
    } catch (error) {
      this.#entry.error = String(error?.stack ?? error).slice(0, 1500);
      return this.#entry;
    }
  }

  /**
   * The one-go read comes first, with no key pressed: the page is exactly as it loaded. The buffer is read once more after
   * the walk: did walking change what is in it?
   */
  async #readAndWalk() {
    this.#entry.stateBefore = await reachDocument(this.#mailbox, this.#entry.page);
    this.#entry.buffer = await this.#mailbox.ask("buffer");
    await this.#walk(this.#entry.buffer.lines?.length ?? 0);
    this.#entry.bufferAfter = await this.#mailbox.ask("buffer");
  }

  /** Walks `lineCount` lines with real key presses, one per line, recorded by the probe from NVDA's own speech hook. */
  async #walk(lineCount) {
    await this.#mailbox.ask("walk-start");
    const walkBegan = Date.now();
    await pressThrough(lineCount);
    this.#entry.walkWallMs = Date.now() - walkBegan;
    this.#entry.walkKeys = lineCount;
    await sleep(1500);
    this.#entry.walk = await this.#mailbox.ask("walk-stop");
  }
}

/** Goes to the top, then presses ArrowDown until `lineCount` lines have been reached. */
async function pressThrough(lineCount) {
  await nvda.press("Control+Home");
  for (let i = 1; i < lineCount; i++) await nvda.press("ArrowDown");
}

/** Waits for `page` to be NVDA's browse-mode document, asking through `mailbox`, a bounded number of times. */
async function reachDocument(mailbox, page) {
  for (let attempt = 0; attempt < 4; attempt++) {
    const state = await lookForDocument(mailbox, attempt === 0 ? 6000 : 2000);
    if (state) return state;
  }
  throw new Error(`NVDA never showed ${page} as a browse-mode document`);
}

/** After `wait` ms, NVDA's state from `mailbox` if it shows a browse document; otherwise nudges the focus into the page. */
async function lookForDocument(mailbox, wait) {
  await sleep(wait);
  const state = await mailbox.ask("state");
  if (state.ok && state.hasBrowseDocument) return state;
  await nvda.press("F6");
  return null;
}
