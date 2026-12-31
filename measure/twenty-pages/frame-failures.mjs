/** Which frames of a loaded tab lost files of their own. `send` calls a DevTools method on that tab's session. */

/**
 * What is wrong with each frame below the page, from its `trees` and the files that `failed`, asking the tab through
 * `send`. A frame's own files are those with its id: its document request carries it, as do the files its document asks
 * for.
 */
export async function frameFailures(send, trees, failed) {
  const broken = [];
  for (const tree of trees.slice(1)) {
    const failure = await frameFailure(send, tree, failed);
    if (failure) broken.push(failure);
  }
  return broken;
}

/** The report on the frame of `tree`, or `null` when it loaded and none of the `failed` files is its own; `send` asks the tab. */
async function frameFailure(send, tree, failed) {
  const { frame, lines, error } = tree;
  const missing = failed.filter((f) => f.frameId === frame.id || f.url === frame.unreachableUrl);
  if (!frame.unreachableUrl && missing.length === 0) return null;
  const isEmpty = !lines?.length;
  const isOnlyError = !isEmpty && lines.length <= 8 && /404|not found|error|can.t be reached|refused/i.test(lines.join(" "));
  return { url: frame.url, visible: await visible(send, frame.id), empty: isEmpty, onlyError: isOnlyError, error, lines: lines?.slice(0, 8), missing: missing.slice(0, 8) };
}

/** Whether the frame `frameId` is drawn, asked through `send`. One with no box is not rendered: asking for its box fails. */
async function visible(send, frameId) {
  try {
    return await isDrawn(send, frameId);
  } catch {
    return false;
  }
}

/** Asks through `send` whether the element that holds the frame `frameId` is over a pixel each way and styled visible. */
async function isDrawn(send, frameId) {
  const { backendNodeId } = await send("DOM.getFrameOwner", { frameId });
  const { model } = await send("DOM.getBoxModel", { backendNodeId });
  const visibility = await computedVisibility(send, backendNodeId);
  return model.width > 1 && model.height > 1 && visibility === "visible";
}

/** The computed `visibility` of the node `backendNodeId`, read through `send`. */
async function computedVisibility(send, backendNodeId) {
  const { object } = await send("DOM.resolveNode", { backendNodeId });
  const { result } = await send("Runtime.callFunctionOn", {
    objectId: object.objectId,
    functionDeclaration: "function () { return getComputedStyle(this).visibility; }", returnByValue: true,
  });
  return result.value;
}
