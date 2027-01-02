// A11-1297, a trial branch that is never merged: NVDA's side of Foresay's made-up page, kept as events in record/.
import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { once } from "node:events";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { closeEdge } from "./close-edge.mjs";
import { pageLoaded } from "./edge-page.mjs";

const PORT = 8297;
// Each walk: its key, and how often it is pressed (one more than the page holds, so that NVDA says there is no next one).
const WALKS = [["g", 2], ["k", 4], ["f", 2], ["tab", 4]];

export async function recordMadePage(client, seen, path) {
  const server = createServer((request, response) => {
    writeFileSync(join(path, "a11-1297-browser.txt"), request.headers["user-agent"] ?? "");
    response.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    response.end(request.url === "/" ? readFileSync("test/a11-1297-page.html") : "");
  }).listen(PORT, "127.0.0.1");
  await once(server, "listening");
  const before = seen.at(-1)?.seq ?? 0;
  const edge = openAt(`http://127.0.0.1:${PORT}/`);
  try {
    await pageLoaded(client, seen, { afterSeq: before, title: "Made page" });
    for (const [key, presses] of WALKS) await walk(client, key, presses);
  } finally {
    const events = seen.filter((event) => event.seq > before);
    writeFileSync(join(path, "a11-1297.jsonl"), events.map((event) => `${JSON.stringify(event)}\n`).join(""));
    closeEdge(edge);
    server.close();
  }
}

function openAt(address) {
  const folder = mkdtempSync(join(tmpdir(), "a11-1297-edge-"));
  const installed = [process.env["ProgramFiles(x86)"], process.env.ProgramFiles]
    .map((root) => join(root ?? "", "Microsoft", "Edge", "Application", "msedge.exe"))
    .find((path) => existsSync(path));
  execFileSync("powershell", ["-Command", `(Get-Item '${installed}').VersionInfo.ProductVersion`], { stdio: "inherit" });
  return spawn(installed, [`--user-data-dir=${join(folder, "profile")}`, "--no-first-run", "--no-default-browser-check", "--new-window", address], { stdio: "ignore" });
}

async function walk(client, key, presses) {
  await client.pressScript("control+home");
  for (let press = 0; press < presses; press++) {
    const step = await client.pressScript(key);
    await new Promise((resolve) => setTimeout(resolve, 700));
    console.log(key, JSON.stringify(step.utterances.map((utterance) => utterance.text)));
  }
}
