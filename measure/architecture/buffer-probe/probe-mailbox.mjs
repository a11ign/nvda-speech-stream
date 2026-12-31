/** The folder the probe add-on reads commands from and writes its answers to. */
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const FOLDER = join(tmpdir(), "bufferprobe");
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

/** Sends the add-on numbered commands, one `cmd-<n>.json` each, and reads the `out-<n>.json` it answers with. */
export class ProbeMailbox {
  #sent = 0;

  /** Makes the folder, so that the first command has a place to go. */
  static create() {
    mkdirSync(FOLDER, { recursive: true });
    return new ProbeMailbox();
  }

  /** The add-on's answer to `command`. An older answer under the same number is removed first. */
  async ask(command) {
    const number = String(++this.#sent);
    const answer = join(FOLDER, `out-${number}.json`);
    rmSync(answer, { force: true });
    writeFileSync(join(FOLDER, `cmd-${number}.json`), JSON.stringify({ cmd: command }));
    return answerAt(answer, command);
  }
}

/** Waits for the file at `path`, the answer to `command`, and reads it. Gives up after 20 seconds. */
async function answerAt(path, command) {
  const until = Date.now() + 20_000;
  while (Date.now() < until) {
    if (existsSync(path)) return JSON.parse(readFileSync(path, "utf8"));
    await sleep(50);
  }
  throw new Error(`the probe add-on did not answer "${command}" in 20000 ms`);
}
