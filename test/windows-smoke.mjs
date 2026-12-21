// The Windows smoke test (A11-794): NVDA, started by guidepup's own launcher with the add-on in its config, says something
// and the client reads it. Run by `.github/workflows/windows-smoke.yml` only; it needs Windows, NVDA and @guidepup/guidepup.
import { nvda } from "@guidepup/guidepup";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { SpeechStreamClient } from "../client/index.ts";
import { FAULT_TIMES, runFault } from "../measure/drive/faults.ts";
import { TcpHelper } from "../measure/drive/helper.ts";
import { JsonlLog } from "../measure/drive/log.ts";
import { FaultProxy } from "../measure/drive/proxy.ts";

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
  // A11-799: a key carries its own window, and idle reports the value it used.
  const quick = await client.press("NVDA+f12", { settleMs: 250 });
  assert.equal(quick.idle.settleMs, 250, "idle did not report the key's own window");
  const dflt = await client.press("NVDA+f12");
  assert.equal(dflt.idle.settleMs, client.hello.settleMs, "a key without a window must use the setting");
  console.log("per-key window ok: 250 then", dflt.idle.settleMs);
  client.close();
  console.log("smoke ok: hello, one speech, one idle");
  await rehearseFaults();
} finally {
  await nvda.stop();
}

// The rehearsal of the drive's helper and faults against a real NVDA (A11-799). A fault that cannot run is reported and the job goes on:
// this job is not part of the merge gate, and what the hold needs to know is which of them work here before it takes two boxes.
async function rehearseFaults() {
  const helperProcess = spawn("pwsh", ["-NoProfile", "-File", "measure/drive/helper.ps1", "-Port", "6860"], { stdio: ["ignore", "pipe", "inherit"] });
  const proxy = await FaultProxy.start({ port: 6850 });
  let helper;
  try {
    await new Promise((resolve, reject) => {
      helperProcess.stdout.on("data", (chunk) => String(chunk).includes("listening") && resolve());
      helperProcess.on("exit", () => reject(new Error("the helper ended before it listened")));
      setTimeout(() => reject(new Error("the helper never listened")), 30000);
    });
    helper = await TcpHelper.connect(6860);
    const key = "NVDA+f12";
    await helper.sendKey("control"); // SendInput reaches NVDA's keyboard hook
    console.log("RESCUE sendKey control: ok, nvda pid", await helper.nvdaPid());
    const lines = [];
    const log = new JsonlLog((line) => lines.push(line));
    const connect = () => SpeechStreamClient.connect({ port: proxy.port, connectTimeoutMs: 5000, heartbeatTimeoutMs: 3000, stepTimeoutMs: 10000 });
    const env = { connect, proxy, helper, log, sleep, now: () => performance.now(), key, settleMs: 250, clean: [], suspendWatchMs: 12000, recoverLimitMs: 60000 };
    for (const fault of Object.keys(FAULT_TIMES)) {
      try {
        const result = await runFault(env, fault, 1);
        console.log(`FAULT ${fault}: ${result.outcome} via ${result.via} in ${result.secondsToDetect} s, recovered in ${result.recoveredMs} ms${result.note ? " (" + result.note + ")" : ""}`);
      } catch (error) {
        console.log(`FAULT ${fault}: could not run: ${error.message}`);
      }
    }
  } catch (error) {
    console.log(`FAULT rehearsal: could not start: ${error.message}`);
  } finally {
    helper?.close();
    await proxy.close();
    helperProcess.kill();
  }
}
