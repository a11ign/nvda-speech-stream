import { spawn } from "node:child_process";

import { SpeechStreamClient } from "../client/client.ts";
import { FAULT_TIMES, runFault } from "../measure/drive/faults.ts";
import { JsonlLog } from "../measure/drive/log.ts";
import { FaultProxy } from "../measure/drive/proxy.ts";
import { TcpHelper } from "../measure/drive/tcp-helper.ts";
import { SMOKE_TOKEN } from "./connect-with-retries.mjs";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * The rehearsal of the drive's helper and faults against a real NVDA (A11-799). A fault that cannot run is reported and the job
 * goes on: this job is not part of the merge gate, and what the hold needs to know is which of them work here before it takes
 * two boxes.
 */
export async function rehearseFaults() {
  const helperProcess = spawn("pwsh", ["-NoProfile", "-File", "measure/drive/helper.ps1", "-Port", "6860"], { stdio: ["ignore", "pipe", "inherit"] });
  const proxy = await FaultProxy.start({ port: 6850 });
  await rehearseAndStop(helperProcess, proxy);
}

async function rehearseAndStop(helperProcess, proxy) {
  let helper;
  try {
    await sayWhatStopped(async () => {
      helper = await listeningHelper(helperProcess);
      await rehearseWith(helper, proxy);
    });
  } finally {
    await stopRehearsal({ helper, proxy, helperProcess });
  }
}

async function sayWhatStopped(rehearse) {
  const failure = await whatStopped(rehearse);
  if (failure) console.log(`FAULT rehearsal: could not start: ${failure.message}`);
}

async function whatStopped(rehearse) {
  try {
    await rehearse();
    return null;
  } catch (error) {
    return error;
  }
}

async function listeningHelper(helperProcess) {
  await new Promise((resolve, reject) => {
    helperProcess.stdout.on("data", (chunk) => String(chunk).includes("listening") && resolve());
    helperProcess.on("exit", () => reject(new Error("the helper ended before it listened")));
    setTimeout(() => reject(new Error("the helper never listened")), 30_000);
  });
  return TcpHelper.connect(6860);
}

/**
 * The first key is a rescue key: it shows that SendInput reaches NVDA's keyboard hook.
 * @param helper the connected helper on the Windows side
 * @param proxy the proxy the faults go through
 */
async function rehearseWith(helper, proxy) {
  const key = "NVDA+f12";
  await helper.sendKey("control");
  console.log("RESCUE sendKey control: ok, nvda pid", await helper.nvdaPid());
  const environment = faultEnvironment(helper, proxy, key);
  for (const fault of Object.keys(FAULT_TIMES)) console.log(await faultLine(environment, fault));
}

function faultEnvironment(helper, proxy, key) {
  const lines = [];
  const log = new JsonlLog((line) => {
    lines.push(line);
  });
  const connect = () => SpeechStreamClient.connect({ port: proxy.port, token: SMOKE_TOKEN, connectTimeoutMs: 5000, heartbeatTimeoutMs: 3000, stepTimeoutMs: 10_000 });
  return { connect, proxy, helper, log, sleep, now: () => performance.now(), key, settleMs: 250, clean: [], suspendWatchMs: 12_000, recoverLimitMs: 60_000 };
}

async function faultLine(environment, fault) {
  try {
    const result = await runFault(environment, fault, 1);
    return `FAULT ${fault}: ${result.outcome} via ${result.via} in ${result.secondsToDetect} s, recovered in ${result.recoveredMs} ms${result.note ? " (" + result.note + ")" : ""}`;
  } catch (error) {
    return `FAULT ${fault}: could not run: ${error.message}`;
  }
}

async function stopRehearsal({ helper, proxy, helperProcess }) {
  helper?.close();
  await proxy.close();
  helperProcess.kill();
}
