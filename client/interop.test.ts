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
  const client = await SpeechStreamClient.connect({ port });
  try {
    assert.equal(client.hello.nvda, "interop");
    const step = await client.press("tab");
    assert.deepEqual(client.phraseLog(step), ["landmark context", "tab"]);
    assert.equal(step.gesture.commandId, step.idle.commandId);
  } finally {
    client.close();
  }
});
