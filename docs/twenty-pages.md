# Twenty pages: our NVDA against guidepup, and what the switch is decided on (A11-966)

## Fixed before the first capture

This part, down to "The result", was committed before any capture of this run and is not edited by what follows it.
The pages, their `served` hashes and their boxes are in `measure/results/twenty_pages_design.json`.

### The pages

**Pool.** The pages of the primary round (`announcement-emulator`,
`middleware/results/frozen-pages-1920x1080-nvda-2026-3-2/frozen-pages.json`) that the shared page server serves, less the four
already compared (18117, 18135, 18174, 18182): 60 pages. `category` there is the page kind.

**Order.** Every group is taken by the sha256 of the text `A11-966 <port>`, lowest first. Nobody picked a page and no stored
transcript was opened to choose one. `measure/twenty_pages/choose_pages.py` applies the rule.

**One Chromium scan** of the pool, no NVDA (`measure/twenty_pages/scan_pages.mjs`, read 2026-12-25T13:32Z): each page at
1920x1080, its accessibility trees read once a second for 20 s after `load`. All 60 loaded.

| group | pages | a page is in it when |
|---|---|---|
| broken frame | the first 5 | a visible frame has a file answered 404, or did not load, and its accessibility tree is empty or holds only an error |
| moving | the first 5, with 3 named reserves | its accessibility tree changes after the first second, and it is not in the group above |
| the rest | 10 | what is left, chosen kind by kind from the kind with the fewest pages so far (ties: gov, education, commerce, news, app-like) |

Exactly 5 pages met the broken-frame test: 18102, 18155, 18150, 18104 and 18103. The pages that are broken, moving or named
reserves are not drawn into the rest.

**A Chromium change is not proof of a change in NVDA's buffer.** Each moving page therefore gets one capture of ours with the
recording build before any compared capture of it. It counts as moving when the buffer changed between the read's first
`downArrow` and its 50th line. If it did not, the next reserve (18113, 18170, 18122, then the further candidates in the
design file, skipping any already in the rest) takes its place and its box, and is recorded in turn. The rest is not chosen
again. This looks only at buffer changes, never at what was read. If fewer than 4 of the first 8 show a change, the list is
followed until 4 do or it ends, and a list that ends first is reported as a line of the ticket not met.

### The captures

- **4 of each backend a page, all on one box**, one capture a job, alternating. Pages take turns in which backend goes first.
  160 captures.
- **Boxes** 6 to 13: the 8 lowest-numbered of 6 to 16 that `fleet:status` showed `ready`. 14 and 16 are left alone, 15 did not
  answer, 2 to 5 stay off.
- **Versions.** `@a11ign/screenreader-worker` 0.30.12 on trial for both backends, guidepup 0.41.1, our NVDA of run
  51221135139: the seventh comparison's. The recording build (run 51789975068, commit `3b76e11`) is used for recordings only,
  never for a compared capture.
- **Body.** The seventh's: `steps: 50`, `reuseScreenReader: false`, `probeForms: false`, `probeFocus`, `probeNavigation`,
  `probeFocusContext` and `probeFocusReveal` true, `frozenPage: {}`.
- **Page hashes.** Every page's `served` hash in the shared server's `serve.json` is the design file's, checked again after
  the run. A page whose hash changed during the run is not judged.
- **A page that never finished loading.** For every capture of both backends, whether it logged `pageLoadTimedOut` (no `load`
  event in 30 s) is recorded and reported by page and backend, so that such a page is not read as a difference between the two.
  It changes no rule.

### One page

The seventh's rule, unchanged: `measure/repeat_comparison.py`'s. The earlier comparisons hold none of these pages, so no
earlier value licenses anything and none is passed to it.

**One page's no match means** that something differed, and with 4 a side that is often chance. It does not fail the whole by
itself. For each page the report gives the share of the 70 ways to relabel its 8 captures that would also be no match. A share
near 1 means the page would fail whoever read it.

### A page that fails is captured again, once

- New captures, judged alone by the same rule, never pooled with the first.
- **8 a side when at most 6 pages fail** (4 and 4 on each of two boxes). **4 a side when 7 or more fail.** If more than 12
  fail, the 12 with the lowest share are captured again; the others stay no match and are named. A page with an empty place
  counts as share 0, so it is captured again first.
- **Repeated** means: the same field fails for the same reason, with the same value on the same side, and at most 5% of the
  relabellings of the new captures would put it there. Every other second no match is reported as "came back, could be chance",
  with its figure.

### All pages together

`measure/twenty_pages/together.py` relabels whole captures within each page and box, 100,000 times with seed 966, over the
first 160 captures only. Three figures, each summed over the pages:

| figure | what it catches |
|---|---|
| the share of ours-against-guidepup pairs that differ, less guidepup against itself, averaged over the page's varying fields | ours differs more than guidepup does from itself |
| how many values only ours gave | ours says things guidepup never does |
| how many values only guidepup gave | ours misses things |

**Together is a match** when none of the three has p at or below 1 in 60 (5% shared over three), no page's difference is
repeated, and no place is empty or page left unjudged. **Otherwise no match**, naming which part decided it. The number of
no-match pages is printed beside the number expected by chance and decides nothing.

### Void and failed captures

As the per-page rule has it: one second try on the same box, whichever backend made it. A second void or failure leaves the
place empty, and that page is no match. Both are counted for each backend.

### Stop rule

**3 hours of captures**, from the first capture's start to the last one's end, recordings and second captures included.
Nothing is submitted that cannot end by then (7 minutes a capture for guidepup, 4 for ours). The counts are not cut short
because a result looks settled. If time runs out, second captures are dropped from the end of their order (highest share
first), never first captures, and what was dropped is named.

### The "blank" line, and the buffer changes A and B

The broken 18182, served from `announcement-emulator` `c269001` (`served`
`8bef4cd89fe46f163a8e2ab067901e007c1ec3806f24afcba44367f5d75da1d5`), 6 captures of each backend, 3 of each on each of boxes 6
and 7, ours with the recording build. No part of the comparison. guidepup's hold no recording: they give only how often it
read "blank". The question tested: does "blank" appear exactly when change A comes before the cursor leaves the frame? The
answer is that the recordings show why, with the evidence, or that they do not show it.

## Changed after the first capture, before anything was scored

The ticket gained a
[Decision](https://linear.app/a11ign/issue/A11-966/our-nvda-stack-against-guidepup-on-20-pages-broken-and-moving-ones)
(under "Decisions (Owner (Claude, delegated by the chairman), 2026-12-25)", updated 15:24Z) while the captures ran: search for
no more moving pages after the three recordings then running, judge the moving case on every page whose recording shows a
change, with at least 6 captures of each backend, and fill the places left with reserves. No comparison capture had been
read or scored. **The pass rule is unchanged.** `measure/results/twenty_pages_design.json` now holds the changed list.

- **Recorded: 20 candidates.** The 5 moving pages, the 3 reserves, the 6 further candidates of the pool, and, because the
  pool gave only 3, 6 of the 20 other saved pages of the shared server that changed in the same Chromium scan (same order).
  Those 6 showed no change.
- **Moved: 3** (18107, 18153, 18164). The moving group is these three, with **6 captures of each backend**, on one box.
  The ticket asked for at least 4 moving pages; that line is not met, and the moving case rests on few pages.
- **The two places left** are the first two reserves, 18113 and 18170, at 4 of each backend. 18170's recording found no
  buffer when its read started. 18180, 18166, 18121 and 18112 are not among the 20 (18112 had some captures already; they are
  left out).
- A moving page captured again gets at least 6 of each backend. The three figures of all pages together are taken over every
  first capture of the 20, which is now 172.
