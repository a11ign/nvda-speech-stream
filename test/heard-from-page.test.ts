import { afterEach, beforeEach, describe, expect, it, rs } from "@rstest/core";
import { heardFromPage, loadedOrBroughtForward, pageThereAt, upTo } from "./heard-from-page.mjs";

const focus = (seq: number, name: string | null) => ({ seq, type: "event", name: "gainFocus", source: { name } });

describe("heardFromPage", () => {
  it("hears an event that names the page, or its buffer", () => {
    expect(heardFromPage([focus(5, "Smoke page - Microsoft Edge")], 4, "Smoke page")).toBe(true);
    expect(heardFromPage([{ seq: 5, type: "buffer", state: "loading" }], 4, "Smoke page")).toBe(true);
  });

  it("does not hear another window, a buffer that went away or what came before", () => {
    const seen = [focus(3, "Smoke page"), focus(5, "Default"), focus(6, null), { seq: 7, type: "buffer", state: "none" }];
    expect(heardFromPage(seen, 4, "Smoke page")).toBe(false);
  });
});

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
    const waited = loadedOrBroughtForward(loaded, { heard: () => heard, bringForward, limitMs: 10 });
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
