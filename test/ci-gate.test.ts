// The merge gate's two scripts, run as they are written in `ci.yml`, with the workflow's expressions filled in (A11-814).
import { execFileSync, spawnSync } from "node:child_process";
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { describe, expect, it } from "@rstest/core";

const workflow = readFileSync(join(import.meta.dirname, "../.github/workflows/ci.yml"), "utf8");

/** The `run: |` block of the only step in a job, with each `${{ expression }}` replaced by its value. */
function script(job: string, values: Record<string, string>): string {
  const body = workflow.split(`\n  ${job}:\n`)[1].split(/\n {2}\S/)[0];
  const block = body.split("run: |\n")[1];
  return block.replace(/\$\{\{ (.*?) \}\}/g, (_, expression: string) => {
    if (!(expression in values)) throw new Error(`no value for ${expression}`);
    return values[expression];
  });
}

/** `gate`'s own `if:`, evaluated with GitHub's status functions as they answer in such a run. */
function gateRuns({ cancelled }: { cancelled: boolean }): boolean {
  const condition = /\n {4}if: (.*)\n/.exec(workflow.split("\n  gate:\n")[1])?.[1] ?? "success()";
  const status = { always: () => true, cancelled: () => cancelled, success: () => !cancelled, failure: () => false };
  return Boolean(new Function(...Object.keys(status), `return (${condition});`)(...Object.values(status)));
}

const DRAFT = "github.event_name == 'pull_request' && github.event.pull_request.draft";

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

/** What the `changes` job answers for a pull request whose merge commit changes these files. */
function changes(files: string[], event = "pull_request", movedFrom?: string): string {
  const repository = mkdtempSync(join(tmpdir(), "ci-gate-"));
  try {
    const git = (...args: string[]) => execFileSync("git", ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", ...args], { cwd: repository });
    git("init", "-q");
    if (movedFrom) {
      mkdirSync(join(repository, dirname(movedFrom)), { recursive: true });
      writeFileSync(join(repository, movedFrom), "x");
      git("add", "-A");
    }
    git("commit", "-q", "--allow-empty", "-m", "base");
    if (movedFrom) rmSync(join(repository, movedFrom));
    for (const file of files) {
      mkdirSync(join(repository, dirname(file)), { recursive: true });
      writeFileSync(join(repository, file), "x");
    }
    git("add", "-A");
    git("commit", "-q", "-m", "change");
    const output = join(repository, "output");
    execFileSync("bash", ["-c", script("changes", { "github.event_name": event })], { cwd: repository, env: { ...process.env, GITHUB_OUTPUT: output } });
    return readFileSync(output, "utf8").trim();
  } finally {
    rmSync(repository, { recursive: true, force: true });
  }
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
