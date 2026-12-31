import assert from "node:assert/strict";
import { describe, test } from "node:test";

import { fixtureLines, line } from "./fake-addon.ts";
import { EVENT_FIELDS, type EventType, LineSplitter, parseEvent } from "./protocol.ts";
import type { EventOf } from "./protocol.types.ts";

describe("the protocol", () => {
  test("scriptDone, pong and buffer carry the mode NVDA is in, and one without it is refused", () => {
    for (const type of ["scriptDone", "pong", "buffer"]) assertRefusedWithoutMode(type);
  });

  test("every line of the shared fixture parses, and every event type appears in it", () => {
    const events = fixtureLines.map(parseEvent);
    assert.deepEqual(new Set(events.map((event) => event.type)), new Set(Object.keys(EVENT_FIELDS)));
  });

  test("the fixture shows a build that sends every change, and a change with nothing read", () => {
    const events = fixtureLines.map(parseEvent);
    const hello = events.find((event) => event.type === "hello");
    const change = events.find((event) => event.type === "bufferChange");
    assert.equal(hello?.bufferChanges, true);
    assert.equal(change?.ms, null);
  });

  test("an older build's hello, which says nothing of changes, is still a hello", () => {
    const old = parseEvent(line("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150 }).trim());
    assert.equal(old.type === "hello" && old.bufferChanges, undefined);
  });

  test("a line that is not an event is refused, naming what is wrong", () => {
    assert.throws(() => parseEvent("nope"), /not JSON/);
    assert.throws(() => parseEvent('{"v":2,"seq":1,"t":0}'), /missing type/);
    assert.throws(() => parseEvent('{"v":2,"seq":1,"t":0,"type":"idle"}'), /idle lacks after/);
    assert.throws(() => parseEvent('{"v":1,"seq":1,"t":0,"type":"cancel"}'), /protocol version 1/);
  });

  test("lines are read whole whether they arrive in pieces or together", () => {
    const splitter = new LineSplitter();
    assert.deepEqual(splitter.push('{"a":1}\n{"b"'), ['{"a":1}']);
    assert.deepEqual(splitter.push(':2}\n{"c":3}\n'), ['{"b":2}', '{"c":3}']);
  });

  test("a blank line is kept, and parseEvent refuses it", () => {
    assert.deepEqual(new LineSplitter().push('{"a":1}\n\n'), ['{"a":1}', ""]);
    assert.throws(() => parseEvent(""), /not JSON/);
  });
});

test("the types say the document's API and the hello that announces it", () => {
  const hello = readAs("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150, documentApi: true });
  const pong = readAs("pong", { id: 1, mode: null, api: "uia" });
  assert.deepEqual([hello.documentApi, pong.api], [true, "uia"]);
});

test("the types say which speech a key's script made, and the hello that announces it (A11-1046)", () => {
  const hello = readAs("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150, scriptSpeech: true });
  const said = readAs("speech", { raw: "", strings: [], text: "", commands: [], priority: "NORMAL", trigger: { kind: "unknown" }, source: {}, inScript: false });
  assert.deepEqual([hello.scriptSpeech, said.inScript], [true, false]);
});

/** The fixture's first event of `type` carries the mode, and is refused without it. */
function assertRefusedWithoutMode(type: string): void {
  const event = fixtureLines.map(parseEvent).find((each) => each.type === type) as unknown as Record<string, unknown>;
  assert.ok("mode" in event, type);
  const without = Object.fromEntries(Object.entries(event).filter(([field]) => field !== "mode"));
  assert.throws(() => parseEvent(JSON.stringify(without)), new RegExp(`${type} lacks mode`));
}

/** An event of `type` with `fields`, parsed. Read through the event's type, so typecheck fails if a field the add-on sends is not declared (A11-1046). */
function readAs<T extends EventType>(type: T, fields: Record<string, unknown>): EventOf<T> {
  return parseEvent(line(type, fields)) as EventOf<T>;
}
