import assert from "node:assert/strict";

import { nvda } from "@guidepup/guidepup";

import { connectWithRetries, keepEvents } from "./connect-with-retries.mjs";
import { rehearseFaults } from "./fault-rehearsal.mjs";
import { checkNearLine } from "./near-line.mjs";

await nvda.start();
try {
  await checkTheAddOn();
  await rehearseFaults();
} finally {
  await nvda.stop();
}

/**
 * The Windows smoke test (A11-794): NVDA, started by guidepup's own launcher with the add-on in its config, says something
 * and the client reads it. Run by `.github/workflows/windows-smoke.yml` only; it needs Windows, NVDA and @guidepup/guidepup.
 */
async function checkTheAddOn() {
  const client = await connectWithRetries();
  console.log("hello:", JSON.stringify(client.hello));
  assert.equal(client.hello.commands, true);
  await checkOneKey(client);
  await checkKeyWindows(client);
  await checkNear(client);
  client.close();
  console.log("smoke ok: hello, one speech, one idle, what is near the next line");
}

/**
 * NVDA+F12 says the time: speech that does not depend on any window being open.
 * @param client the connected client
 */
async function checkOneKey(client) {
  const step = await client.press("NVDA+f12");
  console.log("step:", JSON.stringify({ utterances: client.phraseLog(step), durationMs: step.durationMs, idle: step.idle }));
  assert.ok(step.utterances.length > 0, "NVDA said nothing for NVDA+F12");
  assert.equal(step.idle.type, "idle");
}

/**
 * A11-799: a key carries its own window, and idle reports the value it used.
 * @param client the connected client
 */
async function checkKeyWindows(client) {
  const quick = await client.press("NVDA+f12", { settleMs: 250 });
  assert.equal(quick.idle.settleMs, 250, "idle did not report the key's own window");
  const dflt = await client.press("NVDA+f12");
  assert.equal(dflt.idle.settleMs, client.hello.settleMs, "a key without a window must use the setting");
  console.log("per-key window ok: 250 then", dflt.idle.settleMs);
}

async function checkNear(client) {
  const seen = [];
  keepEvents(client, seen);
  await checkNearLine(client, seen);
}
