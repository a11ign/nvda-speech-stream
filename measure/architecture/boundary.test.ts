import assert from "node:assert/strict";
import { describe, test } from "node:test";

import type { GuidepupNvda, ScreenReaderEvent, ScreenReaderSession } from "./boundary.types.ts";
import { guidepupSession } from "./guidepup-session.ts";
import { firstDifference, runDirect, runThroughInterface, SCENARIOS } from "./scenarios.ts";

/** A faulty adapter over `nvda`: the guidepup one, with the phrase log filtered the way an interface that "tidies" it would. */
const droppingEmptyPhrases = (nvda: GuidepupNvda): ScreenReaderSession => ({
  ...guidepupSession(nvda),
  phraseLog: async () => {
    const log = await nvda.spokenPhraseLog();
    return log.filter(Boolean);
  },
});

/** A faulty adapter that reads the log of `nvda` after every step, to hand the caller what was said: one call too many. */
const readingAfterEveryStep = (nvda: GuidepupNvda): ScreenReaderSession => {
  const inner = guidepupSession(nvda);
  return {
    ...inner,
    async step(action) {
      await inner.step(action);
      await nvda.spokenPhraseLog();
    },
  };
};

/** A faulty adapter that resets `nvda` in the other order. */
const resettingBackwards = (nvda: GuidepupNvda): ScreenReaderSession => ({
  ...guidepupSession(nvda),
  async reset() {
    await nvda.clearItemTextLog();
    await nvda.clearSpokenPhraseLog();
  },
});

describe("the guidepup adapter makes the worker's calls", () => {
  for (const scenario of SCENARIOS) {
    test(scenario.name, async () => {
      const direct = await runDirect(scenario);
      const through = await runThroughInterface(scenario, guidepupSession);
      assert.equal(firstDifference(direct, through), null);
      assert.ok(direct.calls.length > 0);
    });
  }

  test("the silent step's empty phrase is in the log it returns", async () => {
    const silent = SCENARIOS.find((s) => s.name.startsWith("silent step"));
    assert.ok(silent);
    const through = await runThroughInterface(silent, guidepupSession);
    assert.deepEqual(through.reads, [["Some text"], ["Some text", ""], ["Some text", "", "More text"]]);
  });
});

describe("a faulty adapter fails the comparison", () => {
  const silent = SCENARIOS.find((s) => s.name.startsWith("silent step"));
  assert.ok(silent);

  test("dropping an empty phrase changes the phrase log", async () => {
    const difference = firstDifference(await runDirect(silent), await runThroughInterface(silent, droppingEmptyPhrases));
    assert.match(difference ?? "", /phrase reads/);
  });

  test("a read the worker does not make is a different call sequence", async () => {
    const readThrough = SCENARIOS[0];
    assert.ok(readThrough);
    const difference = firstDifference(await runDirect(readThrough), await runThroughInterface(readThrough, readingAfterEveryStep));
    assert.match(difference ?? "", /^call \d+/);
  });

  test("the order of the two clears is part of the comparison", async () => {
    const restart = SCENARIOS.find((s) => s.name.startsWith("restart"));
    assert.ok(restart);
    const difference = firstDifference(await runDirect(restart), await runThroughInterface(restart, resettingBackwards));
    assert.match(difference ?? "", /^call \d+/);
  });
});

describe("events", () => {
  test("a guidepup backend reports actions, resets, starts and stops, and no speech", async () => {
    const seen: ScreenReaderEvent[] = [];
    const calls: string[] = [];
    const nvda = new Proxy({}, { get: (_, method) => async () => { calls.push(String(method)); return method === "spokenPhraseLog" ? [] : undefined; } }) as GuidepupNvda;
    const session = guidepupSession(nvda);
    const off = session.on((event) => {
      seen.push(event);
    });
    await session.start();
    await session.step({ kind: "key", key: "Tab" });
    await session.reset();
    off();
    await session.stop();
    assert.deepEqual(seen.map((event) => (event.kind === "action" ? `action:${event.phase}` : event.kind)), ["start", "action:begin", "action:end", "reset"]);
    assert.deepEqual(calls, ["start", "press", "clearSpokenPhraseLog", "clearItemTextLog", "stop"]);
  });
});
