import type { EventType } from "./protocol.ts";
import type { SourceObject } from "./source-object.types.ts";

export type * from "./source-object.types.ts";

interface Base {
  v: number;
  seq: number;
  /** The add-on's `time.perf_counter()`, in milliseconds. Comparable only with other events of the same session. */
  t: number;
}

export type Trigger = { kind: "key"; key: string; commandId: number | null; } |
{ kind: "event"; name: string; } |
{ kind: "unknown"; };

/** The focus has no ready document. */
type NoReadyDocument = null;

/** The mode NVDA is in, read from its state. */
export type NvdaMode = "browse" | "focus" | NoReadyDocument;

/** There is no document, or it is read through neither of the two. */
type NeitherApi = null;

/** What NVDA reads the focused document through (A11-1046). */
export type DocumentApi = "virtualBuffer" | "uia" | NeitherApi;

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

/** The id of the client's question, `null` where the add-on acted by itself. */
type AskedBy = number | null;

/** The object found where Windows says the focus is, `null` when there is none. */
type FoundObject = SourceObject | null;

/**
 * `bufferChanges` says the add-on reports every change of a buffer: an older build lacks it, and its silence says nothing
 * (A11-969). `focusCommand` says it takes `{"type":"focus"}` (A11-973). `documentApi` says `buffer` and `pong` carry `api`
 * and `scriptSpeech` that `speech` carries `inScript` (both A11-1046): an older build lacks all four. `nearLine` says it takes
 * `{"type":"near"}` (A11-1091). `eventOrder` says every key and read is sent, which only `treeRecording` asks for (A11-1296).
 */
type HelloEvent = Base & { type: "hello"; nvda: string; wallClock: number; commands: boolean; settleMs: number; bufferChanges?: true; focusCommand?: true; documentApi?: true; scriptSpeech?: true; nearLine?: true; eventOrder?: true; };

/** The key's script has finished: the speech between its `gesture` and this is that script's. `after` is the gesture's `seq`. */
type ScriptDoneEvent = Base & { type: "scriptDone"; commandId: number | null; after: number; mode: NvdaMode; };

/** NVDA has run one of its events (`gainFocus`, `valueChange`, ...) on the object. */
type NvdaRanEvent = Base & { type: "event"; name: string; source: SourceObject; mode?: NvdaMode; };

/** A key going down or up, as NVDA's keyboard hook sees it (A11-1296, with `treeRecording`). */
type RawKeyEvent = Base & { type: "rawKey"; vkCode: number; scanCode: number; extended: boolean; injected: boolean; pressed: boolean; mode: NvdaMode; };

/**
 * NVDA read a buffer: its text, its fields, or a search for an element (A11-1296, with `treeRecording`). Like reads with
 * nothing between them are one event of `count`: `start` to `end` covers them and `ms` is their sum. `document` is null for
 * one the focus has never been in. A search covers where it began and what it found, with `start` null from the top and `end` null where it found nothing.
 */
type ReadEvent = Base & { type: "read"; kind: "text" | "fields" | "search"; document: number | null; changes: number; start: number | null; end: number | null; ms: number; count: number; mode: NvdaMode; };

/** The focused document's buffer changed. `ready` is NVDA's `isReady and not isLoading`; `document` numbers each document. */
type BufferEvent = Base & { type: "buffer"; state: "loading" | "ready" | "none"; document: number | null; mode: NvdaMode; api?: DocumentApi; };

/**
 * NVDA updated a buffer, the text changed or not; `count` is its updates so far. Updates under 20 ms apart are one event.
 * `ms` is what reading the newest one took, and `null` with `bufferRecording` off, when nothing of it is read.
 */
type BufferChangeEvent = Base & { type: "bufferChange"; document: number; count: number; ms: number | null; mode?: NvdaMode; };

/**
 * The add-on queued a `gainFocus` for where Windows says the focus is, by itself (`id` null) or because a client asked.
 * `source` is null when there is no such object, and `inDocument` says whether it is a web document or inside one. An
 * older build sends `reason` alone (A11-973).
 */
type FocusRetakenEvent = Base & { type: "focusRetaken"; reason: string; id?: AskedBy; source?: FoundObject; inDocument?: boolean; };

/**
 * The answer to `near`: where the caret's line and the next one are (`rect`), what the next one says (`text`, null on the
 * last line) and the focus object's states and place. `rect` is null with a `reason` when it could not be read. `document`
 * numbers it as `buffer` does, and `ms` is what answering took on NVDA's main thread (A11-1091).
 */
type NearEvent = Base & {
  type: "near";
  id: number;
  document: number | null;
  rect: Rect | null;
  text: string | null;
  focus: { states: string[]; rect: Rect | null; error?: string; } | null;
  ms: number;
  reason?: string;
  /** `rect` is the whole document's: text of these lines stands directly in the body, in no element of its own. */
  wholeDocument?: true;
};

/** NVDA played a wave file: `focusMode.wav` and `browseMode.wav` are its mode changes, which it does not speak. */
type SoundEvent = Base & { type: "sound"; file: string; };

/** The synthesiser was handed an utterance that ends at these indexes, and later said it reached one. */
type SynthSpeakEvent = Base & { type: "synthSpeak"; indexes: number[]; };

export type StreamEvent =
  | HelloEvent
  | (Base & { type: "gesture"; key: string; isModifier: boolean; commandId: number | null; mode?: NvdaMode; })
  | RawKeyEvent
  | ReadEvent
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
    mode?: NvdaMode;
  })
  | ScriptDoneEvent
  | (Base & { type: "cancel"; })
  | NvdaRanEvent
  | BufferEvent
  | BufferChangeEvent
  | FocusRetakenEvent
  | NearEvent
  | SoundEvent
  | SynthSpeakEvent
  | (Base & { type: "index"; index: number; })
  | (Base & { type: "pong"; id: number; mode: NvdaMode; api?: DocumentApi; })
  | (Base & { type: "settled"; after: number | null; })
  | (Base & { type: "idle"; after: number | null; commandId: number | null; settleMs: number; })
  | (Base & { type: "audioDone"; })
  | (Base & { type: "dropped"; count: number; fromSeq: number; toSeq: number; })
  | (Base & { type: "heartbeat"; })
  | (Base & { type: "error"; where: string; message: string; commandId: number | null; });

export type EventOf<T extends EventType> = Extract<StreamEvent, { type: T; }>;
