/** Whether NVDA has heard anything from the page titled `title` since `afterSeq`: an event that names it, or its buffer. */
export function heardFromPage(seen, afterSeq, title) {
  return seen.some(
    (event) =>
      event.seq > afterSeq &&
      ((event.type === "event" && !!event.source?.name?.startsWith(title)) || (event.type === "buffer" && event.state !== "none")),
  );
}

/**
 * Waits for `loaded`, and calls `bringForward` once if `heard` is still false `limitMs` in. On a hosted runner a page's window
 * can be in front while NVDA is told nothing about it (A11-964: seen with main's add-on too, so it is not the add-on's).
 */
export async function loadedOrBroughtForward(loaded, { heard, bringForward, limitMs }) {
  const timer = setTimeout(() => {
    if (!heard()) bringForward();
  }, limitMs);
  try {
    return await loaded;
  } finally {
    clearTimeout(timer);
  }
}
