/** The stream's messages, as docs/protocol.md describes them. One JSON object per line. */

export const PROTOCOL_VERSION = 2;

/** The fields each event type carries besides `v`, `seq`, `t` and `type`. The add-on's `EVENT_FIELDS` is the same table. */
export const EVENT_FIELDS = {
  hello: ["nvda", "wallClock", "commands", "settleMs"],
  gesture: ["key", "isModifier", "commandId"],
  speech: ["raw", "strings", "text", "commands", "priority", "trigger", "source"],
  scriptDone: ["commandId", "after", "mode"],
  cancel: [],
  event: ["name", "source"],
  buffer: ["state", "document", "mode"],
  sound: ["file"],
  synthSpeak: ["indexes"],
  index: ["index"],
  pong: ["id", "mode"],
  settled: ["after"],
  idle: ["after", "commandId", "settleMs"],
  audioDone: [],
  dropped: ["count", "fromSeq", "toSeq"],
  heartbeat: [],
  error: ["where", "message", "commandId"],
} as const satisfies Record<string, readonly string[]>;

export type EventType = keyof typeof EVENT_FIELDS;

interface Base {
  v: number;
  seq: number;
  /** The add-on's `time.perf_counter()`, in milliseconds. Comparable only with other events of the same session. */
  t: number;
}

export interface SourceObject {
  /** How the add-on found the object: `event` (the NVDA event being handled), `caret` (browse mode) or `focus` (a guess). */
  how: "event" | "caret" | "focus";
  role: string | null;
  states: string[];
  name: string | null;
  /** Milliseconds the add-on spent reading the three. */
  ms: number;
  error?: string;
}

export type Trigger =
  | { kind: "key"; key: string; commandId: number | null }
  | { kind: "event"; name: string }
  | { kind: "unknown" };

/** The mode NVDA is in, read from its state. `null` where the focus has no ready document. */
export type NvdaMode = "browse" | "focus" | null;

export interface SpeechCommand {
  command: string;
  [field: string]: unknown;
}

export type StreamEvent =
  | (Base & { type: "hello"; nvda: string; wallClock: number; commands: boolean; settleMs: number })
  | (Base & { type: "gesture"; key: string; isModifier: boolean; commandId: number | null })
  | (Base & {
      type: "speech";
      raw: string;
      strings: string[];
      text: string;
      commands: SpeechCommand[];
      priority: string;
      trigger: Trigger;
      source: SourceObject;
    })
  /** The key's script has finished: the speech between its `gesture` and this is that script's. `after` is the gesture's `seq`. */
  | (Base & { type: "scriptDone"; commandId: number | null; after: number; mode: NvdaMode })
  | (Base & { type: "cancel" })
  /** NVDA has run one of its events (`gainFocus`, `valueChange`, ...) on the object. */
  | (Base & { type: "event"; name: string; source: SourceObject })
  /** The focused document's buffer changed. `ready` is NVDA's `isReady and not isLoading`; `document` numbers each document. */
  | (Base & { type: "buffer"; state: "loading" | "ready" | "none"; document: number | null; mode: NvdaMode })
  /** NVDA played a wave file: `focusMode.wav` and `browseMode.wav` are its mode changes, which it does not speak. */
  | (Base & { type: "sound"; file: string })
  /** The synthesiser was handed an utterance that ends at these indexes, and later said it reached one. */
  | (Base & { type: "synthSpeak"; indexes: number[] })
  | (Base & { type: "index"; index: number })
  | (Base & { type: "pong"; id: number; mode: NvdaMode })
  | (Base & { type: "settled"; after: number | null })
  | (Base & { type: "idle"; after: number | null; commandId: number | null; settleMs: number })
  | (Base & { type: "audioDone" })
  | (Base & { type: "dropped"; count: number; fromSeq: number; toSeq: number })
  | (Base & { type: "heartbeat" })
  | (Base & { type: "error"; where: string; message: string; commandId: number | null });

export type EventOf<T extends EventType> = Extract<StreamEvent, { type: T }>;

export class ProtocolError extends Error {}

/** Parses one line, or throws a ProtocolError that says what is wrong. */
export function parseEvent(line: string): StreamEvent {
  let value: unknown;
  try {
    value = JSON.parse(line);
  } catch {
    throw new ProtocolError(`not JSON: ${line.slice(0, 80)}`);
  }
  if (typeof value !== "object" || value === null) throw new ProtocolError("not an object");
  const event = value as Record<string, unknown>;
  for (const key of ["v", "seq", "t", "type"]) if (!(key in event)) throw new ProtocolError(`missing ${key}`);
  if (event.v !== PROTOCOL_VERSION) throw new ProtocolError(`protocol version ${String(event.v)}, expected ${PROTOCOL_VERSION}`);
  const fields = EVENT_FIELDS[event.type as EventType] as readonly string[] | undefined;
  if (!fields) throw new ProtocolError(`unknown type ${String(event.type)}`);
  const missing = fields.find((field) => !(field in event));
  if (missing) throw new ProtocolError(`${String(event.type)} lacks ${missing}`);
  return event as unknown as StreamEvent;
}

/** Splits a byte stream into lines. A line may arrive in several chunks and several lines in one: both are read whole. */
export class LineSplitter {
  private rest = "";

  push(chunk: string): string[] {
    const parts = (this.rest + chunk).split("\n");
    this.rest = parts.pop() ?? "";
    return parts; // a blank line is kept: parseEvent refuses it, so malformed input is never skipped silently
  }
}
