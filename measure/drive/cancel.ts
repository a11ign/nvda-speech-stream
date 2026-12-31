import type { StreamEvent } from "../../client/protocol.types.ts";
import type { CancelClient, CancelEnvironment, CancelTrial, CancelWay, KeyPress, StartLongReadResult, TrialId } from "./cancel.types.ts";

export const CANCEL_WAYS: readonly CancelWay[] = ["client", "sendinput", "none"];
export const MAX_TRIALS = 10;
export const AGREE_AFTER = 5;
export const WATCH_MS = 3000;

/** Up to `MAX_TRIALS` of each way for one `key`, in turn against `environment`, stopping early once `agreed`. */
export async function cancelSeries(environment: CancelEnvironment, key: string): Promise<CancelTrial[]> {
  const trials: CancelTrial[] = [];
  for (let n = 1; n <= MAX_TRIALS && !agreed(trials); n++) {
    for (const way of CANCEL_WAYS) trials.push(await cancelTrial(environment, { way, key, trial: n }));
  }
  return trials;
}

/** True when the last `AGREE_AFTER` of `trials` for every way gave the same answer: nothing more to learn from this key. */
export function agreed(trials: CancelTrial[]): boolean {
  return CANCEL_WAYS.every((way) => {
    const mine = trials.filter((t) => t.way === way && !t.note).slice(-AGREE_AFTER);
    return mine.length >= AGREE_AFTER && mine.every((t) => t.cancelled === mine[0]?.cancelled && t.beforeNewSpeech === mine[0]?.beforeNewSpeech);
  });
}

/** One trial, `id`, against `environment`: start a long read, press (or not) while it is still speaking, watch, then silence it. */
export async function cancelTrial(environment: CancelEnvironment, id: TrialId): Promise<CancelTrial> {
  const long = await startLongRead(environment);
  const seen = await watchPress(environment, id);
  const result: CancelTrial = { way: id.way, key: id.key, trial: id.trial, ...readWindow(seen, id.way) };
  if (!long.speaking) result.note = "the long read was not speaking when the key was pressed";
  await silence(environment.client, long);
  environment.log.write("cancelTrial", { ...result });
  return result;
}

/**
 * What the watch window saw, as the three numbers the trial reports. Pure, so the tests can feed it a list of events.
 * @param events everything the add-on sent during the window
 * @param way how the key was pressed: `none` has no gesture to measure from
 */
export function readWindow(events: StreamEvent[], way: CancelWay): Pick<CancelTrial, "cancelled" | "cancelMs" | "beforeNewSpeech"> {
  const gesture = way === "none" ? undefined : events.find((event) => event.type === "gesture" && !event.isModifier);
  const cancel = events.find((event) => event.type === "cancel" && (!gesture || event.seq > gesture.seq));
  if (!cancel) return { cancelled: false, cancelMs: null, beforeNewSpeech: null };
  const speech = gesture ? events.find((event) => event.type === "speech" && event.seq > gesture.seq) : undefined;
  return {
    cancelled: true,
    cancelMs: gesture ? Math.round((cancel.t - gesture.t) * 10) / 10 : null,
    beforeNewSpeech: speech ? cancel.seq < speech.seq : null,
  };
}

async function startLongRead(environment: CancelEnvironment): Promise<StartLongReadResult> {
  let utterances = 0;
  const stop = environment.client.onEvent((event) => {
    if (event.type === "speech") utterances += 1;
  });
  const done = ignoreFailure(environment.client.press(environment.longKey ?? "NVDA+downArrow", { settleMs: 500 }));
  const started = environment.now();
  while (utterances < 2 && environment.now() - started < 5000) await environment.sleep(20);
  stop();
  return { done, speaking: utterances >= 2 };
}

/** Everything the add-on of `environment` sends from the key `press` until the watch window ends. */
async function watchPress(environment: CancelEnvironment, press: KeyPress): Promise<StreamEvent[]> {
  const seen: StreamEvent[] = [];
  const stop = environment.client.onEvent((event) => {
    seen.push(event);
  });
  try {
    await pressAndWait(environment, press);
    return seen;
  } finally {
    stop();
  }
}

async function pressAndWait(environment: CancelEnvironment, { way, key }: KeyPress): Promise<void> {
  if (way === "client") environment.client.sendKey(key);
  else if (way === "sendinput") await environment.helper.sendKey(key);
  await environment.sleep(environment.watchMs ?? WATCH_MS);
}

/** NVDA cancels speech on Control, sent by `client`: this ends the `long` read the "none" way left running. */
async function silence(client: CancelClient, long: StartLongReadResult): Promise<void> {
  client.sendKey("control");
  await long.done;
  await ignoreFailure(client.waitUntilIdle(10_000));
}

async function ignoreFailure(pending: Promise<unknown>): Promise<void> {
  try {
    await pending;
  } catch {
    // The long read and the quiet wait only tidy up around a trial: how they end is not part of its result.
  }
}
