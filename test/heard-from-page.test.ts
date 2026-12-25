import { afterEach, beforeEach, describe, expect, it, rs } from "@rstest/core";
import { heardFromPage, loadedOrBroughtForward } from "./heard-from-page.mjs";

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
