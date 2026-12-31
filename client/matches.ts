import type { AnswerType, SeenMatch, WaitForMatch, WaitMatch } from "./client.types.ts";
import { eventsLost, refuseFailure } from "./errors.ts";
import type { EventOf, StreamEvent } from "./protocol.types.ts";

/** Accepts the events after `afterSeq` that `match` accepts, and throws once events after it were lost. */
export function matchAfter<T extends StreamEvent>(afterSeq: number, match: WaitForMatch<T>): SeenMatch<T> {
  return (event) => {
    if (event.type === "dropped" && event.toSeq > afterSeq) throw eventsLost(event, "the wait cannot be trusted");
    return event.seq > afterSeq && match(event) ? event : undefined;
  };
}

/**
 * Accepts the event that says `index` was reached, or a cancel once the utterance that names it was handed to the
 * synthesiser. `earlier` holds the events too old to end the wait, which may already have handed it over.
 */
export function indexOrCancel(index: number, earlier: readonly StreamEvent[]): WaitForMatch<EventOf<"index"> | EventOf<"cancel">> {
  const isNaming = (event: StreamEvent) => event.type === "synthSpeak" && event.indexes.includes(index);
  let isHanded = earlier.some(isNaming);
  return (event): event is EventOf<"index"> | EventOf<"cancel"> => {
    isHanded ||= isNaming(event);
    return (isHanded && event.type === "cancel") || (event.type === "index" && event.index === index);
  };
}

/** Accepts the event of type `answers` that carries the question's `id`, and throws when the question failed. */
export function answerTo<T extends AnswerType>(answers: T, id: number): WaitMatch<EventOf<T>> {
  return (event) => {
    refuseFailure(event, id, "the answer may be among them");
    return event.type === answers && "id" in event && event.id === id ? (event as EventOf<T>) : undefined;
  };
}

export function isSettled(event: StreamEvent): event is EventOf<"settled"> {
  return event.type === "settled";
}

export function isReadyBuffer(event: StreamEvent): event is EventOf<"buffer"> {
  return event.type === "buffer" && event.state === "ready";
}

/** Accepts the NVDA events that have one of `names`. */
export function nvdaEventNamed(names: readonly string[]): WaitForMatch<EventOf<"event">> {
  return (event): event is EventOf<"event"> => event.type === "event" && names.includes(event.name);
}
