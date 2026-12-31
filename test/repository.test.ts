import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, test } from "node:test";

import type { Check,Rule } from "./repository.types.ts";

const read = (path: string): string => readFileSync(new URL(`../${path}`, import.meta.url), "utf8");

describe("what this repository must always hold", () => {
  test("the licence is GPL-3.0 and the manifest says the same", () => {
    assert.match(read("LICENSE"), /GNU GENERAL PUBLIC LICENSE\s+Version 3, 29 June 2007/);
    assert.equal(JSON.parse(read("package.json")).license, "GPL-3.0-or-later");
  });

  test("the package cannot be published to npm", () => {
    assert.equal(JSON.parse(read("package.json")).private, true);
  });

  test("the merge-queue ruleset requires the gate check", () => {
    const ruleset = JSON.parse(read(".github/rulesets/merge-queue-main.json"));
    const checks = ruleset.rules.find((rule: Rule) => rule.type === "required_status_checks");
    assert.deepEqual(
      checks.parameters.required_status_checks.map((check: Check) => check.context),
      ["gate"],
    );
  });

  test("the arming policy is bound to this repository and no other", () => {
    const policy = read(".github/chainguard/auto-arm.sts.yaml");
    assert.match(policy, /^subject_pattern: repo:a11ign@320310787\/nvda-speech-stream@1505489741:/m);
    assert.doesNotMatch(policy, /^[^#\n]*announcement-emulator/m);
  });
});
