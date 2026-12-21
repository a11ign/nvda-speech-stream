import assert from "node:assert/strict";
import { describe, test } from "node:test";
import { generatedParts, parsePlan, SWEEP_LETTERS, toParts } from "./plan.ts";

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
