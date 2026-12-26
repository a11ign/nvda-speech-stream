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

## The result

**All three differences are gone by the table above, and our captures took 48.2% less time than guidepup's over the four
pages, above the 40% aim.** This says what the repairs change on 18102, 18104 and in captures without a document. It does not
say the two readers now match: the values that made up most of A11-969's verdict are on pages that move (A11-974), and two of
these four pages still do not match.

The state with no document never came in this run. **That repair is proven by tests, not seen working on a box.**

`measure/results/page_races.json` has every figure. 64 compared captures and 6 recordings, none failed or void.

### The three differences

| difference | then | now | gone |
|---|---|---|---|
| no buffer: captures of ours without one | 3 of 98, 2 of them of 14 on 18164 | 0 of 38 (32 compared, 6 recordings), 0 of 14 on 18164 | yes, but see below |
| 18102: "Skip to main content" or the document's name as the next focus, ours | 3 of 8: 2 the skip link, 1 the document's name (guidepup 0 of 8) | 0 of 8 (guidepup 0 of 8) | yes |
| 18104: "Front page carousel" first after the jump, ours | 3 of 8 (guidepup 0 of 8) | 0 of 8 (guidepup 0 of 8) | yes |

The "then" counts of the last two are A11-969's judged captures.

- **No document. Cause:** NVDA's focus stayed on a part of Edge's window that is not the page, and the worker read on.
  **Proven:** the last focus at the start of each such capture is not the page. **Likely:** Edge sent no focus event for the
  document, or NVDA dropped it. **The captures added nothing:** all 38 of ours had a document before anything was asked, so
  what NVDA answers when asked again is still not known. 0 of 14 on 18164 is weak by itself: at 2 in 14 it happens by chance
  about one time in nine. What holds now is that a capture without a document is asked, retried or named, by the worker's tests.
- **18102. Cause:** our Tab reached NVDA before the reloaded page did. **Proven:** in A11-969's captures the two that gave the
  skip link are the two where NVDA ran the Tab first. **Likely:** the one that gave the document itself read the focus before
  the page had moved it. **The captures added:** all 8 of ours saw the page replaced, waited for the new document to be
  complete (0.51 s on average), and NVDA had spoken it before it ran the Tab. Before, 2 of 9 ran the Tab first.
- **18104. Cause:** our Control+Home reached NVDA before the page had answered our Escape by moving the focus. **Proven:**
  in A11-969 the order of the two separated the carousel from the right heading with no exception. **Likely:** the page's own
  script moves the focus. **The captures added:** in 8 of 8 NVDA ran that focus before the Control+Home (before, 5 of 10), and
  all 48 focuses on a landmark followed an Escape of ours by 105 to 162 ms, well inside the 400 ms.

`causes.py --jobs` on this run's fetched `compare` and `record` folders gives the order counts above.

### What NVDA answered when asked again

The state never came: `documentFocus` says `had one` and `asked: false` in all 38 captures of ours. No answer was recorded.

### The time saved, and what the waits cost

| page | time saved, now | in A11-969 | wait for the new document | Escapes that waited, a capture | time they took, a capture | added by them against A11-969 |
|---|---|---|---|---|---|---|
| 18102 | 50.7% | 53.4% | 0.51 s | 24 | 12.5 s | 10.3 s |
| 18104 | 46.0% | 49.7% | 0.52 s | 24 | 14.3 s | 9.8 s |
| 18164 | 50.4% | 52.9% | not replaced | 23 | 13.4 s | 10.5 s |
| 18106 (guard) | 45.5% | 47.4% | 0.01 s | 15 | 7.8 s | 7.3 s |
| **all four** | **48.2%** | | | | | |

**The Escape wait costs more than planned** (at most about 7 s a capture was expected). The median time from an Escape to the
next key is now 467 to 492 ms, against 20 to 31 ms in A11-969: most Escapes move no focus, so the whole 400 ms passes, and
the step's own ending on top. "Added" is the difference of the sums of Escape-to-next-key times over each run's captures of
ours; it includes the Escapes that did not wait. Our captures' mean time rose less than that (by 3.7 to 10.7 s), as two runs
also differ in other ways.

### The two pages near the line

18170 and 18167 were not captured. **These are estimates, not measurements.** Taking the added cost of one Escape as about
0.44 s (the mean over the four pages) and A11-969's Escape counts and times:

| page | measured in A11-969 | Escapes a capture | estimated now |
|---|---|---|---|
| 18170 | 38.9% | 23 | about 36% |
| 18167 | 41.7% | 18 | about 40%, on the line |

18170 was already under 40% before these waits. The ticket's 40% is over the four pages captured, where it holds.

### What still differs

By `docs/twenty-pages.md`'s rule for one page. A value one side gave once is enough for no match.

- **18102: match.** No field differs by the rule.
- **18104: no match.** Once each, ours only: a "button, collapsed, Search" line (also in the controls and form field lists),
  and "Skip to main content" with "clickable" before it in the transcript. guidepup only: a "blank" line (4 of 8 of guidepup's,
  0 of 8 of ours), and once each the document's own name as the next focus and one form change.
- **18106: match.**
- **18164: no match.** The page types a sentence out while it is read. Ours heard the whole sentence at the jump (4 of 8) or a
  half-typed "helps anima" or "helps animals" (3 of 8), and half-typed words in the transcript; guidepup gave none of those.
  guidepup gave a few single letters and a half word that ours did not. The fields that differ are what the jump announced,
  state and form changes, the transcript, and, by guidepup's values only, the route's control and the heading before it.

Over all four pages none of the three figures reaches 1 in 60 (ours against guidepup less guidepup against itself p 0.11;
values only ours gave 21, p 0.23; only guidepup 11, p 0.62). Three of the pages were picked because they failed, so this
decides nothing about the switch.

### Captures, versions and boxes

- **Captures.** 64 compared (23:45:47Z to 00:26:51Z, 2026-12-25 to 26) and 6 recordings (23:45:13Z to 23:53:38Z). No failed
  capture, no void one, no second try. The six recordings were submitted together; none met the state, so none was cancelled.
- **Versions.** `@a11ign/screenreader-worker` 0.30.15 (worker code `bd11138225ddf75b`), capture protocol 55, guidepup 0.41.1,
  Node v24.20.0, Edge 156.0.4314.42, NVDA 2026.3.2. Our NVDA: run 51856297007 (commit `5165182`), zip sha256
  `366d1317d18315d24ba5b2fe8f4140774ffb9a2dc45a0cf164ac8287cb6d0a2e`, file list
  `9a693d1502cad978c161801557a759b37af1ec1febf37ef7b4f9c8aa362d39ce`, checked here and on the control plane. The pages'
  `served` hashes were the design's before and after. The trial's `a11ign` commit is `0548dbff` (never merged).
- **Job IDs.** Label `A11-973`: recordings `fj-20261225T234511Z-363b05` to `fj-20261225T234519Z-2dcf9f`; compared
  `fj-20261225T234521Z-100045` to `fj-20261225T234702Z-1f4ddd`.
- **Boxes.** 6 to 13; 14 and 16 were not touched, 2 to 5 stayed off. From the trial deploy (23:39Z) to the last smoke capture
  was inside the two hours. Put back: main's worker deployed (code `e0750baae1d7c498`, capture protocol 52), our NVDA removed,
  the drift record re-taken at 00:33:15Z, and `fleet:status` read all ten boxes that answer ready on that code with no trial.
  Then one guidepup smoke capture of 18106 on each of the eight: `fj-20261226T003418Z-0678db`, `003418Z-25a7b3`,
  `003419Z-0a83c5`, `003419Z-2af5d6`, `003420Z-0e84e0`, `003420Z-2ef20a`, `003421Z-17b515`, `003421Z-369a29` (boxes in number
  order). All eight finished on that code, protocol 52, guidepup 0.41.1, with 51 lines read each.

**For the Owner:** nothing is switched by this. guidepup stays the default until a person says so.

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

`causes.py` writes `measure/results/page_races_causes.json` from A11-969's captures: the rows these counts are read from.

## What is proven and what is likely

- **Proven:** the order above, on these captures, and that the last focus at the start of a capture with no document is not the page.
- **Likely:** that Edge sent no focus event for the document at NVDA's start, or NVDA dropped it. The captures hold no refused event
  and no second question, so which of the two it was, and what NVDA gets when it asks again, is not known yet. `focusRetaken` records
  the answer from now on.
- **Likely:** that the page's own script moves the focus on Escape on 18104.
