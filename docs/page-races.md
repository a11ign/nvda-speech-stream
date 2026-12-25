# A11-973: our NVDA's document, and two keys that outran the page

Design first, then the result, then the causes as step 1 rebuilt them.

## Fixed before the first capture

This section was committed before any capture of this run and is not edited afterwards. The pages, their `served` hashes,
their boxes and the recordings are in `measure/results/page_races_design.json`.

- **Pages:** 18102, 18104, 18164 and the guard 18106. No other.
- **Counts:** 8 of each backend a page, 4 and 4 on each of two boxes, alternating, one capture a job. 64 captures.
- **Versions:** `@a11ign/screenreader-worker` 0.30.15 on trial for both backends. Ours is step 1's build (run 51856297007,
  `measure/results/page_races_build.json`). guidepup is captured again.
- **Body:** A11-969's. Hashes checked before and after; a page whose hash changed is not judged.
- **Boxes:** 6 to 13, shown ready by `fleet:status`. 2 to 5 stay off.
- **Rule:** `docs/twenty-pages.md`, "One page" and "Void and failed captures", unchanged. A page that fails is **not**
  captured again: these are already the 8. `measure/page_races/judge.py` uses `together.py`'s judge, tables and test with two
  boxes a page. The figures over all four are reported and decide nothing about the switch.
- **Recordings, never compared:** up to 6 captures of ours on 18164 (boxes 6 and 7), to hear what NVDA answers when asked
  again. No more are wanted once one has met the state.
- **What counts as gone:**

| difference | gone when |
|---|---|
| no buffer | every capture of ours has a ready buffer when `bufferQuiet` ends, or a `documentFocus` mark or fault that says why not |
| 18102 | "Skip to main content" and the document's own name are the next focus in 0 of 8 of ours, and in every capture the new document was ready before Tab was sent |
| 18104 | "Front page carousel" is in 0 of 8 of ours, and in every capture no focus caused by Escape lands after Control+Home was sent |

- **Not claimed:** that the pages match.
- **Stop rule:** 2 hours on the boxes, from the trial deploy to the last smoke capture. Nothing is submitted that cannot end
  25 minutes before that (7 minutes a capture for guidepup, 5 for ours). If time is short the guard's captures are dropped
  first, then the last pairs of 18102, and named.

## The three causes

| difference | cause | what the rows show |
|---|---|---|
| no buffer | NVDA's focus stayed on a part of Edge's window that is not the page. The worker noticed, and read on. | 3 of 98 skipped the refresh for want of a document (`146158` on 18107, `0eba1c` and `2823c3` on 18164). The last two ended the wait with `buffer: none` although `documentReady` said `ok`, and NVDA first spoke a document in the steps of keys sent 68.8 s and 24.0 s after the first. |
| 18102 | Our Tab reached NVDA before the reloaded page did. | In 2 of 9 NVDA ran the Tab before it had spoken the new document (`04d021`, `2bce09`). Both gave the value guidepup never gave, the skip link. 6 gave guidepup's value. |
| 18104 | Our Control+Home reached NVDA before the page had answered our Escape by moving the focus. | In 5 of 10 NVDA ran that focus before the Control+Home, and all 5 gave guidepup's heading. In the other 5 it ran it after, and all 5 gave the value guidepup never gave. All 60 focuses on a landmark followed an Escape of ours, 89 to 264 ms after it. |

One capture of 18102 (`35f4eb`) had the new document before the Tab and still gave another value, the document itself. That it read the
focus before the page had moved it is likely, not proven.

## Where the plan was wrong

The plan's tables said what separates good from bad is whether the document or the focus came before the Tab or the Control+Home was
**sent**. It is whether it came before NVDA **ran** that key.

- **18102.** In 4 of the good captures NVDA spoke the new document after the Tab had been sent (`documentMsAfterEnter` above
  `tabSentMsAfterEnter`), and before it ran it: the key waited in NVDA's queue.
- **18104.** In all 10 captures the focus came after the Control+Home had been sent. In the 5 good ones NVDA still ran it first.

The fixes do not change: a key sent after NVDA has the document, or has run the focus, cannot be run before either.

## What is proven and what is likely

- **Proven:** the order above, on these captures, and that the last focus at the start of a capture with no document is not the page.
- **Likely:** that Edge sent no focus event for the document at NVDA's start, or NVDA dropped it. The captures hold no refused event
  and no second question, so which of the two it was, and what NVDA gets when it asks again, is not known yet. `focusRetaken` records
  the answer from now on.
- **Likely:** that the page's own script moves the focus on Escape on 18104.
