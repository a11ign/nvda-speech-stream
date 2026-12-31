import type { CollectUntilEnd, Said, ScriptStep, Step, WaitMatch } from "./client.types.ts";
import { refuseFailure } from "./errors.ts";
import type { EventOf, StreamEvent } from "./protocol.types.ts";

/** Gathers what follows one key's gesture. An error naming the key, or lost events, throw. */
class StepGathering {
  private readonly commandId: number;
  private gesture: EventOf<"gesture"> | undefined;
  private readonly utterances: EventOf<"speech">[] = [];
  private cancels = 0;

  /** `commandId` is the key's: the gesture that carries it starts the step. */
  constructor(commandId: number) {
    this.commandId = commandId;
  }

  /** Takes in `event`, and returns what has been said so far, or `undefined` before the key's gesture. */
  hear(event: StreamEvent): Said | undefined {
    refuseFailure(event, this.commandId, "the step cannot be trusted");
    if (event.type === "gesture" && event.commandId === this.commandId) this.gesture = event;
    if (!this.gesture) return undefined;
    if (event.type === "speech") this.utterances.push(event);
    else if (event.type === "cancel") this.cancels += 1;
    return { commandId: this.commandId, gesture: this.gesture, utterances: this.utterances, cancels: this.cancels };
  }
}

/**
 * Accepts the event that `end` makes the step of key `commandId` from.
 * @param commandId the key's id
 * @param end makes the step once the event that ends it arrives
 */
export function matchStep<T>(commandId: number, end: CollectUntilEnd<T>): WaitMatch<T> {
  const gathering = new StepGathering(commandId);
  return (event) => {
    const said = gathering.hear(event);
    return said && end(event, said);
  };
}

/**
 * The step `said` makes when `event` is the first idle that follows its gesture. Another key pressed meanwhile gives that idle
 * a different `commandId`, so the `commandId` is not compared: a step is never missed.
 */
export function endAtIdle(event: StreamEvent, said: Said): Step | undefined {
  return event.type === "idle" && event.after !== null && event.after >= said.gesture.seq ? { ...said, idle: event, durationMs: event.t - said.gesture.t } : undefined;
}

/** The step `said` makes when `event` says the script of its key has finished. */
export function endAtScriptDone(event: StreamEvent, said: Said): ScriptStep | undefined {
  return event.type === "scriptDone" && event.commandId === said.commandId ? { ...said, done: event } : undefined;
}
