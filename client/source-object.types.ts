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
export type TreeState = { error: string; ms: number; key?: number; } |
{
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
  cut: { documentFull: number; sessionFull: number; };
}

/** What the browser answers of one object. A question it could not answer is absent, and said under `errors`. */
/** A text the browser answered with, `null` where it answered that there is none. */
type BrowserText = string | null;

export interface FocusedObject {
  msaaRole?: number | string;
  msaaStates?: number;
  ia2Role?: number;
  ia2States?: number;
  name?: BrowserText;
  value?: BrowserText;
  description?: BrowserText;
  shortcut?: BrowserText;
  /** IAccessible2's attributes string. */
  attributes?: BrowserText;
  uniqueID?: number;
  /** Left, top, width and height on the screen. */
  location?: number[];
  relations?: { type: string; count: number; targets: { uniqueID?: number; errors?: Record<string, string>; }[]; }[];
  /** Absent where the object has no text interface. */
  text?: { length: number; text: string; caret?: number; selections?: [number, number][]; errors?: Record<string, string>; };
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
  aroundCounts: { repeated: number; unchanged: number; omitted: number; unread: number; };
  /** What the changes since the same cost on NVDA's main thread, in milliseconds. */
  changeMs: { max: number; sum: number; };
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
} & (ChangeText | { error: string; });

/** The text and fields now, from 200 characters before the change to 200 after it, starting at offset `at`. */
type ChangeText = { error?: undefined; at: number; text: string; textTruncated: boolean; controls: BufferControl[]; controlsDropped: number; };

/** `error` and `ms` alone when the buffer could not be read. */
export type BufferSnapshot = ReadSnapshot | { error: string; ms: number; };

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
