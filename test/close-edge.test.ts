import { describe, expect, it, rs } from "@rstest/core";

import { closeEdge } from "./close-edge.mjs";

describe("closeEdge", () => {
  it("kills the process tree", () => {
    const run = rs.fn();
    closeEdge({ pid: 7 }, run);
    expect(run).toHaveBeenCalledWith("taskkill", ["/pid", "7", "/t", "/f"], { stdio: "ignore" });
  });

  it("says a failed taskkill and does not throw it", () => {
    const log = rs.spyOn(console, "log").mockImplementation(() => {});
    closeEdge({ pid: 7 }, () => {
      throw new Error("exit 255");
    });
    expect(log).toHaveBeenCalledWith("Edge 7 was not closed cleanly: exit 255");
    log.mockRestore();
  });

  it("does nothing where no Edge was started", () => {
    const run = rs.fn();
    closeEdge(undefined, run);
    expect(run).not.toHaveBeenCalled();
  });
});
