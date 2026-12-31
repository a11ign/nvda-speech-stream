import type { Command, GuidepupNvda, ScreenReaderSession,StartOptions } from "./boundary.types.ts";

export type Op = { op: "start"; options?: StartOptions; } |
{ op: "stop"; } |
{ op: "reset"; } |
{ op: "press"; key: string; says: string; } |
{ op: "perform"; command: Command; says: string; } |
{ op: "type"; text: string; says: string; } |
{ op: "act"; says: string; } |
{ op: "readLog"; } |
{ op: "readLast"; };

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

export type FakeGuidepupSays = { next: string; };

export type FakeGuidepupResult = { nvda: GuidepupNvda; calls: Call[]; };

export type RunThroughInterfaceMakeSession = (nvda: GuidepupNvda) => ScreenReaderSession;

/** The ops that are one action of the screen reader. */
export type ActionOp = Extract<Op, { op: "press" | "perform" | "type" | "act"; }>;

export type Performer = (op: Op, reads: unknown[]) => Promise<unknown>;

export type PerformerFor = (nvda: GuidepupNvda) => Performer;

/** The ops that act on the screen reader or read it: all but start, stop and reset. */
export type ActionOrReadOp = Exclude<Op, { op: "start" | "stop" | "reset"; }>;

export type Recorder = <T>(method: string, arguments_: unknown[], result: T) => Promise<T>;

export type LogPhrase = () => void;

export type FakeLogCalls = Pick<GuidepupNvda, "spokenPhraseLog" | "lastSpokenPhrase" | "clearSpokenPhraseLog" | "clearItemTextLog">;
