import assert from "node:assert/strict";
import { describe, test } from "node:test";

import { chooseParts, generatedParts, parsePlan, SWEEP_LETTERS, toParts } from "./plan.ts";

describe("plans", () => {
  test("a plan names its page and its parts, and a bad one says what is wrong", () => {
    assert.deepEqual(parsePlan('{"page":"18117","parts":[{"name":"tab-walk","keys":["tab","NVDA+tab"]}]}').page, "18117");
    assert.throws(() => parsePlan('{"page":1,"parts":[]}'), /page and parts/);
    assert.throws(() => parsePlan('{"page":"p","parts":[{"name":"x","keys":["tab",3]}]}'), /list of key names/);
    assert.throws(() => parsePlan('{"page":"p","parts":[{"name":"x","keys":[""]}]}'), /list of key names/);
  });

  test("only the Tab walk starts with the focus reset", () => {
    const parts = toParts({ page: "p", parts: [{ name: "read-through", keys: ["downArrow"] }, { name: "tab-walk", keys: ["tab"] }] });
    assert.deepEqual(parts.map((p) => p.resetFocusFirst), [false, true]);
  });

  test("a generated page gets its whole Tab walk with NVDA+tab after each Tab, then 100 down arrows and 60 letters", () => {
    const [walk, down, letters] = generatedParts(3);
    assert.deepEqual(walk?.keys, ["tab", "NVDA+tab", "tab", "NVDA+tab", "tab", "NVDA+tab"]);
    assert.equal(down?.keys.length, 100);
    assert.equal(letters?.keys.length, 60);
    assert.ok(letters?.keys.every((k) => SWEEP_LETTERS.includes(k)));
    assert.equal(walk?.resetFocusFirst, true);
  });
});

describe("--parts", () => {
  const parts = [{ name: "read-through" }, { name: "letters-h" }, { name: "tab-walk" }];
  test("no option keeps every part; names keep the plan's order, whatever order they are given in", () => {
    assert.deepEqual(chooseParts(parts, undefined), parts);
    assert.deepEqual(chooseParts(parts, "tab-walk,read-through").map((p) => p.name), ["read-through", "tab-walk"]);
  });
  test("a name no part has, a misspelling or an empty option is an error that lists what the run has", () => {
    assert.throws(() => chooseParts(parts, "tab_walk"), /names no part: tab_walk .*read-through, letters-h, tab-walk/);
    assert.throws(() => chooseParts(parts, ""), /names no part: /);
    assert.throws(() => chooseParts(parts, "read-through,nope"), /names no part: nope/);
  });
  test("the generated parts for pause mode can be chosen by name", () => {
    assert.deepEqual(chooseParts(generatedParts(3), "tab-walk").map((p) => p.name), ["tab-walk"]);
  });
});
