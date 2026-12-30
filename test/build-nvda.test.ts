// Which pushes start our NVDA's build, when its job runs, and with which rights, as `build-nvda.yml` writes it (A11-1152).
// Read as text: the repository has no YAML parser.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "@rstest/core";

const workflow = readFileSync(join(import.meta.dirname, "../.github/workflows/build-nvda.yml"), "utf8");

/** The lines nested under the key `path`, one indent level per name, without comments and blank lines. */
function under(...path: string[]): string[] {
  let lines = workflow.split("\n").filter((line) => line.trim() && !line.trim().startsWith("#"));
  path.forEach((key, depth) => {
    const indent = "  ".repeat(depth);
    const start = lines.indexOf(`${indent}${key}:`);
    if (start < 0) throw new Error(`no ${path.slice(0, depth + 1).join(".")} in the workflow`);
    const rest = lines.slice(start + 1);
    const end = rest.findIndex((line) => !line.startsWith(`${indent}  `));
    lines = end < 0 ? rest : rest.slice(0, end);
  });
  return lines.map((line) => line.slice(path.length * 2));
}

/** The build job's own `if:`, for an event of this name; `draft` is absent where the event holds no pull request. */
function builds(event_name: string, draft?: boolean): boolean {
  const condition = under("jobs", "build").find((line) => line.startsWith("if: "))?.slice("if: ".length) ?? "true";
  const github = { event_name, event: { pull_request: { draft } } };
  return Boolean(new Function("github", `return (${condition});`)(github));
}

describe("our NVDA's build", () => {
  it("starts on a push to a trial branch, and by no other push", () => {
    expect(under("on", "push")).toEqual(['branches: ["trial/**"]']);
  });

  it("runs its job for a trial push, a dispatch and a ready pull request, not for a draft", () => {
    expect(builds("push")).toBe(true);
    expect(builds("workflow_dispatch")).toBe(true);
    expect(builds("pull_request", false)).toBe(true);
    expect(builds("pull_request", true)).toBe(false);
  });

  it("can only read the repository", () => {
    expect(under("permissions")).toEqual(["contents: read"]);
    expect(workflow.match(/^\s*permissions:/gm)).toHaveLength(1);
  });
});
