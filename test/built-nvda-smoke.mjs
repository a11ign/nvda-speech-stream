// The smoke test of OUR NVDA build (A11-814): the built nvda.exe starts with a configuration folder, the add-on in it says
// hello with the pinned version, and it speaks. Run by `.github/workflows/build-nvda.yml` only; it needs Windows.
//
//   node test/built-nvda-smoke.mjs <nvda.exe> <config folder> <version>
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { SpeechStreamClient } from "../client/index.ts";

const [exe, config, version] = process.argv.slice(2);
assert.ok(exe && config && version, "usage: built-nvda-smoke.mjs <nvda.exe> <config folder> <version>");

async function connectWithRetries() {
  for (let attempt = 1; attempt <= 30; attempt++) {
    try {
      return await SpeechStreamClient.connect({ connectTimeoutMs: 3000 });
    } catch (error) {
      console.log(`connect attempt ${attempt}: ${error.message}`);
      await new Promise((resolve) => setTimeout(resolve, 2000));
    }
  }
  throw new Error("the add-on never answered on 127.0.0.1:6850");
}

const started = spawn(exe, ["--config-path", config], { stdio: "ignore" });
try {
  const client = await connectWithRetries();
  console.log("hello:", JSON.stringify(client.hello));
  assert.equal(client.hello.nvda, version);
  // NVDA+F12 says the time: speech that does not depend on any window being open.
  const step = await client.press("NVDA+f12");
  console.log("said:", JSON.stringify(client.phraseLog(step)));
  assert.ok(step.utterances.length >= 1, "NVDA said nothing for NVDA+F12");
  client.close();
} finally {
  try {
    execFileSync(exe, ["--quit"], { timeout: 30_000 });
  } catch (error) {
    console.log(`quit: ${error.message}`);
    started.kill();
  }
}
