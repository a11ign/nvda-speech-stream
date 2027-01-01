// SCRATCH (A11-1257, from A11-1215), never merged: suspends the browser process of an Edge this script started while NVDA takes the focus of
// the editor page, and counts the tries where NVDA's watchdog recovered and was then left without a document.
//   node test/forced-freeze.mjs <nvda.exe> <config folder> <tries>
import { spawn, execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { closeEdge } from "./close-edge.mjs";
import { connectWithRetries } from "./connect-with-retries.mjs";
import { openEdge } from "./edge-page.mjs";

const [exe, config, tries] = process.argv.slice(2);
const PAGE = `<!doctype html><html lang="en"><title>Editor page</title>
<h1>Editor heading</h1><p>A line above the editor.</p><div contenteditable="true" role="textbox" aria-label="Editor"></div>
<p>A line below the editor.</p><script>document.querySelector("[role=textbox]").focus();</script></html>`;
const SUSPEND_MS = 8000;
const SETTLE_MS = 6000;
const LOG = join(mkdtempSync(join(tmpdir(), "freeze-nvda-log-")), "nvda.log");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// One PowerShell kept running, so that a suspension starts when asked and not after a compile.
const SUSPENDER = `
Add-Type -Namespace Scratch -Name Nt -MemberDefinition '
[DllImport("ntdll.dll")] public static extern int NtSuspendProcess(System.IntPtr h);
[DllImport("ntdll.dll")] public static extern int NtResumeProcess(System.IntPtr h);'
[Console]::Out.WriteLine('ready')
Add-Type -Namespace Scratch -Name Win -MemberDefinition '
[DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow();
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(System.IntPtr h, System.Text.StringBuilder s, int max);'
while (($line = [Console]::In.ReadLine()) -ne $null) {
  if ($line -eq 'title') {
    $s = New-Object System.Text.StringBuilder 512
    [void][Scratch.Win]::GetWindowText([Scratch.Win]::GetForegroundWindow(), $s, 512)
    [Console]::Out.WriteLine($s.ToString()); continue
  }
  $id, $ms = $line -split ' '
  $p = Get-Process -Id $id -ErrorAction SilentlyContinue
  if (-not $p) { [Console]::Out.WriteLine('gone'); continue }
  try { $s = [Scratch.Nt]::NtSuspendProcess($p.Handle); Start-Sleep -Milliseconds $ms }
  finally { [void][Scratch.Nt]::NtResumeProcess($p.Handle) }
  [Console]::Out.WriteLine("suspended $s")
}`;

function startSuspender() {
  const script = join(mkdtempSync(join(tmpdir(), "freeze-ps-")), "suspend.ps1");
  writeFileSync(script, SUSPENDER);
  const child = spawn("powershell", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script], { stdio: ["pipe", "pipe", "inherit"] });
  const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
  const said = async () => (await lines.next()).value;
  return { ready: said, suspend: async (pid) => (child.stdin.write(`${pid} ${SUSPEND_MS}\n`), said()), title: async () => (child.stdin.write("title\n"), said()), stop: () => child.stdin.end() };
}

const logged = (pattern) => (existsSync(LOG) ? readFileSync(LOG, "utf8").split("\n").filter((line) => pattern.test(line)).length : 0);
const LINES = /Recovered from freeze|CallCancelled|Error updating tree interceptor|nvdaSpeechStream:/;
const logLines = () => (existsSync(LOG) ? readFileSync(LOG, "utf8").split("\n").filter((line) => LINES.test(line)) : []);
const counts = { tries: 0, recovered: 0, recoveredInFront: 0, lost: 0, notInFront: 0, repairedWhileHung: 0, lostAfterRepairWhileHung: 0, mendedByAsking: 0, repaired: {}, errors: 0 };

/** The mode once a client has asked for the focus and NVDA has settled. */
async function modeAfterAsking(client, seen) {
  const answer = await client.askForFocus();
  await client.waitForSettled({ afterSeq: answer.seq }).catch((error) => console.log(error.message));
  await client.ping();
  return seen.findLast((event) => event.type === "pong").mode;
}

async function oneTry(client, seen, suspender, delay) {
  const before = { seq: seen.at(-1)?.seq ?? 0, froze: logged(/Recovered from freeze/) };
  const linesBefore = logLines().length;
  const edge = openEdge(PAGE);
  try {
    await sleep(delay);
    const said = await suspender.suspend(edge.pid);
    await sleep(SETTLE_MS);
    await client.ping();
    const since = seen.filter((event) => event.seq > before.seq);
    const mode = since.findLast((event) => event.type === "pong").mode;
    const froze = logged(/Recovered from freeze/) - before.froze;
    const retaken = since.filter((event) => event.type === "focusRetaken");
    const heard = since.some((event) => event.source?.name?.startsWith("Editor"));
    counts.tries++;
    for (const event of retaken) counts.repaired[event.reason] = (counts.repaired[event.reason] ?? 0) + 1;
    if (froze) counts.recovered++;
    const noMode = froze > 0 && heard && mode === null;
    const title = noMode ? await suspender.title() : null;
    const inFront = !noMode || title.startsWith("Editor page");
    const lost = noMode && inFront;
    if (froze && inFront) counts.recoveredInFront++;
    if (lost) counts.lost++;
    if (!inFront) counts.notInFront++;
    // The add-on's scratch line, written as it takes the focus: a repair during the hang is one that saw a hung or stand-in window.
    const hungRepairs = logLines().slice(linesBefore).filter((line) => /scratch: taking .*(hung True|class 'Ghost')/.test(line)).length;
    if (hungRepairs) counts.repairedWhileHung++;
    if (hungRepairs && lost) counts.lostAfterRepairWhileHung++;
    console.log(JSON.stringify({ delay, said, froze, mode, heard, lost, hungRepairs, title, retaken: retaken.map((event) => event.reason) }));
    for (const line of logLines().slice(linesBefore)) console.log(`  ${line}`);
    if (noMode) {
      for (const event of since) console.log(JSON.stringify(event));
      const asked = await modeAfterAsking(client, seen);
      if (asked !== null) counts.mendedByAsking++;
      console.log(JSON.stringify({ delay, modeAfterAsking: asked }));
      for (const line of logLines().slice(linesBefore)) console.log(`  after asking: ${line}`);
    }
  } finally {
    const afterSeq = seen.at(-1)?.seq ?? 0;
    closeEdge(edge);
    await client.waitForNvdaEvent(["gainFocus"], { afterSeq, timeoutMs: 30_000 }).catch((error) => console.log(error.message));
  }
}

const nvda = spawn(exe, ["--config-path", config, `--log-file=${LOG}`, "--log-level=15"], { stdio: "ignore" });
const suspender = startSuspender();
const seen = [];
let client;
try {
  await suspender.ready();
  client = await connectWithRetries();
  client.onEvent((event) => event.type !== "heartbeat" && seen.push(event));
  await client.ping();
  for (let n = 0; n < Number(tries); n++) {
    const delay = 200 + ((n * 137 + Number(process.env.OFFSET ?? 0) * 41) % 2400);
    try {
      await oneTry(client, seen, suspender, delay);
    } catch (error) {
      counts.errors++;
      console.log(`try ${n}: ${error.message}`);
    }
  }
} finally {
  console.log(`TOTAL ${JSON.stringify(counts)}`);
  client?.close();
  suspender.stop();
  try {
    execFileSync(exe, ["--quit"], { timeout: 30_000 });
  } catch {
    nvda.kill();
  }
}
process.exit(0);
