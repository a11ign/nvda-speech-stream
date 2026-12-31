/**
 * A11-800, angle 1: our own screen-reader interface, with guidepup as one backend. A prototype, not the worker's code.
 *
 * The operations are the ones `screenreader-worker` really calls (`architecture_calls.json`): start, stop, press,
 * perform, type, act, and reads of the phrase log. A step is ONE action; what was said is read with `phraseLog()`,
 * exactly as the worker reads `spokenPhraseLog()` today. `step()` does not read the log for the caller: an adapter
 * that did would add a call the worker does not make, and the evidence would no longer be the same.
 */

import type { Action,GuidepupNvda, Listener, ScreenReaderEvent, ScreenReaderSession, Unsubscribe, Work } from "./boundary.types.ts";

/** The guidepup backend: each interface call is exactly one or two guidepup calls on `nvda`, in the order the worker makes them. */
export function guidepupSession(nvda: GuidepupNvda): ScreenReaderSession {
  const listeners = new Set<Listener>();
  const emit = broadcastTo(listeners);
  return {
    ...lifecycleOf(nvda, emit),
    step: (action) => reportedStep(nvda, emit, action),
    phraseLog: () => nvda.spokenPhraseLog(),
    lastPhrase: () => nvda.lastSpokenPhrase(),
    on: (listener) => subscribe(listeners, listener),
  };
}

/** Gives an event to every one of `listeners`. */
function broadcastTo(listeners: Set<Listener>): Listener {
  return (event) => {
    for (const listener of listeners) listener(event);
  };
}

/** Start, stop and reset of `nvda`, each reported to `emit` once it is done. */
function lifecycleOf(nvda: GuidepupNvda, emit: Listener): Pick<ScreenReaderSession, "start" | "stop" | "reset"> {
  return {
    start: (options) => reportAfter(() => nvda.start(options), emit, { kind: "start" }),
    stop: () => reportAfter(() => nvda.stop(), emit, { kind: "stop" }),
    reset: () => reportAfter(() => clearLogs(nvda), emit, { kind: "reset" }),
  };
}

/** Does `work`, then gives `event` to `emit`. Nothing is reported when the work fails. */
async function reportAfter(work: Work, emit: Listener, event: ScreenReaderEvent): Promise<void> {
  await work();
  emit(event);
}

/** Clears the phrase log of `nvda`, then its item-text log. */
async function clearLogs(nvda: GuidepupNvda): Promise<void> {
  await nvda.clearSpokenPhraseLog();
  await nvda.clearItemTextLog();
}

/** Does one `action` on `nvda` and tells `emit` when it begins and when it ends. */
async function reportedStep(nvda: GuidepupNvda, emit: Listener, action: Action): Promise<void> {
  emit({ kind: "action", phase: "begin", action });
  await run(nvda, action);
  emit({ kind: "action", phase: "end", action });
}

/** The one guidepup call on `nvda` that does `action`. */
function run(nvda: GuidepupNvda, action: Action): Promise<unknown> {
  if (action.kind === "key") return nvda.press(action.key);
  if (action.kind === "command") return nvda.perform(action.command);
  return action.kind === "type" ? nvda.type(action.text) : nvda.act();
}

/** Adds `listener` to `listeners` and returns what takes it out again. */
function subscribe(listeners: Set<Listener>, listener: Listener): Unsubscribe {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
