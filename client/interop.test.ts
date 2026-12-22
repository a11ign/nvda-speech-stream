import assert from "node:assert/strict";
import { type ChildProcess, spawn } from "node:child_process";
import { afterEach, test } from "node:test";
import { SpeechStreamClient } from "./client.ts";

let child: ChildProcess | undefined;

afterEach(() => {
  child?.stdin?.end();
  child = undefined;
});

test("the client reads what the add-on's own Python core sends, and its keys reach that core", async () => {
  const script = new URL("../test/interop_server.py", import.meta.url).pathname;
  child = spawn("python3", ["-I", script], { stdio: ["pipe", "pipe", "inherit"] });
  const port = await new Promise<number>((resolve, reject) => {
    child?.once("error", reject);
    child?.stdout?.once("data", (chunk: Buffer) => resolve(Number(chunk.toString().trim())));
  });
  const client = await SpeechStreamClient.connect({ port, token: "interop-token" });
  try {
    assert.equal(client.hello.nvda, "interop");
    const step = await client.press("tab");
    assert.deepEqual(client.phraseLog(step), ["landmark context", "tab"]);
    assert.equal(step.gesture.commandId, step.idle.commandId);
    const scripted = await client.pressScript("h");
    assert.deepEqual(client.phraseLog({ ...step, utterances: scripted.utterances }), ["landmark context", "h"]);
    await client.ping(2000);
    await assert.rejects(SpeechStreamClient.connect({ port, token: "guess" }), /refused: wrong session token/);
  } finally {
    client.close();
  }
});
