/** Opening and closing Edge on one of the hand-written pages. */
import { execFileSync, spawn } from "node:child_process";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const EDGE = process.env.EDGE_PATH ?? String.raw`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`;

/** Ends every Edge process. */
export function closeEdge() {
  try { execFileSync("taskkill", ["/IM", "msedge.exe", "/F"], { stdio: "ignore" }); } catch { /* none running */ }
}

/** Starts Edge on the hand-written page `page`, detached; a failure to start is only printed. */
export function openEdge(page) {
  const url = pathToFileURL(resolve("measure/architecture/buffer-probe/pages", `${page}.html`)).href;
  const edge = spawn(EDGE, ["--new-window", "--force-renderer-accessibility", "--no-first-run", url], { stdio: "ignore", detached: true });
  edge.on("error", (error) => console.log(`could not start Edge at ${EDGE}: ${error.message}`));
  edge.unref();
}
