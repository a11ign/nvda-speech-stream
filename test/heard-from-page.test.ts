import { afterEach, beforeEach, describe, expect, it, rs } from "@rstest/core";

import { modeAfterReload, pageLoaded } from "./edge-page.mjs";
import { loadedOrBroughtForward, pageThereAt, upTo } from "./heard-from-page.mjs";
import type { Ends, Hear, Heard, IsThere, WaitForThere, WaitForThereShape,WithAfterSeq } from "./heard-from-page.types.ts";

const document = (seq: number, name: string | null) => ({ seq, type: "event", name: "focusEntered", source: { role: "DOCUMENT", name } });
const buffer = (seq: number, state: string) => ({ seq, type: "buffer", state });

describe("pageThereAt", () => {
  it("does not take a nameless document's ready buffer for the page (run 51793923976)", () => {
    const retaken = [document(5, null), buffer(6, "ready")];
    expect(pageThereAt(retaken, 4, "Smoke page")).toBeNull();
    expect(pageThereAt([...retaken, document(7, "Smoke page")], 4, "Smoke page")).toBe(7);
  });

  it("takes a buffer that was ready before the page's load event (run 51765242326, main 14)", () => {
    expect(pageThereAt([buffer(5, "ready"), document(6, "Editor page")], 4, "Editor page")).toBe(6);
    expect(pageThereAt([document(5, "Editor page"), buffer(6, "ready")], 4, "Editor page")).toBe(6);
  });

  it("waits while the newest buffer is not ready", () => {
    const seen = [document(5, "Editor page"), buffer(6, "ready"), buffer(7, "loading")];
    expect(pageThereAt(seen, 4, "Editor page")).toBeNull();
    expect(pageThereAt([...seen, buffer(8, "none")], 4, "Editor page")).toBeNull();
  });

  it("does not take a window of that name, another page's document or what came before", () => {
    const window = { seq: 5, type: "event", name: "gainFocus", source: { role: "WINDOW", name: "Smoke page - Microsoft Edge" } };
    expect(pageThereAt([window, document(6, "Editor page"), buffer(7, "ready")], 4, "Smoke page")).toBeNull();
    expect(pageThereAt([document(3, "Smoke page"), buffer(5, "ready")], 4, "Smoke page")).toBeNull();
    expect(pageThereAt([buffer(3, "ready"), document(5, "Smoke page")], 4, "Smoke page")).toBeNull();
  });
});

describe("upTo", () => {
  it("adds the event not yet heard, and no event twice or out of its place", () => {
    const seen = [buffer(5, "loading")];
    expect(upTo(seen, buffer(6, "ready"))).toEqual([...seen, buffer(6, "ready")]);
    expect(upTo(seen, buffer(5, "loading"))).toBe(seen);
    expect(upTo(seen, buffer(2, "ready"))).toBe(seen);
    expect(upTo([], buffer(2, "ready"))).toEqual([buffer(2, "ready")]);
  });
});

const wasHeard = () => true;
const wasNotHeard = () => false;

async function wait(isThere: IsThere, loadsAfterMs: number) {
  const bringForward = rs.fn();
  const loaded = new Promise((resolve) => setTimeout(() => resolve("ready"), loadsAfterMs));
  const waited = loadedOrBroughtForward(loaded, { there: isThere, bringForward, limitMs: 10 });
  await rs.advanceTimersByTimeAsync(100);
  expect(await waited).toBe("ready");
  return bringForward;
}

describe("loadedOrBroughtForward", () => {
  beforeEach(() => void rs.useFakeTimers());
  afterEach(() => void rs.useRealTimers());

  it("brings the window forward once when nothing was heard in time", async () => {
    expect(await wait(wasNotHeard, 50)).toHaveBeenCalledTimes(1);
  });

  it("leaves a window alone that NVDA has heard from", async () => {
    expect(await wait(wasHeard, 50)).not.toHaveBeenCalled();
  });

  it("leaves a window alone that loaded in time", async () => {
    expect(await wait(wasNotHeard, 5)).not.toHaveBeenCalled();
  });
});

const ignore = () => {};

/** Loads a page for which `seen` is there already, and checks how many `times` the window is brought forward. */
async function expectBroughtForward(seen: Heard[], times: number) {
  const bringForward = rs.fn();
  const { client, ends } = waitingClient();
  const loaded = pageLoaded(client, seen, { afterSeq: 4, title: "Smoke page", front: { bringForward, limitMs: 10 } });
  await rs.advanceTimersByTimeAsync(10);
  expect(bringForward).toHaveBeenCalledTimes(times);
  ends(document(7, "Smoke page"));
  await loaded;
}

/** A client whose wait ends when `ends` is called, with the event that is asked about. */
function waitingClient() {
  let ends: Ends = ignore;
  const waitFor = (there: WaitForThere) => new Promise((resolve) => (ends = (event) => void (there(event) && resolve(event))));
  return { client: { waitFor, waitForSettled: async () => {} }, ends: (event: unknown) => ends(event) };
}

describe("pageLoaded", () => {
  beforeEach(() => void rs.useFakeTimers());
  afterEach(() => void rs.useRealTimers());

  it("brings the window forward when NVDA has only a nameless document's buffer, and not once it has the page", async () => {
    for (const [seen, times] of [[[document(5, null), buffer(6, "ready")], 1], [[document(5, "Smoke page"), buffer(6, "ready")], 0]] as const) {
      await expectBroughtForward([...seen], times);
    }
  });
});

/**
 * A client with `seen` behind it, as the real one: a wait is asked about what is past, then about each event `hear` adds.
 * @param seen what the client has had already
 * @param options how the client answers
 * @param options.inDocument whether the focus it finds is in a document
 */
function clientWith(seen: Heard[], { inDocument = true } = {}) {
  const calls: string[] = [];
  let hear: Hear = ignore;
  const client = {
    askForFocus: async () => (calls.push("ask"), { seq: 20, inDocument }),
    waitForSettled: async ({ afterSeq }: WithAfterSeq) => void calls.push(`settled after ${afterSeq}`),
    waitFor: (there: WaitForThereShape, { afterSeq }: WithAfterSeq) => {
      calls.push("wait for the page");
      return new Promise((resolve) => {
        hear = (event) => void (there(event) && resolve(event));
        const past = seen.filter((event) => event.seq > afterSeq);
        for (const event of past) hear(event);
      });
    },
  };
  return { client, calls, hear: (event: Heard) => (seen.push(event), hear(event)) };
}

const modes = (...said: (string | null)[]) => async () => said.shift();
const front = { bringForward: ignore, limitMs: 60_000 };
const oldDocument = () => [document(3, "Editor page"), buffer(4, "ready")];

describe("modeAfterReload", () => {
  it("asks for nothing where the reload left a mode", async () => {
    const seen = oldDocument();
    const { client, calls } = clientWith(seen);
    await expect(modeAfterReload(client, seen, { reloadedAt: 10, title: "Editor page", modeNow: modes("focus"), front })).resolves.toBe("focus");
    expect(calls).toEqual([]);
  });

  it("asks where there is no mode, and waits for a document named since the reload, not the old one", async () => {
    const seen = oldDocument();
    const { client, calls, hear } = clientWith(seen);
    let mode: unknown = "not yet";
    const done = (async () => {
      mode = await modeAfterReload(client, seen, { reloadedAt: 10, title: "Editor page", modeNow: modes(null, "browse"), front });
    })();
    await new Promise((resolve) => setImmediate(resolve));
    expect(mode).toBe("not yet");
    hear(buffer(21, "ready"));
    await new Promise((resolve) => setImmediate(resolve));
    expect(mode).toBe("not yet");
    hear(document(22, "Editor page"));
    await done;
    expect(mode).toBe("browse");
    expect(calls).toEqual(["ask", "settled after 20", "wait for the page", "settled after 22"]);
  });

  it("fails where the focus found is not in a document", async () => {
    const seen = oldDocument();
    const { client } = clientWith(seen, { inDocument: false });
    await expect(modeAfterReload(client, seen, { reloadedAt: 10, title: "Editor page", modeNow: modes(null), front })).rejects.toThrow("not in a web document");
  });
});
