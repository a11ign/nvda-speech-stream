/**
 * A11-800, angle 1: our own screen-reader interface, with guidepup as one backend. A prototype, not the worker's code.
 *
 * The operations are the ones `screenreader-worker` really calls (`architecture_calls.json`): start, stop, press,
 * perform, type, act, and reads of the phrase log. A step is ONE action; what was said is read with `phraseLog()`,
 * exactly as the worker reads `spokenPhraseLog()` today. `step()` does not read the log for the caller: an adapter
 * that did would add a call the worker does not make, and the evidence would no longer be the same.
 */

/** An NVDA command, opaque here: the worker passes `nvda.keyboardCommands.<name>` through untouched. */
export type Command = unknown;

export type StartOptions = Record<string, unknown> | undefined;

export type Action =
  | { kind: "key"; key: string }
  | { kind: "command"; command: Command }
  | { kind: "type"; text: string }
  | { kind: "activate" };

/** What a backend tells a listener. A guidepup backend can say only that an action began and ended: it has no speech events. */
export type ScreenReaderEvent =
  | { kind: "action"; phase: "begin" | "end"; action: Action }
  | { kind: "reset" }
  | { kind: "start" | "stop" };

export type Listener = (event: ScreenReaderEvent) => void;

export interface ScreenReaderSession {
  start(options?: StartOptions): Promise<void>;
  stop(): Promise<void>;
  /** Forget what was said so far, as the worker does between captures: the phrase log and the item-text log. */
  reset(): Promise<void>;
  /** One action. Resolves when the backend says the action is done. */
  step(action: Action): Promise<void>;
  /** Every phrase said since the last reset, empty phrases included. */
  phraseLog(): Promise<readonly string[]>;
  /** The newest phrase, as the backend reports it. */
  lastPhrase(): Promise<string>;
  on(listener: Listener): () => void;
}

/** The part of guidepup's `nvda` object that the worker uses. A test double implements the same surface. */
export interface GuidepupNvda {
  start(options?: StartOptions): Promise<void>;
  stop(): Promise<void>;
  press(key: string): Promise<unknown>;
  perform(command: Command): Promise<unknown>;
  type(text: string): Promise<unknown>;
  act(): Promise<unknown>;
  spokenPhraseLog(): Promise<string[]>;
  lastSpokenPhrase(): Promise<string>;
  clearSpokenPhraseLog(): Promise<void>;
  clearItemTextLog(): Promise<void>;
}

/** The guidepup backend: each interface call is exactly one or two guidepup calls, in the order the worker makes them. */
export function guidepupSession(nvda: GuidepupNvda): ScreenReaderSession {
  const listeners = new Set<Listener>();
  const emit = (event: ScreenReaderEvent): void => {
    for (const listener of listeners) listener(event);
  };
  const run = (action: Action): Promise<unknown> => {
    switch (action.kind) {
      case "key":
        return nvda.press(action.key);
      case "command":
        return nvda.perform(action.command);
      case "type":
        return nvda.type(action.text);
      case "activate":
        return nvda.act();
    }
  };
  return {
    async start(options) {
      await nvda.start(options);
      emit({ kind: "start" });
    },
    async stop() {
      await nvda.stop();
      emit({ kind: "stop" });
    },
    async reset() {
      await nvda.clearSpokenPhraseLog();
      await nvda.clearItemTextLog();
      emit({ kind: "reset" });
    },
    async step(action) {
      emit({ kind: "action", phase: "begin", action });
      await run(action);
      emit({ kind: "action", phase: "end", action });
    },
    phraseLog: () => nvda.spokenPhraseLog(),
    lastPhrase: () => nvda.lastSpokenPhrase(),
    on(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}
