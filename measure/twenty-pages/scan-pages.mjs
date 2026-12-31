/**
 * A11-966 step 2's Chromium scan, no NVDA: load each pool page at 1920x1080, wait for `load`, then read the accessibility
 * trees of the page and its frames once a second for 20 seconds. Raw DevTools protocol: no package is needed.
 *
 *   node measure/twenty-pages/scan-pages.mjs <headless shell> <frozen-pages.json> <out.json> <page server's address>
 */
import { readFileSync, writeFileSync } from "node:fs";

import { BrowserConnection, launchBrowser } from "./browser.mjs";
import { scanPage } from "./scan-page.mjs";

const [browser, pool, out, host] = process.argv.slice(2);
const LEFT_OUT = new Set([18_117, 18_135, 18_174, 18_182]);
const AT_ONCE = 4;

const frozen = JSON.parse(readFileSync(pool, "utf8"));
const pages = frozen.sample.map(asPage).filter((page) => !LEFT_OUT.has(page.port));

const { child, endpoint } = await launchBrowser(browser, host);
const connection = await BrowserConnection.open(endpoint);

const queue = [...pages];
const results = [];
await Promise.all(Array.from({ length: AT_ONCE }, () => scanFromQueue()));
const byPort = results.toSorted((a, b) => a.port - b.port);
writeFileSync(out, `${JSON.stringify({ read: new Date().toISOString(), pages: byPort }, null, 1)}\n`);
connection.close();
child.kill();

/** What the scan keeps of a `page` of the pool: the port it is served on and its category. */
function asPage(page) {
  return { port: Number(new URL(page.url).port), category: page.category };
}

/** Scans one page after another until the queue is empty. */
async function scanFromQueue() {
  while (queue.length > 0) await scanNext(queue.shift());
}

/** Scans `page`, keeps the result and prints its line of progress. */
async function scanNext(page) {
  const result = await scanned(page);
  results.push(result);
  console.log(results.length, progressOf(page, result));
}

/** The result for `page`: its scan, or the page with the error that stopped it. */
async function scanned(page) {
  try {
    return await scanPage(connection, page);
  } catch (error) {
    return { ...page, error: error.message };
  }
}

/** The counts of one `result` for `page`, as one line of JSON. */
function progressOf(page, result) {
  return JSON.stringify({ port: page.port, loaded: result.loaded, error: result.error, changed: result.changedAfterTheFirstSecond?.length, failures: result.frameFailures?.length });
}
