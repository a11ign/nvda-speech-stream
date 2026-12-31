import { describe, expect, it } from "@rstest/core";

import { readTheChange } from "./tree-record.mjs";

const line = (text: string) => ({ text, inScript: true });
const announcement = (text: string) => ({ text, inScript: false });

/** A client whose `control+end` reads answer with the utterances of `reads`, one step each, the last step for good. */
function fakeClient(...reads: ReturnType<typeof line>[][]) {
  const pressed: string[] = [];
  const pressScript = async (key: string) => {
    pressed.push(key);
    const read = pressed.filter((each) => each === "control+end").length;
    return { utterances: key === "control+end" ? reads[Math.min(read, reads.length) - 1] : [] };
  };
  return { pressScript, pressed };
}

const noWait = async () => {};

describe("readTheChange", () => {
  it("reads again until the key's own line is the changed one, and takes no announcement for it (run 52664222347)", async () => {
    const client = fakeClient(
      [announcement("After the change."), line("Before the change.")],
      [line("out of list   After the change.")],
    );
    expect(await readTheChange(client, noWait)).toEqual(line("out of list   After the change."));
    expect(client.pressed).toEqual(["f8", "control+end", "control+end"]);
  });

  it("fails when the line never changes, after a bounded number of reads", async () => {
    const client = fakeClient([line("Before the change.")]);
    await expect(readTheChange(client, noWait)).rejects.toThrow(/never read/);
    expect(client.pressed).toHaveLength(6);
  });
});
