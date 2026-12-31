/**
 * The three workflows that need Windows start only when a file they run changes, by the list under `paths`. A module that is split
 * off, moved or renamed and not put on that list is no longer tried on Windows, and nothing says so. These tests follow the
 * imports of each workflow's program and hold the list to them, both ways.
 */
import { globSync, readFileSync } from "node:fs";
import { dirname, join, matchesGlob, normalize } from "node:path";

import { describe, expect, it } from "@rstest/core";

const ROOT = join(import.meta.dirname, "..");
const RELATIVE_IMPORT = /(?:\bfrom|\bimport)\s*\(?\s*"(\.{1,2}\/[^"]+)"/g;

/** What each workflow reads besides its program: the add-on it installs, and its own file unless `ci.yml` starts it for that. */
const ALSO_READS = {
  "architecture-prototype": ["measure/architecture/buffer-probe/addon/manifest.ini", ".github/workflows/architecture-prototype.yml"],
  "build-nvda": ["addon/manifest.ini"],
  "windows-smoke": ["addon/manifest.ini", ".github/workflows/windows-smoke.yml"],
};

const read = (path: string): string => readFileSync(join(ROOT, path), "utf8");

/**
 * The entries of the workflow's `paths` list.
 * @param workflow the text of the workflow
 */
function startingPaths(workflow: string): string[] {
  const list = /^ {4}paths: (\[.*\])$/m.exec(workflow)?.[1];
  if (list === undefined) throw new Error("the workflow has no paths list on one line");
  return JSON.parse(list) as string[];
}

/**
 * The program the workflow runs with node.
 * @param workflow the text of the workflow
 */
function programOf(workflow: string): string {
  const program = /^[^#\n]*\bnode (\S+\.mjs)\b/m.exec(workflow)?.[1];
  if (program === undefined) throw new Error("the workflow runs no .mjs program");
  return program;
}

/**
 * The files `path` loads from this repository, itself included, however far away.
 * @param path a file, from the root of the repository
 * @param seen the files found so far
 */
function loadedBy(path: string, seen = new Set<string>()): Set<string> {
  if (seen.has(path)) return seen;
  seen.add(path);
  for (const [, specifier] of read(path).matchAll(RELATIVE_IMPORT)) {
    const imported = join(dirname(path), specifier);
    loadedBy(normalize(imported), seen);
  }
  return seen;
}

describe.each(Object.entries(ALSO_READS))("%s", (name, alsoReads) => {
  const workflow = read(`.github/workflows/${name}.yml`);
  const paths = startingPaths(workflow);

  it("starts when any file it runs or installs changes", () => {
    const needed = [...loadedBy(programOf(workflow)), ...alsoReads];
    expect(needed.filter((file) => paths.every((path) => !matchesGlob(file, path)))).toEqual([]);
  });

  it("lists no path that is gone", () => {
    expect(paths.filter((path) => globSync(path, { cwd: ROOT }).length === 0)).toEqual([]);
  });
});
