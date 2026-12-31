/** The accessibility trees of a tab's page and frames. `send` calls a DevTools method on that tab's session. */

/** One tree for each frame `send` reaches, the page first; a frame whose tree cannot be read has `null` lines and the error. */
export async function readTrees(send) {
  const { frameTree } = await send("Page.getFrameTree");
  const trees = [];
  for (const frame of framesOf(frameTree)) trees.push(await readTree(send, frame));
  return trees;
}

/** The frame of `tree` and every frame inside it. */
function framesOf(tree) {
  return [tree.frame, ...(tree.childFrames ?? []).flatMap(framesOf)];
}

/** The tree of one `frame`, asked for through `send`. */
async function readTree(send, frame) {
  try {
    const { nodes } = await send("Accessibility.getFullAXTree", { frameId: frame.id });
    return { frame, lines: said(nodes) };
  } catch (error) {
    return { frame, lines: null, error: error.message };
  }
}

/** What a tree says: the role, name and value of each of its `nodes` that is not ignored. The root alone says nothing. */
function said(nodes) {
  return nodes
    .filter((node) => !node.ignored && !["RootWebArea", "none", "generic", "InlineTextBox"].includes(node.role?.value))
    .map((node) => `${node.role?.value}|${node.name?.value ?? ""}|${node.value?.value ?? ""}`);
}
