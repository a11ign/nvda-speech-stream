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
  bufferChange: ["document", "count", "ms"],
  focusRetaken: ["reason"],
  near: ["id", "document", "rect", "text", "focus", "ms"],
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
  /** On speech, when the focus has a ready virtual buffer (A11-964). */
  buffer?: BufferAtSpeech;
  /** On the first speech of the `downArrow` that starts a read-through, with the setting `bufferRecording`. */
  snapshot?: BufferSnapshot;
  /** On speech, with the setting `treeRecording` (A11-1139). */
  tree?: TreeAtSpeech;
  /** With the same setting, on the speech of a focus event (`gainFocus`, `focusEntered`) or of NVDA+Tab. */
  focus?: FocusChain;
}

/** The focused buffer at one moment, or why it could not be read. `buffer` numbers its markup, `null` where a bound left it out. */
export type TreeState =
  | { error: string; ms: number; key?: number }
  | {
      error?: undefined;
      buffer: number | null;
      document: number;
      t: number;
      changes: number;
      offset: number;
      /** With `rootID`, NVDA's identifier of the document's root. */
      docHandle: number;
      rootID: number;
      ms: number;
      /** On `before`: the `seq` of the key's `gesture`. */
      key?: number;
    };

/** One buffer's whole markup, sent once: what NVDA's `VBuf_getTextInRange` gives, as UTF-8, zlib then base64. */
export interface TreeBuffer {
  number: number;
  document: number;
  packed: string;
  /** The markup's size before packing. */
  bytes: number;
  readMs: number;
  packMs: number;
}

export interface TreeAtSpeech {
  /** As the last key's script found it; `null` when no script has run since the last key, or with no ready buffer. */
  before: TreeState | null;
  /** As this speech found it; `null` with no ready buffer. */
  now: TreeState | null;
  buffers: TreeBuffer[];
  /** Buffers the bounds left out since the last speech event. */
  cut: { documentFull: number; sessionFull: number };
}

/** What the browser answers of one object. A question it could not answer is absent, and said under `errors`. */
export interface FocusedObject {
  msaaRole?: number | string;
  msaaStates?: number;
  ia2Role?: number;
  ia2States?: number;
  name?: string | null;
  value?: string | null;
  description?: string | null;
  shortcut?: string | null;
  /** IAccessible2's attributes string. */
  attributes?: string | null;
  uniqueID?: number;
  /** Left, top, width and height on the screen. */
  location?: number[];
  relations?: { type: string; count: number; targets: { uniqueID?: number; errors?: Record<string, string> }[] }[];
  /** Absent where the object has no text interface. */
  text?: { length: number; text: string; caret?: number; selections?: [number, number][]; errors?: Record<string, string> };
  errors?: Record<string, string>;
}

export interface FocusChain {
  /** The focus first, then its ancestors up to the outermost document. */
  objects: FocusedObject[];
  /** Objects not read, the time having run out. */
  omitted: number;
  ms: number;
}

/** The buffer as a speech event found it. Times are on the clock of the events' `t`, offsets are NVDA's buffer offsets. */
export interface BufferAtSpeech {
  document: number;
  t: number;
  /** Changes of this document's buffer so far. */
  changes: number;
  /** `[t, text length]` of each change since the last speech event of this document. */
  since: [number, number][];
  /** Older changes that did not fit `since`. */
  omitted: number;
  /** The cursor: where the key before this speech's key left it. */
  offset: number;
  /** The different changes of the text since the last speech event of this document, each with what surrounds it (A11-966). */
  around: ChangeAround[];
  /** Since the same: changes already kept, updates that left the text the same, different changes past the cap, unreadable texts. */
  aroundCounts: { repeated: number; unchanged: number; omitted: number; unread: number };
  /** What the changes since the same cost on NVDA's main thread, in milliseconds. */
  changeMs: { max: number; sum: number };
  /** Milliseconds the add-on spent reading this. */
  ms: number;
}

/** One control field. Its offsets are clipped to the range that was read. */
export interface BufferControl {
  role: string;
  name: string | null;
  level: string | null;
  landmark: string | null;
  states: string[];
  /** With `node`, NVDA's identifier of the node. */
  docHandle: number | null;
  node: number | null;
  tag: string | null;
  id: string | null;
  class: string | null;
  at: number;
  end: number | null;
}

/** One change of the text. `removed` and `inserted` are cut at 2,000 characters, and the lengths say how long they were. */
export type ChangeAround = {
  t: number;
  offset: number;
  removed: string;
  removedLength: number;
  inserted: string;
  insertedLength: number;
} & (
  | { error: string }
  /** The text and fields now, from 200 characters before the change to 200 after it, starting at offset `at`. */
  | { error?: undefined; at: number; text: string; textTruncated: boolean; controls: BufferControl[]; controlsDropped: number }
);

/** `error` and `ms` alone when the buffer could not be read. */
export type BufferSnapshot = { error: string; ms: number } | ReadSnapshot;

export interface ReadSnapshot {
  error?: undefined;
  text: string;
  textTruncated: boolean;
  controls: BufferControl[];
  controlsDropped: number;
  /** The text to compare later changes with could not be read, so this read has no `around` records. */
  aroundError?: string;
  changes: number;
  offset: number;
  t: number;
  ms: number;
}

export type Trigger =
  | { kind: "key"; key: string; commandId: number | null }
  | { kind: "event"; name: string }
  | { kind: "unknown" };

/** The mode NVDA is in, read from its state. `null` where the focus has no ready document. */
export type NvdaMode = "browse" | "focus" | null;
/** What NVDA reads the focused document through (A11-1046). `null` where there is no document or it is neither. */
export type DocumentApi = "virtualBuffer" | "uia" | null;

/** A place on screen, in the physical pixels of the document window's client area. */
export interface Rect {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface SpeechCommand {
  command: string;
  [field: string]: unknown;
}

export type StreamEvent =
  /**
   * `bufferChanges` says the add-on reports every change of a buffer: an older build lacks it, and its silence says nothing
   * (A11-969). `focusCommand` says it takes `{"type":"focus"}` (A11-973). `documentApi` says `buffer` and `pong` carry `api`
   * and `scriptSpeech` that `speech` carries `inScript` (both A11-1046): an older build lacks all four. `nearLine` says it takes
   * `{"type":"near"}` (A11-1091).
   */
  | (Base & { type: "hello"; nvda: string; wallClock: number; commands: boolean; settleMs: number; bufferChanges?: true; focusCommand?: true; documentApi?: true; scriptSpeech?: true; nearLine?: true })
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
      /** Said while a key's script was running, as a title or current-line report is, and a browser's notice is not (A11-1046; docs/protocol.md). */
      inScript?: boolean;
    })
  /** The key's script has finished: the speech between its `gesture` and this is that script's. `after` is the gesture's `seq`. */
  | (Base & { type: "scriptDone"; commandId: number | null; after: number; mode: NvdaMode })
  | (Base & { type: "cancel" })
  /** NVDA has run one of its events (`gainFocus`, `valueChange`, ...) on the object. */
  | (Base & { type: "event"; name: string; source: SourceObject })
  /** The focused document's buffer changed. `ready` is NVDA's `isReady and not isLoading`; `document` numbers each document. */
  | (Base & { type: "buffer"; state: "loading" | "ready" | "none"; document: number | null; mode: NvdaMode; api?: DocumentApi })
  /**
   * NVDA updated a buffer, the text changed or not; `count` is its updates so far. Updates under 20 ms apart are one event.
   * `ms` is what reading the newest one took, and `null` with `bufferRecording` off, when nothing of it is read.
   */
  | (Base & { type: "bufferChange"; document: number; count: number; ms: number | null })
  /**
   * The add-on queued a `gainFocus` for where Windows says the focus is, by itself (`id` null) or because a client asked.
   * `source` is null when there is no such object, and `inDocument` says whether it is a web document or inside one. An
   * older build sends `reason` alone (A11-973).
   */
  | (Base & { type: "focusRetaken"; reason: string; id?: number | null; source?: SourceObject | null; inDocument?: boolean })
  /**
   * The answer to `near`: where the caret's line and the next one are (`rect`), what the next one says (`text`, null on the
   * last line) and the focus object's states and place. `rect` is null with a `reason` when it could not be read. `document`
   * numbers it as `buffer` does, and `ms` is what answering took on NVDA's main thread (A11-1091).
   */
  | (Base & {
      type: "near";
      id: number;
      document: number | null;
      rect: Rect | null;
      text: string | null;
      focus: { states: string[]; rect: Rect | null; error?: string } | null;
      ms: number;
      reason?: string;
      /** `rect` is the whole document's: text of these lines stands directly in the body, in no element of its own. */
      wholeDocument?: true;
    })
  /** NVDA played a wave file: `focusMode.wav` and `browseMode.wav` are its mode changes, which it does not speak. */
  | (Base & { type: "sound"; file: string })
  /** The synthesiser was handed an utterance that ends at these indexes, and later said it reached one. */
  | (Base & { type: "synthSpeak"; indexes: number[] })
  | (Base & { type: "index"; index: number })
  | (Base & { type: "pong"; id: number; mode: NvdaMode; api?: DocumentApi })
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
