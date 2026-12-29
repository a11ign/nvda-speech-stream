import { afterEach, beforeEach, describe, expect, it, rs } from "@rstest/core";
import { modeAfterReload, pageLoaded } from "./edge-page.mjs";
import { loadedOrBroughtForward, pageThereAt, upTo } from "./heard-from-page.mjs";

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

describe("loadedOrBroughtForward", () => {
  beforeEach(() => void rs.useFakeTimers());
  afterEach(() => void rs.useRealTimers());

  async function wait(heard: boolean, loadsAfterMs: number) {
    const bringForward = rs.fn();
    const loaded = new Promise((resolve) => setTimeout(() => resolve("ready"), loadsAfterMs));
    const waited = loadedOrBroughtForward(loaded, { there: () => heard, bringForward, limitMs: 10 });
    await rs.advanceTimersByTimeAsync(100);
    expect(await waited).toBe("ready");
    return bringForward;
  }

  it("brings the window forward once when nothing was heard in time", async () => {
    expect(await wait(false, 50)).toHaveBeenCalledTimes(1);
  });

  it("leaves a window alone that NVDA has heard from", async () => {
    expect(await wait(true, 50)).not.toHaveBeenCalled();
  });

  it("leaves a window alone that loaded in time", async () => {
    expect(await wait(false, 5)).not.toHaveBeenCalled();
  });
});

describe("pageLoaded", () => {
  beforeEach(() => void rs.useFakeTimers());
  afterEach(() => void rs.useRealTimers());

  /** A client whose wait ends when `ends` is called, with the event that is asked about. */
  function waitingClient() {
    let ends: (event: unknown) => void = () => {};
    const waitFor = (there: (event: unknown) => boolean) => new Promise((resolve) => (ends = (event) => void (there(event) && resolve(event))));
    return { client: { waitFor, waitForSettled: async () => {} }, ends: (event: unknown) => ends(event) };
  }

  it("brings the window forward when NVDA has only a nameless document's buffer, and not once it has the page", async () => {
    for (const [seen, times] of [[[document(5, null), buffer(6, "ready")], 1], [[document(5, "Smoke page"), buffer(6, "ready")], 0]] as const) {
      const bringForward = rs.fn();
      const { client, ends } = waitingClient();
      const loaded = pageLoaded(client, [...seen], 4, "Smoke page", { bringForward, limitMs: 10 });
      await rs.advanceTimersByTimeAsync(10);
      expect(bringForward).toHaveBeenCalledTimes(times);
      ends(document(7, "Smoke page"));
      await loaded;
    }
  });
});

describe("modeAfterReload", () => {
  type Heard = { seq: number };

  /** A client with `seen` behind it, as the real one: a wait is asked about what is past, then about each event `hear` adds. */
  function clientWith(seen: Heard[], inDocument = true) {
    const calls: string[] = [];
    let hear: (event: Heard) => void = () => {};
    const client = {
      askForFocus: async () => (calls.push("ask"), { seq: 20, inDocument }),
      waitForSettled: async ({ afterSeq }: { afterSeq: number }) => void calls.push(`settled after ${afterSeq}`),
      waitFor: (there: (event: Heard) => boolean, { afterSeq }: { afterSeq: number }) => {
        calls.push("wait for the page");
        return new Promise((resolve) => {
          hear = (event) => void (there(event) && resolve(event));
          for (const event of seen.filter((past) => past.seq > afterSeq)) hear(event);
        });
      },
    };
    return { client, calls, hear: (event: Heard) => (seen.push(event), hear(event)) };
  }

  const modes = (...said: (string | null)[]) => async () => said.shift();
  const front = { bringForward: () => {}, limitMs: 60_000 };
  const oldDocument = () => [document(3, "Editor page"), buffer(4, "ready")];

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
    const done = modeAfterReload(client, seen, { reloadedAt: 10, title: "Editor page", modeNow: modes(null, "browse"), front }).then((said) => (mode = said));
    await new Promise((resolve) => setImmediate(resolve));
    expect(mode).toBe("not yet");
    hear(buffer(21, "ready"));
    await new Promise((resolve) => setImmediate(resolve));
    expect(mode).toBe("not yet"); // the old document's name does not count
    hear(document(22, "Editor page"));
    await done;
    expect(mode).toBe("browse");
    expect(calls).toEqual(["ask", "settled after 20", "wait for the page", "settled after 22"]);
  });

  it("fails where the focus found is not in a document", async () => {
    const seen = oldDocument();
    const { client } = clientWith(seen, false);
    await expect(modeAfterReload(client, seen, { reloadedAt: 10, title: "Editor page", modeNow: modes(null), front })).rejects.toThrow("not in a web document");
  });
});
