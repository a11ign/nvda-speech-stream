import { execFileSync } from "node:child_process";

/**
 * Kills the smoke test's Edge and what it started. `taskkill` exits 255 where part of that tree has already gone, and a test
 * that had passed then failed on its way out (A11-964), so the failure is said and not thrown.
 */
export function closeEdge(edge, run = execFileSync) {
  if (!edge?.pid) return;
  try {
    run("taskkill", ["/pid", String(edge.pid), "/t", "/f"], { stdio: "ignore" });
  } catch (error) {
    console.log(`Edge ${edge.pid} was not closed cleanly: ${error.message}`);
  }
}
