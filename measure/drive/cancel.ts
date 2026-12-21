import type { StreamEvent } from "../../client/protocol.ts";
import type { Helper } from "./helper.ts";
import type { JsonlLog } from "./log.ts";
import type { DriveClient } from "./run.ts";

export type CancelWay = "client" | "sendinput" | "none";
export const CANCEL_WAYS: readonly CancelWay[] = ["client", "sendinput", "none"];
export const MAX_TRIALS = 10;
export const AGREE_AFTER = 5;
export const WATCH_MS = 3000;

export interface CancelClient extends DriveClient {
  sendKey(key: string): number;
}

export interface CancelEnv {
  client: CancelClient;
  helper: Helper;
  log: JsonlLog;
  sleep: (ms: number) => Promise<void>;
  now: () => number;
  /** The long read: `NVDA+downArrow` (say all). */
  longKey?: string;
  watchMs?: number;
}

export interface CancelTrial {
  way: CancelWay;
  key: string;
  trial: number;
  /** A `cancel` event came after the key. */
  cancelled: boolean;
  /** The add-on's milliseconds from the key's `gesture` to the `cancel`. */
  cancelMs: number | null;
  /** The `cancel` came before any speech the key caused. Null when nothing was cancelled or nothing was said. */
  beforeNewSpeech: boolean | null;
  note?: string;
}

/** What the watch window saw, as the three numbers the trial reports. Pure, so the tests can feed it a list of events. */
export function readWindow(events: StreamEvent[], way: CancelWay): Pick<CancelTrial, "cancelled" | "cancelMs" | "beforeNewSpeech"> {
  const gesture = way === "none" ? undefined : events.find((e) => e.type === "gesture" && !e.isModifier);
  const cancel = events.find((e) => e.type === "cancel" && (!gesture || e.seq > gesture.seq));
  if (!cancel) return { cancelled: false, cancelMs: null, beforeNewSpeech: null };
  const speech = gesture ? events.find((e) => e.type === "speech" && e.seq > gesture.seq) : undefined;
  return {
    cancelled: true,
    cancelMs: gesture ? Math.round((cancel.t - gesture.t) * 10) / 10 : null,
    beforeNewSpeech: speech ? cancel.seq < speech.seq : null,
  };
}

async function startLongRead(env: CancelEnv): Promise<{ done: Promise<unknown>; speaking: boolean }> {
  let utterances = 0;
  const stop = env.client.onEvent((e) => {
    if (e.type === "speech") utterances += 1;
  });
  const done = env.client.press(env.longKey ?? "NVDA+downArrow", { settleMs: 500 }).catch(() => undefined);
  const started = env.now();
  while (utterances < 2 && env.now() - started < 5000) await env.sleep(20);
  stop();
  return { done, speaking: utterances >= 2 };
}

/** One trial: start a long read, press (or not) while it is still speaking, watch, then silence it. */
export async function cancelTrial(env: CancelEnv, way: CancelWay, key: string, trial: number): Promise<CancelTrial> {
  const long = await startLongRead(env);
  const seen: StreamEvent[] = [];
  const stop = env.client.onEvent((e) => seen.push(e));
  try {
    if (way === "client") env.client.sendKey(key);
    else if (way === "sendinput") await env.helper.sendKey(key);
    await env.sleep(env.watchMs ?? WATCH_MS);
  } finally {
    stop();
  }
  const result: CancelTrial = { way, key, trial, ...readWindow(seen, way) };
  if (!long.speaking) result.note = "the long read was not speaking when the key was pressed";
  env.client.sendKey("control"); // NVDA cancels speech on Control: this ends the read the "none" way left running
  await long.done;
  await env.client.waitUntilIdle(10_000).catch(() => undefined);
  env.log.write("cancelTrial", { ...result });
  return result;
}

/** True when the last `AGREE_AFTER` trials of every way gave the same answer: nothing more to learn from this key. */
export function agreed(trials: CancelTrial[]): boolean {
  return CANCEL_WAYS.every((way) => {
    const mine = trials.filter((t) => t.way === way && !t.note).slice(-AGREE_AFTER);
    return mine.length >= AGREE_AFTER && mine.every((t) => t.cancelled === mine[0]?.cancelled && t.beforeNewSpeech === mine[0]?.beforeNewSpeech);
  });
}

/** Up to `MAX_TRIALS` of each way for one key, in turn, stopping early once `agreed`. */
export async function cancelSeries(env: CancelEnv, key: string): Promise<CancelTrial[]> {
  const trials: CancelTrial[] = [];
  for (let n = 1; n <= MAX_TRIALS && !agreed(trials); n++) {
    for (const way of CANCEL_WAYS) trials.push(await cancelTrial(env, way, key, n));
  }
  return trials;
}
