import assert from "node:assert/strict";
import { type ChildProcess, spawn } from "node:child_process";
import { afterEach, test } from "node:test";

import { SpeechStreamClient } from "./client.ts";

const spawned: ChildProcess[] = [];

afterEach(() => {
  for (const child of spawned.splice(0)) child.stdin?.end();
});

test("the client reads what the add-on's own Python core sends, and its keys reach that core", async () => {
  const port = await startCore();
  const client = await SpeechStreamClient.connect({ port, token: "interop-token" });
  try {
    await assertClientTalksToCore(client, port);
  } finally {
    client.close();
  }
});

/** Starts the add-on's Python core, and resolves with the port it listens on. */
function startCore(): Promise<number> {
  const script = new URL("../test/interop_server.py", import.meta.url).pathname;
  const child = spawn("python3", ["-I", script], { stdio: ["pipe", "pipe", "inherit"] });
  spawned.push(child);
  return new Promise<number>((resolve, reject) => {
    child.once("error", reject);
    child.stdout?.once("data", (chunk: Buffer) => resolve(Number(chunk.toString().trim())));
  });
}

/**
 * What the core says reaches `client`, and what `client` sends reaches the core.
 * @param client connected to the core
 * @param port where the core listens, for a second client with a wrong token
 */
async function assertClientTalksToCore(client: SpeechStreamClient, port: number): Promise<void> {
  assert.equal(client.hello.nvda, "interop");
  const step = await client.press("tab");
  assert.deepEqual(client.phraseLog(step), ["landmark context", "tab"]);
  assert.equal(step.gesture.commandId, step.idle.commandId);
  const scripted = await client.pressScript("h");
  assert.deepEqual(client.phraseLog({ ...step, utterances: scripted.utterances }), ["landmark context", "h"]);
  await client.ping(2000);
  await assert.rejects(SpeechStreamClient.connect({ port, token: "guess" }), /refused: wrong session token/);
}
