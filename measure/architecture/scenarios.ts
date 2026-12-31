/**
 * A11-800, angle 1: the scenarios, a fake guidepup that records its calls, and the comparison.
 *
 * A scenario is DATA: a list of operations. It is run twice, once straight against the fake (what the worker does today)
 * and once through the interface's adapter. The two runs must make the same calls, with the same arguments, in the same
 * order, and read back the same phrase log. The operations are the worker's own, taken from `architecture_calls.json`.
 */
import type { Action, GuidepupNvda, ScreenReaderSession } from "./boundary.types.ts";
import type {
  ActionOp,
  ActionOrReadOp,
  Call,
  FakeGuidepupResult,
  FakeGuidepupSays,
  FakeLogCalls,
  LogPhrase,
  Op,
  PerformerFor,
  Recorder,
  Run,
  RunThroughInterfaceMakeSession,
  Scenario,
} from "./scenarios.types.ts";

/** What the worker does today: the calls of `scenario` straight on guidepup. */
export function runDirect(scenario: Scenario): Promise<Run> {
  return replay(scenario, (nvda) => (op, reads) => performDirect(nvda, op, reads));
}

/** Performs the ops of `scenario` in turn on a fresh fake, with what `performerFor` builds on that fake. */
async function replay(scenario: Scenario, performerFor: PerformerFor): Promise<Run> {
  const says = { next: "" };
  const { nvda, calls } = fakeGuidepup(says);
  const perform = performerFor(nvda);
  const reads: unknown[] = [];
  for (const op of scenario.ops) {
    if ("says" in op) says.next = op.says;
    await perform(op, reads);
  }
  return { calls, reads };
}

/** Makes the guidepup calls of `op` on `nvda`; what a read returns is added to `reads`. */
function performDirect(nvda: GuidepupNvda, op: Op, reads: unknown[]): Promise<unknown> {
  if (op.op === "start") return nvda.start(op.options);
  if (op.op === "stop") return nvda.stop();
  return op.op === "reset" ? resetDirect(nvda) : actOrReadDirect(nvda, op, reads);
}

/** The two clears the worker makes on `nvda` between captures. */
async function resetDirect(nvda: GuidepupNvda): Promise<void> {
  await nvda.clearSpokenPhraseLog();
  await nvda.clearItemTextLog();
}

/** The one guidepup call on `nvda` for an `op` that is an action or a read; what a read returns is added to `reads`. */
function actOrReadDirect(nvda: GuidepupNvda, op: ActionOrReadOp, reads: unknown[]): Promise<unknown> {
  if (op.op === "readLog") return noteRead(reads, nvda.spokenPhraseLog());
  if (op.op === "readLast") return noteRead(reads, nvda.lastSpokenPhrase());
  return actDirect(nvda, op);
}

/** Adds to `reads` what `reading` comes back with. */
async function noteRead(reads: unknown[], reading: Promise<unknown>): Promise<void> {
  reads.push(await reading);
}

/** The one guidepup call on `nvda` for an `op` that is an action. */
function actDirect(nvda: GuidepupNvda, op: ActionOp): Promise<unknown> {
  if (op.op === "press") return nvda.press(op.key);
  if (op.op === "perform") return nvda.perform(op.command);
  return op.op === "type" ? nvda.type(op.text) : nvda.act();
}

/**
 * A guidepup stand-in: it records every call and, like guidepup, logs one phrase per action, an empty one for a silent step.
 * The phrase each action logs is the one `says` holds at that moment.
 */
export function fakeGuidepup(says: FakeGuidepupSays): FakeGuidepupResult {
  const calls: Call[] = [];
  const record = recorderInto(calls);
  const log = new PhraseLog();
  const nvda: GuidepupNvda = {
    start: (options) => record("start", [options], undefined),
    stop: () => record("stop", [], undefined),
    ...fakeActions(record, () => log.add(says.next)),
    ...fakeLogCalls(record, log),
  };
  return { nvda, calls };
}

/** Notes each call in `calls` and answers it with the result it is given. */
function recorderInto(calls: Call[]): Recorder {
  return (method, arguments_, result) => {
    calls.push({ method, args: arguments_ });
    return Promise.resolve(result);
  };
}

/** The phrases the fake has logged since its last clear. */
class PhraseLog {
  private phrases: string[] = [];

  add(phrase: string): void {
    this.phrases.push(phrase);
  }

  all(): string[] {
    return [...this.phrases];
  }

  last(): string {
    return this.phrases.at(-1) ?? "";
  }

  clear(): void {
    this.phrases = [];
  }
}

/** The fake's four actions: each calls `logPhrase` and then `record`. */
function fakeActions(record: Recorder, logPhrase: LogPhrase): Pick<GuidepupNvda, "press" | "perform" | "type" | "act"> {
  const act = (method: string, arguments_: unknown[]): Promise<void> => {
    logPhrase();
    return record(method, arguments_, undefined);
  };
  return {
    press: (key) => act("press", [key]),
    perform: (command) => act("perform", [command]),
    type: (text) => act("type", [text]),
    act: () => act("act", []),
  };
}

/** The fake's reads and clears of the phrase `log`, each given to `record`. */
function fakeLogCalls(record: Recorder, log: PhraseLog): FakeLogCalls {
  return {
    spokenPhraseLog: () => record("spokenPhraseLog", [], log.all()),
    lastSpokenPhrase: () => record("lastSpokenPhrase", [], log.last()),
    clearSpokenPhraseLog: () => {
      log.clear();
      return record("clearSpokenPhraseLog", [], undefined);
    },
    clearItemTextLog: () => record("clearItemTextLog", [], undefined),
  };
}

/** The same `scenario` through an adapter. `makeSession` lets a test substitute a faulty adapter over the same fake. */
export function runThroughInterface(
  scenario: Scenario,
  makeSession: RunThroughInterfaceMakeSession,
): Promise<Run> {
  return replay(scenario, (nvda) => {
    const session = makeSession(nvda);
    return (op, reads) => performThroughInterface(session, op, reads);
  });
}

/** Does `op` through the `session`; what a read returns is added to `reads`. */
function performThroughInterface(session: ScreenReaderSession, op: Op, reads: unknown[]): Promise<unknown> {
  if (op.op === "start") return session.start(op.options);
  if (op.op === "stop") return session.stop();
  return op.op === "reset" ? session.reset() : actOrReadThroughInterface(session, op, reads);
}

/** An action or a read `op` through the `session`; what a read returns is added to `reads`. */
function actOrReadThroughInterface(session: ScreenReaderSession, op: ActionOrReadOp, reads: unknown[]): Promise<unknown> {
  if (op.op === "readLog") return noteRead(reads, session.phraseLog());
  if (op.op === "readLast") return noteRead(reads, session.lastPhrase());
  return session.step(actionOf(op));
}

/** The interface's action for an `op` that is one. */
function actionOf(op: ActionOp): Action {
  if (op.op === "press") return { kind: "key", key: op.key };
  if (op.op === "perform") return { kind: "command", command: op.command };
  return op.op === "type" ? { kind: "type", text: op.text } : { kind: "activate" };
}

/** Why the runs `direct` and `through` differ, or `null` when the calls, their arguments, their order and the phrase reads are identical. */
export function firstDifference(direct: Run, through: Run): string | null {
  const length = Math.max(direct.calls.length, through.calls.length);
  for (let index = 0; index < length; index++) {
    const difference = callDifference(direct.calls[index], through.calls[index], index);
    if (difference !== null) return difference;
  }
  const directReads = JSON.stringify(direct.reads);
  const throughReads = JSON.stringify(through.reads);
  return directReads === throughReads ? null : `phrase reads: direct ${directReads}, through the interface ${throughReads}`;
}

/** How the calls `direct` and `through` differ, both at place `index` of their runs; `null` when they do not. */
function callDifference(direct: Call | undefined, through: Call | undefined, index: number): string | null {
  const expected = JSON.stringify(direct ?? null);
  const actual = JSON.stringify(through ?? null);
  return expected === actual ? null : `call ${index}: direct ${expected}, through the interface ${actual}`;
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
