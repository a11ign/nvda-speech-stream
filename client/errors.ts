import type { EventOf, StreamEvent } from "./protocol.types.ts";

export class SpeechStreamError extends Error {
  name = "SpeechStreamError";
}

/**
 * Throws when `event` means the command `commandId` cannot be answered in full: the add-on's error for it, or lost events.
 * `consequence` says what the lost events make untrustworthy.
 */
export function refuseFailure(event: StreamEvent, commandId: number, consequence: string): void {
  if (event.type === "error" && event.commandId === commandId) throw new SpeechStreamError(`${event.where}: ${event.message}`);
  if (event.type === "dropped") throw eventsLost(event, consequence);
}

/**
 * The error for a `dropped` event.
 * @param dropped the event that says what was lost
 * @param dropped.count how many events
 * @param dropped.fromSeq the first of them
 * @param dropped.toSeq the last of them
 * @param consequence what the lost events make untrustworthy
 */
export function eventsLost({ count, fromSeq, toSeq }: EventOf<"dropped">, consequence: string): SpeechStreamError {
  return new SpeechStreamError(`${count} events were lost (seq ${fromSeq} to ${toSeq}): ${consequence}`);
}
