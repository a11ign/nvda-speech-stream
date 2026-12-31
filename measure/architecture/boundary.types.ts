/** An NVDA command, opaque here: the worker passes `nvda.keyboardCommands.<name>` through untouched. */
export type Command = unknown;

export type StartOptions = Record<string, unknown>;

export type Action = { kind: "key"; key: string; } |
{ kind: "command"; command: Command; } |
{ kind: "type"; text: string; } |
{ kind: "activate"; };

/** What a backend tells a listener. A guidepup backend can say only that an action began and ended: it has no speech events. */
export type ScreenReaderEvent = { kind: "action"; phase: "begin" | "end"; action: Action; } |
{ kind: "reset"; } |
{ kind: "start" | "stop"; };

export type Listener = (event: ScreenReaderEvent) => void;

/** Something a session does that can then be reported. */
export type Work = () => Promise<void>;

/** Takes a listener out again. */
export type Unsubscribe = () => void;

export interface ScreenReaderSession {
  start(options?: StartOptions): Promise<void>;
  stop(): Promise<void>;
  /** Forget what was said so far, as the worker does between captures: the phrase log and the item-text log. */
  reset(): Promise<void>;
  /** Does one `action`. Resolves when the backend says the action is done. */
  step(action: Action): Promise<void>;
  /** Every phrase said since the last reset, empty phrases included. */
  phraseLog(): Promise<readonly string[]>;
  /** The newest phrase, as the backend reports it. */
  lastPhrase(): Promise<string>;
  on(listener: Listener): Unsubscribe;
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
