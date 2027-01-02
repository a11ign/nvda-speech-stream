/** The stream's messages, as docs/protocol.md describes them. One JSON object per line. */

import type { StreamEvent } from "./protocol.types.ts";

export { LineSplitter } from "./line-splitter.ts";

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
  rawKey: ["vkCode", "scanCode", "extended", "injected", "pressed", "mode"],
  read: ["kind", "document", "changes", "start", "end", "ms", "count", "mode"],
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

export class ProtocolError extends Error {
  name = "ProtocolError";
}

/** Parses one `line`, or throws a ProtocolError that says what is wrong. */
export function parseEvent(line: string): StreamEvent {
  const event = withEnvelope(parseJson(line));
  const fields = EVENT_FIELDS[event.type as EventType] as readonly string[] | undefined;
  if (!fields) throw new ProtocolError(`unknown type ${String(event.type)}`);
  const missing = fields.find((field) => !Object.hasOwn(event, field));
  if (missing) throw new ProtocolError(`${String(event.type)} lacks ${missing}`);
  return event as unknown as StreamEvent;
}

/** The value `line` holds as JSON. */
function parseJson(line: string): unknown {
  try {
    return JSON.parse(line) as unknown;
  } catch {
    throw new ProtocolError(`not JSON: ${line.slice(0, 80)}`);
  }
}

/** `value` as an object that carries what every event does, in the version this client reads. */
function withEnvelope(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null) throw new ProtocolError("not an object");
  const event = value as Record<string, unknown>;
  for (const key of ["v", "seq", "t", "type"]) if (!Object.hasOwn(event, key)) throw new ProtocolError(`missing ${key}`);
  if (event.v !== PROTOCOL_VERSION) throw new ProtocolError(`protocol version ${String(event.v)}, expected ${PROTOCOL_VERSION}`);
  return event;
}
