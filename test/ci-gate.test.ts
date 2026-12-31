import { execFileSync, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";

import { describe, expect, it } from "@rstest/core";

import type { GateRunsOptions } from "./ci-gate.types.ts";

/** The merge gate's two scripts, run as they are written in `ci.yml`, with the workflow's expressions filled in (A11-814). */
const workflow = readFileSync(join(import.meta.dirname, "../.github/workflows/ci.yml"), "utf8");

/** `gate`'s own `if:`, evaluated with GitHub's status functions as they answer in a run that was `cancelled` or not. */
function gateRuns({ cancelled }: GateRunsOptions): boolean {
  const condition = /\n {4}if: (.*)\n/.exec(workflow.split("\n  gate:\n", 2)[1])?.[1] ?? "success()";
  const status = { always: () => true, cancelled: () => cancelled, success: () => !cancelled, failure: () => false };
  return Boolean(new Function(...Object.keys(status), `return (${condition});`)(...Object.values(status)));
}

const DRAFT = "github.event_name == 'pull_request' && github.event.pull_request.draft";

/**
 * The exit status of `gate`'s script.
 * @param results how the jobs ended
 * @param results.build what `build` ended as
 * @param results.required whether the build was asked for
 * @param results.draft whether the pull request is a draft
 * @param results.changes how `changes` ended
 */
function gate({ build = "success", required = "true", draft = "false", changes = "success" }): number | null {
  const values = {
    "needs.repository.result": "success",
    "needs.python.result": "success",
    "needs.node.result": "success",
    "needs.changes.result": changes,
    "needs.build-nvda.result": build,
    "needs.changes.outputs.nvda": required,
    [DRAFT]: draft,
  };
  return spawnSync("bash", ["-c", script("gate", values)]).status;
}

/** The `run: |` block of the only step in `job`, with each `${{ expression }}` replaced by its value in `values`. */
function script(job: string, values: Record<string, string>): string {
  const body = workflow.split(`\n  ${job}:\n`)[1].split(/\n {2}\S/, 1)[0];
  const block = body.split("run: |\n", 2)[1];
  return block.replaceAll(/\$\{\{ (.*?) \}\}/g, (_, expression: string) => {
    if (!Object.hasOwn(values, expression)) throw new Error(`no value for ${expression}`);
    return values[expression];
  });
}

/**
 * What the `changes` job answers for a pull request whose merge commit changes these files.
 * @param files the files the change writes
 * @param event the name of the event the job sees
 * @param movedFrom a file there before the change and gone after it
 */
function changes(files: string[], event = "pull_request", movedFrom?: string): string {
  const repository = mkdtempSync(join(tmpdir(), "ci-gate-"));
  try {
    commitBeforeAndAfter(repository, files, movedFrom);
    return answerOfChanges(repository, event);
  } finally {
    rmSync(repository, { recursive: true, force: true });
  }
}

function commitBeforeAndAfter(repository: string, files: string[], movedFrom?: string): void {
  commitBase(repository, movedFrom);
  commitChange(repository, files, movedFrom);
}

function commitBase(repository: string, movedFrom?: string): void {
  git(repository, "init", "-q");
  if (movedFrom) addFile(repository, movedFrom);
  git(repository, "commit", "-q", "--allow-empty", "-m", "base");
}

function git(repository: string, ...arguments_: string[]): void {
  execFileSync("git", ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", ...arguments_], { cwd: repository });
}

function addFile(repository: string, file: string): void {
  write(repository, file);
  git(repository, "add", "-A");
}

function write(repository: string, file: string): void {
  mkdirSync(join(repository, dirname(file)), { recursive: true });
  writeFileSync(join(repository, file), "x");
}

function commitChange(repository: string, files: string[], movedFrom?: string): void {
  if (movedFrom) rmSync(join(repository, movedFrom));
  for (const file of files) write(repository, file);
  git(repository, "add", "-A");
  git(repository, "commit", "-q", "-m", "change");
}

function answerOfChanges(repository: string, event: string): string {
  const output = join(repository, "output");
  execFileSync("bash", ["-c", script("changes", { "github.event_name": event })], { cwd: repository, env: { ...process.env, GITHUB_OUTPUT: output } });
  return readFileSync(output, "utf8").trim();
}

describe("gate and our NVDA's build", () => {
  it("requires the build where the pull request changes what it is built from", () => {
    for (const build of ["failure", "cancelled", "skipped"]) expect(gate({ build })).toBe(1);
    expect(gate({ build: "success" })).toBe(0);
  });

  it("does not wait for a build nobody asked for", () => {
    expect(gate({ build: "skipped", required: "false" })).toBe(0);
  });

  it("stays red on a draft that needs the build, so that marking it ready cannot merge it unbuilt", () => {
    expect(gate({ build: "skipped", draft: "true" })).toBe(1);
  });

  it("runs even in a cancelled run, and fails there, because a skipped required check counts as passed", () => {
    expect(gateRuns({ cancelled: true })).toBe(true);
    expect(gate({ build: "cancelled" })).toBe(1);
  });

  it("fails when it could not tell what changed", () => {
    expect(gate({ build: "skipped", required: "", changes: "failure" })).toBe(1);
  });

  it("asks for the build on a change to nvda/ or the build's workflow only", () => {
    expect(changes(["nvda/nvda.ini"])).toBe("nvda=true");
    expect(changes([".github/workflows/build-nvda.yml"])).toBe("nvda=true");
    expect(changes(["README.md", "addon/manifest.ini", "docs/nvda/x.md"])).toBe("nvda=false");
    expect(changes(["nvda/nvda.ini"], "merge_group")).toBe("nvda=false");
    expect(changes(["elsewhere/a.py"], "pull_request", "nvda/a.py")).toBe("nvda=true");
  });
});
