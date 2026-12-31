/**
 * Waits for `loaded`, and calls `bringForward` once if `there` is still false `limitMs` in. On a hosted runner a page's window
 * can be in front while NVDA is told nothing about it (A11-964: seen with main's add-on too, so it is not the add-on's).
 * @param loaded the wait for the page
 * @param options what to do if the page is slow
 * @param options.there says whether the page has been heard of
 * @param options.bringForward what is done if it has not
 * @param options.limitMs how long before it is asked
 */
export async function loadedOrBroughtForward(loaded, { there, bringForward, limitMs }) {
  const timer = setTimeout(() => {
    if (!there()) bringForward();
  }, limitMs);
  try {
    return await loaded;
  } finally {
    clearTimeout(timer);
  }
}

/**
 * The `seq` at which the page titled `title` was there, else null: a web document of that name has been in an event since
 * `afterSeq`, and the newest `buffer` since then is `ready`, in either order (A11-1075). A `ready` alone can be a nameless
 * document NVDA still holds, and the event alone can come before the buffer has loaded.
 * @param seen the events to look through
 * @param afterSeq the `seq` past which they count
 * @param title how the page's document name starts
 */
export function pageThereAt(seen, afterSeq, title) {
  const since = seen.filter((event) => event.seq > afterSeq);
  const named = since.find((event) => event.type === "event" && event.source?.role === "DOCUMENT" && !!event.source.name?.startsWith(title));
  const buffer = since.findLast((event) => event.type === "buffer");
  return named && buffer?.state === "ready" ? Math.max(named.seq, buffer.seq) : null;
}

/**
 * `seen` with the event a wait is asked about: the client asks its waits before it tells the listener that fills `seen`.
 * @param seen every event heard so far
 * @param event the event the wait is asked about
 */
export const upTo = (seen, event) => (event.seq > (seen.at(-1)?.seq ?? 0) ? [...seen, event] : seen);
