// The Windows smoke test (A11-794): NVDA, started by guidepup's own launcher with the add-on in its config, says something
// and the client reads it. Run by `.github/workflows/windows-smoke.yml` only; it needs Windows, NVDA and @guidepup/guidepup.
import { nvda } from "@guidepup/guidepup";
import assert from "node:assert/strict";
import { SpeechStreamClient } from "../client/index.ts";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function connectWithRetries() {
  for (let attempt = 1; attempt <= 30; attempt++) {
    try {
      return await SpeechStreamClient.connect({ connectTimeoutMs: 3000 });
    } catch (error) {
      console.log(`connect attempt ${attempt}: ${error.message}`);
      await sleep(2000);
    }
  }
  throw new Error("the add-on never answered on 127.0.0.1:6850");
}

await nvda.start();
try {
  const client = await connectWithRetries();
  console.log("hello:", JSON.stringify(client.hello));
  assert.equal(client.hello.commands, true);
  // NVDA+F12 says the time: speech that does not depend on any window being open.
  const step = await client.press("NVDA+f12");
  console.log("step:", JSON.stringify({ utterances: client.phraseLog(step), durationMs: step.durationMs, idle: step.idle }));
  assert.ok(step.utterances.length >= 1, "NVDA said nothing for NVDA+F12");
  assert.equal(step.idle.type, "idle");
  client.close();
  console.log("smoke ok: hello, one speech, one idle");
} finally {
  await nvda.stop();
}
