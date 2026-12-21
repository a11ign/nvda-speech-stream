/**
 * A11-800, angle 1: the scenarios, a fake guidepup that records its calls, and the comparison.
 *
 * A scenario is DATA: a list of operations. It is run twice, once straight against the fake (what the worker does today)
 * and once through the interface's adapter. The two runs must make the same calls, with the same arguments, in the same
 * order, and read back the same phrase log. The operations are the worker's own, taken from `architecture_calls.json`.
 */
import type { Command, GuidepupNvda, ScreenReaderSession, StartOptions } from "./boundary.ts";

export type Op =
  | { op: "start"; options?: StartOptions }
  | { op: "stop" }
  | { op: "reset" }
  | { op: "press"; key: string; says: string }
  | { op: "perform"; command: Command; says: string }
  | { op: "type"; text: string; says: string }
  | { op: "act"; says: string }
  | { op: "readLog" }
  | { op: "readLast" };

export interface Scenario {
  name: string;
  ops: Op[];
}

export interface Call {
  method: string;
  args: unknown[];
}

export interface Run {
  calls: Call[];
  reads: unknown[];
}

/** A guidepup stand-in: it records every call and, like guidepup, logs one phrase per action, an empty one for a silent step. */
export function fakeGuidepup(says: { next: string }): { nvda: GuidepupNvda; calls: Call[] } {
  const calls: Call[] = [];
  let log: string[] = [];
  const record = <T>(method: string, args: unknown[], result: T): Promise<T> => {
    calls.push({ method, args });
    return Promise.resolve(result);
  };
  const act = (method: string, args: unknown[]): Promise<void> => {
    log.push(says.next);
    return record(method, args, undefined);
  };
  const nvda: GuidepupNvda = {
    start: (options) => record("start", [options], undefined),
    stop: () => record("stop", [], undefined),
    press: (key) => act("press", [key]),
    perform: (command) => act("perform", [command]),
    type: (text) => act("type", [text]),
    act: () => act("act", []),
    spokenPhraseLog: () => record("spokenPhraseLog", [], [...log]),
    lastSpokenPhrase: () => record("lastSpokenPhrase", [], log[log.length - 1] ?? ""),
    clearSpokenPhraseLog: () => {
      log = [];
      return record("clearSpokenPhraseLog", [], undefined);
    },
    clearItemTextLog: () => record("clearItemTextLog", [], undefined),
  };
  return { nvda, calls };
}

/** What the worker does today: the calls straight on guidepup. */
export async function runDirect(scenario: Scenario): Promise<Run> {
  const says = { next: "" };
  const { nvda, calls } = fakeGuidepup(says);
  const reads: unknown[] = [];
  for (const op of scenario.ops) {
    if ("says" in op) says.next = op.says;
    switch (op.op) {
      case "start": await nvda.start(op.options); break;
      case "stop": await nvda.stop(); break;
      case "reset": await nvda.clearSpokenPhraseLog(); await nvda.clearItemTextLog(); break;
      case "press": await nvda.press(op.key); break;
      case "perform": await nvda.perform(op.command); break;
      case "type": await nvda.type(op.text); break;
      case "act": await nvda.act(); break;
      case "readLog": reads.push(await nvda.spokenPhraseLog()); break;
      case "readLast": reads.push(await nvda.lastSpokenPhrase()); break;
    }
  }
  return { calls, reads };
}

/** The same scenario through an adapter. `makeSession` lets a test substitute a faulty adapter over the same fake. */
export async function runThroughInterface(
  scenario: Scenario,
  makeSession: (nvda: GuidepupNvda) => ScreenReaderSession,
): Promise<Run> {
  const says = { next: "" };
  const { nvda, calls } = fakeGuidepup(says);
  const session = makeSession(nvda);
  const reads: unknown[] = [];
  for (const op of scenario.ops) {
    if ("says" in op) says.next = op.says;
    switch (op.op) {
      case "start": await session.start(op.options); break;
      case "stop": await session.stop(); break;
      case "reset": await session.reset(); break;
      case "press": await session.step({ kind: "key", key: op.key }); break;
      case "perform": await session.step({ kind: "command", command: op.command }); break;
      case "type": await session.step({ kind: "type", text: op.text }); break;
      case "act": await session.step({ kind: "activate" }); break;
      case "readLog": reads.push(await session.phraseLog()); break;
      case "readLast": reads.push(await session.lastPhrase()); break;
    }
  }
  return { calls, reads };
}

/** Why two runs differ, or `null` when the calls, their arguments, their order and the phrase reads are identical. */
export function firstDifference(direct: Run, through: Run): string | null {
  const length = Math.max(direct.calls.length, through.calls.length);
  for (let i = 0; i < length; i++) {
    const a = JSON.stringify(direct.calls[i] ?? null);
    const b = JSON.stringify(through.calls[i] ?? null);
    if (a !== b) return `call ${i}: direct ${a}, through the interface ${b}`;
  }
  const a = JSON.stringify(direct.reads);
  const b = JSON.stringify(through.reads);
  return a === b ? null : `phrase reads: direct ${a}, through the interface ${b}`;
}

const moveToNextHeading = { id: "moveToNextHeading" };
const moveToNextLink = { id: "moveToNextLink" };

export const SCENARIOS: Scenario[] = [
  {
    name: "read-through: ArrowDown steps, each followed by a read of the log",
    ops: [
      { op: "start" },
      { op: "reset" },
      { op: "readLog" },
      { op: "press", key: "ArrowDown", says: "heading level 1, Welcome" },
      { op: "readLog" },
      { op: "press", key: "ArrowDown", says: "Some text" },
      { op: "readLog" },
      { op: "press", key: "ArrowDown", says: "link, Contact" },
      { op: "readLog" },
      { op: "readLast" },
    ],
  },
  {
    name: "letter sweep: next heading, then next link, to the end",
    ops: [
      { op: "start" },
      { op: "perform", command: moveToNextHeading, says: "heading level 2, News" },
      { op: "perform", command: moveToNextHeading, says: "heading level 2, Sport" },
      { op: "perform", command: moveToNextLink, says: "link, Home" },
      { op: "readLog" },
    ],
  },
  {
    name: "Tab: one utterance per stop, last phrase read",
    ops: [
      { op: "start" },
      { op: "press", key: "Tab", says: "navigation landmark, link, Skip to content" },
      { op: "readLast" },
      { op: "press", key: "Tab", says: "main landmark, button, Search" },
      { op: "readLast" },
      { op: "readLog" },
    ],
  },
  {
    name: "typing: clear the field, type, activate, read",
    ops: [
      { op: "start" },
      { op: "press", key: "Control+a", says: "selected" },
      { op: "press", key: "Delete", says: "blank" },
      { op: "type", text: "hello world", says: "h e l l o" },
      { op: "act", says: "Search, button" },
      { op: "readLog" },
    ],
  },
  {
    name: "silent step: guidepup logs an EMPTY phrase, and the worker's length comparison counts it",
    ops: [
      { op: "start" },
      { op: "press", key: "ArrowDown", says: "Some text" },
      { op: "readLog" },
      { op: "press", key: "ArrowDown", says: "" },
      { op: "readLog" },
      { op: "press", key: "ArrowDown", says: "More text" },
      { op: "readLog" },
    ],
  },
  {
    name: "restart: stop, start, reset between captures",
    ops: [
      { op: "start", options: { capture: "initial" } },
      { op: "press", key: "ArrowDown", says: "first page" },
      { op: "readLog" },
      { op: "stop" },
      { op: "start", options: { capture: "initial" } },
      { op: "reset" },
      { op: "readLog" },
      { op: "press", key: "ArrowDown", says: "second page" },
      { op: "readLog" },
    ],
  },
];
