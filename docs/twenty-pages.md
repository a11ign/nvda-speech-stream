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

## The result

### In plain words

**The answer: no match.** Over twenty pages, our way of driving NVDA did not read the pages the same way guidepup did, by the
rule fixed before the first capture. 7 pages matched and 13 did not.

**That number alone says little.** With four reads each, about 12 of the 20 pages would be expected to fail even if both
were the same, because many pages change by themselves. What decided the answer is two other things:

- Over all pages together, ours differs from guidepup more than guidepup differs from itself. That is unlikely to be chance.
- On two pages the same difference came back when the page was read again.

Neither side said noticeably more things the other never said than chance would give.

**What differed.** Mostly the moment the page was looked at. Ours is faster, so on a page that changes it sees another moment:

- A headline typed letter by letter: ours reads half words, guidepup the finished page.
- Carousels and rotating headlines: another slide or another phrase.
- Late content: now and then a line, or a word such as “clickable”, is missing or extra.
- One repeated difference of this kind: a rotating phrase that guidepup reads and ours never does.
- The other repeated difference is ours doing something else: when a search box opens on one page, the page has just
  scrolled with ours and not with guidepup. We do not know what scrolls it.
- Once, ours announced a region of the page (“content info”) in front of some list entries. It did not happen again.
- The rest is pages, or guidepup, varying from one read to the next.

These reasons are our reading of the captures. Most are inferred from what was heard, not proven.

**Time saved: about half.** One capture took about 2 minutes 30 with ours and 5 minutes 10 with guidepup (51.7%). Every one of
the 20 pages saved between 39% and 57%.

**Reliability.** No capture failed or was thrown out, NVDA never had to be restarted, and every page finished loading, for
both.

**The missing “blank” line** on the broken page seen before: a part of the page adds a space a few seconds in. If that happens
before the reading has passed that part, “blank” is read; if after, it is not. Ours usually passes first because it is faster.

**What is not known.**

- A difference that shows on one page only. Four reads each would have found the one seen before (15 of 16 against 8 of 16)
  about 6 times in 100.
- Pages longer than 50 lines, and live pages: only saved copies of 50 lines were read.
- How ours does on pages that move. Only 3 of the pages really moved (20 were tried to find them), so this rests on few pages.
  The ticket asked for at least 4.
- Why guidepup usually reads “blank” there. We infer it arrives after the change; nothing records it.
- Whether any change named below would work. None was tried.

**What you are asked.** Whether to switch from guidepup to ours. The evidence does not show that ours reads pages the same.
It does show that ours is about twice as fast and no less reliable in this run, and that much of the difference is what being
faster does on a page that is still changing.

### Figures: all pages together

| figure | observed | chance of this or more if both were the same | decides no match (at 1 in 60 or less) |
|---|---|---|---|
| ours against guidepup, less guidepup against itself | 1.8609 | 0.00731 | **yes** |
| values only ours gave | 109 | 0.2111 | no |
| values only guidepup gave | 41 | 0.82699 | no |

Pages with no match: 13, expected by chance 12.43 (decides nothing). Repeated on a second run: 18104, 18107. Empty places: none.
Judged from 172 first captures; 84 second captures judged alone. Captures ran 14:02:07Z to 16:41:59Z on 2026-12-25, inside the 3 hours.

### Each page

| page | kind | group | first | second | time saved |
|---|---|---|---|---|---|
| 18102 | gov | broken frame | no match | no match | 55.4% |
| 18103 | gov | broken frame | no match | no match | 53.5% |
| 18104 | gov | broken frame | no match | no match (same difference came back: `dialogEvents`) | 51.7% |
| 18106 | education | rest | match | not needed | 49.5% |
| 18107 | education | moving | no match | no match (same difference came back: `transcript`) | 56.2% |
| 18113 | commerce | reserve place | match | not needed | 53.5% |
| 18137/ebooks | education | rest | match | not needed | 57.0% |
| 18142 | commerce | rest | no match | match | 55.2% |
| 18144 | news | rest | match | not needed | 45.2% |
| 18145 | news | rest | match | not needed | 52.3% |
| 18146/newshour | news | rest | no match | match | 50.0% |
| 18150 | app-like | broken frame | no match | no match | 52.5% |
| 18151/search | app-like | rest | no match | no match | 51.8% |
| 18153 | gov | moving | no match | not captured: no time | 55.0% |
| 18155 | gov | broken frame | no match | no match | 52.7% |
| 18163 | education | rest | no match | no match | 52.0% |
| 18164 | education | moving | no match | not captured: no time | 56.4% |
| 18167 | commerce | rest | match | not needed | 39.5% |
| 18170 | commerce | reserve place | no match | not captured: over the cap of 12 | 43.9% |
| 18171 | news | rest | match | not needed | 52.6% |

By group, first captures: broken frame 0 of 5 match (18102, 18155, 18150, 18104, 18103); moving 0 of 3; reserve places 1 of 2;
the rest 6 of 10. 18150's broken frame is one the browser refused to load, not a missing file.

Second captures: 12 were due; 10 pages were captured again (8 no match, 2 match). 18153 and 18164 could not end before the stop
rule and were dropped; 18170 was over the cap of 12. 18107, a moving page, has its 6 of each backend as 3 on each of boxes 9
and 7, not on one box, for the same reason; that was committed before the captures were submitted.

Time saved: overall 51.7% over 86 pairs (guidepup 26731 s, ours 12900 s).

| backend | failed | void | second tries | NVDA restarts | captures that logged `pageLoadTimedOut` |
|---|---|---|---|---|---|
| guidepup | 0 | 0 | 0 | 0 | 0 |
| ours | 0 | 0 | 0 | 0 | 0 |

`pageLoadTimedOut` is false for each of the 256 captures of both stacks, so no difference below comes from a page that never
loaded. The flag of every first capture is in `measure/results/twenty_pages.json` (`starts`).

Ours cut a list short where guidepup did not on 18103 (`formFields`, box 10).

### The “blank” line and the changes A and B

Broken 18182, 6 captures of each backend. guidepup read “blank” in 5, ours in 1.

**“blank” was read exactly when change A came before the key press that leaves the frame: 6 of 6 of ours.**

- **A** is one space inserted at offset 374 inside the frame `data.census.gov Search` (an `iframe`), after the frame's own
  document. No node came or went. It is removed again about a minute later. The frame is hidden until its `onload` shows it;
  whether that is what causes A is not shown.
- **B** is the “back to top” button (`div#pagetop`: an arrow icon and the label “Top”) being shown and hidden by the page's
  scroll handler. It came in all 6, from 3.84 s on, after the reading was past.
- ours reads to line 50 in about 6 to 7 s, guidepup in about 20 s, so guidepup probably reaches the frame after A. guidepup's
  captures hold no recording, so this is inferred.
- Where A never came (`2e089f`) the line was not read; nothing else in the record separates that capture.
- The four earlier recordings, shown beside and not pooled: A came only in the two that read “blank”.

| capture | stack | box | read “blank” | A, seconds | A before the leaving press | B first, seconds | recording cost, ms (snapshot + changes) | read, seconds |
|---|---|---|---|---|---|---|---|---|
| fj-20261225T140207Z-0a7aba | guidepup | 6 | no | no recording | — | — | — | 19.6 |
| fj-20261225T140208Z-2cfbda | own | 6 | no | 2.96 | no | 3.9 | 58 + 333 | 6.4 |
| fj-20261225T140210Z-111023 | guidepup | 6 | yes | no recording | — | — | — | 20.3 |
| fj-20261225T140211Z-345ab2 | own | 6 | no | 2.95 | no | 3.86 | 77 + 398 | 6.3 |
| fj-20261225T140213Z-163483 | guidepup | 6 | yes | no recording | — | — | — | 19.9 |
| fj-20261225T140215Z-0e700e | own | 6 | no | 3.09 | no | 3.84 | 76 + 340 | 6.2 |
| fj-20261225T140216Z-2e089f | own | 7 | no | never came | — | 4.08 | 71 + 422 | 6.8 |
| fj-20261225T140218Z-138ed6 | guidepup | 7 | yes | no recording | — | — | — | 20.7 |
| fj-20261225T140219Z-376365 | own | 7 | no | 3.47 | no | 4.25 | 78 + 413 | 6.9 |
| fj-20261225T140221Z-19565a | guidepup | 7 | yes | no recording | — | — | — | 20.8 |
| fj-20261225T140222Z-3cc85e | own | 7 | yes | 3.49 | yes | 4.5 | 66 + 493 | 6.9 |
| fj-20261225T140224Z-1e1569 | guidepup | 7 | yes | no recording | — | — | — | 20.8 |

### Versions, pages, jobs and boxes

`@a11ign/screenreader-worker` 0.30.12 on trial (code `37e32ccdf48c6c70`) for both backends, guidepup 0.41.1, our NVDA of run
51221135139; recordings with run 51789975068 (commit `3b76e11`). Page server commit `9b632a06`; every `served` hash was
unchanged after the run. Broken 18182: `announcement-emulator` `c269001`, `served` `8bef4cd89fe46f163a8e2ab067901e007c1ec3806f24afcba44367f5d75da1d5`.

| page | `served` | box |
|---|---|---|
| 18102 | `440e5285964a6e24e945f3396dd1156f1f031384dc5b650a48876485d1bfdb37` | 10 |
| 18103 | `e23528356994eb2cda6815eb827020bc654780720c4ebfa76df96f5720da9cbc` | 10 |
| 18104 | `ff9d05f3595c1794d13479b07b84cd9899b59a50efa7509080a506ba7291181f` | 13 |
| 18106 | `c187f6e865aeb94325926acedfea3aa899b8873a26a68e0cd6f1a4a83fd5a58b` | 13 |
| 18107 | `e58f62ded5c2067bfc9ed958174aa9d8bbab5fd74c03ee193056495e7e635113` | 6 |
| 18113 | `381e521c9586a94de0588e65d84847f7b384b8a8f6a88919862c797c58956707` | 9 |
| 18137 | `f8bd03d18da40fc77cd531c315c73bce3ed7942a20e91696e5093721a0c7ec81` | 12 |
| 18142 | `1cda8dbb84ca33dcaea006eafae1ebc9a774b87a26840df2115785d3fce7b2b6` | 7 |
| 18144 | `d4404a77777c1afe6ec4f97edd713095f2ee8a26bc9bf2d503c65e274302906d` | 11 |
| 18145 | `c6db6bea15d7e91709267b0b5e40b3e2260a0e8161e47d2240ca3c7ba4617cc9` | 8 |
| 18146 | `af2fb23ace0a6345e16b9ad96b66cf68ea083c4a46f21c121f38d6ebf35a8425` | 12 |
| 18150 | `d29f43fbdc8c24cad4c0199dc5bcccabd3f035c6d3c433d6c7ed5c165ee8fd6b` | 12 |
| 18151 | `f5408130a4e47b5622b872a73532c3d18970a7a7317679812df0ce1882fb16ca` | 9 |
| 18153 | `0d659f261d180211ed4dca067c1ae8dc060324061962e31ccf9434aae8191e23` | 7 |
| 18155 | `3ee61c49d4fabf889b26f29addac9c5c19e78cc344c036371884e3d1cf32e913` | 11 |
| 18163 | `89ebeba44f00d84276ca2eae471300a3373cd84aa45fa5331c90f9686392b673` | 10 |
| 18164 | `82f909862c6f9bd91589ac6773a1aba41649c008233042e43b8f88a4533ff68f` | 8 |
| 18167 | `d45d7d7befaa0bb1478520ed74f88b2ebc4b76e74dc12bf34d77e55260294504` | 11 |
| 18170 | `5945fcad60cf75ad9e3eb325d959c3f3df4fc29dcdbe98ea6771d321b38c29e4` | 12 |
| 18171 | `5538e64bb328fa5de3d3e24344595267a112f217acf999215de2c41a6e945957` | 13 |

Job IDs of every compared capture are in `measure/results/twenty_pages.json` (`captures`, and each page's `again`); of the
recordings for “blank”, in the table above.

**Read-back.** After the run boxes 6 to 13 were deployed back to the pinned worker and our NVDA was taken off them. `fleet:status`
at 16:49Z: all 10 boxes that answer serve `e0750baae1d7c498` on the manifest and no trial is listed; 2 to 5 are parked and 15
does not answer. One smoke capture with guidepup on each box, no trial: box 6 `fj-20261225T164918Z-22c166`, box 7 `fj-20261225T164919Z-017b21`, box 8 `fj-20261225T164919Z-221976`, box 9 `fj-20261225T164920Z-033c3e`, box 10 `fj-20261225T164920Z-22a652`, box 11 `fj-20261225T164921Z-027ab9`, box 12 `fj-20261225T164921Z-2408f2`, box 13 `fj-20261225T164922Z-04da4d`. All 8 finished on `e0750baae1d7c498`.

### What would change on the boxes at a switch, and how to go back

| | today | at a switch |
|---|---|---|
| which stack a capture uses | the worker's `src/screen-reader-backend.ts` answers “guidepup” when a request names none | that default becomes “own”, in a worker release |
| the worker's pin | 0.30.7 (`deploy-pins.json` in `control`) | at least the release with that default |
| our NVDA on the boxes | on none; `own-nvda.yml` refuses the whole fleet | installed on every box, by the worker role |
| where the build comes from | a workflow artifact of run 51221135139 that expires 2027-03-23 | a kept release file |
| guidepup | installed | stays installed |

To go back: a request that names `"guidepup"` works at once on any box, and moving the worker's pin back restores the default.
Removing our NVDA is `own_nvda_state=absent`.

### What would fix each cause

Nothing here was tried.

- **(b) ours looks at another moment** (18102, 18104, 18142, 18155, 18170, and on moving pages 18107, 18153, 18164). One change:
  before reading, wait until NVDA's buffer has stopped changing, with a ceiling. It can cover late content (18104, 18142, 18155,
  18170). It cannot cover a page that never stops (18107, 18153, and 18164 if its typing repeats): there only reading at
  guidepup's pace would, which gives up the time saved.
- **(a) 18104, the dialog's label.** One change: find what scrolls the page while ours presses keys before the dialog opens, and
  stop it.
- **(a) 18146/newshour, one capture.** The cause is not known, so no fix can be named with evidence. The one change to try:
  after the jump to the end of the page, have NVDA read the current line before the first quick-navigation key.

### For the Owner

Nothing is switched. No default, pin or box was changed beyond the trial, which is removed. The decision is the user's.

### Why each page did not match

† marks a capture that logged `pageLoadTimedOut`.

| cause | pages (fields) |
|---|---|
| (a) ours reads or sends something different | 18104 (`dialogEvents`); 18146/newshour (`interaction.controls`, `structure.formFields`, `structure.graphics`, `structure.headings`, `structure.links`) |
| (b) ours is faster and looks at the page at another moment | 18102 (`interaction.routeChange.nextFocusAfter`, `structure.lists`, `transcript`); 18104 (`interaction.controls`, `interaction.routeChange.headingAfter`, `structure.formFields`, `transcript`); 18107 (`transcript`); 18142 (`transcript`); 18153 (`interaction.controls`, `interaction.focusOrder`, `interaction.routeChange.nextFocusAfter`, `structure.formFields`, `structure.headings`, `structure.links`, `structure.lists`, `transcript`); 18155 (`transcript`); 18164 (`interaction.formChanges`, `interaction.routeChange.announced`, `interaction.routeChange.headingBefore`, `interaction.stateChanges`, `transcript`); 18170 (`interaction.controls`, `structure.formFields`, `structure.landmarks`) |
| (c) the page or guidepup varies | 18102 (`structure.headings`, `structure.landmarks`, `structure.links`); 18103 (`interaction.routeChange.nextFocusAfter`); 18104 (`interaction.formChanges`, `interaction.routeChange.announced`, `interaction.routeChange.nextFocusAfter`); 18107 (`interaction.focusContext.control`, `interaction.focusOrder`, `interaction.formChanges`, `interaction.routeChange.announced`, `structure.headings`, `structure.landmarks`, `structure.links`, `structure.lists`); 18150 (`interaction.formChanges`, `interaction.routeChange.announced`, `transcript`); 18151/search (`interaction.formChanges`, `interaction.routeChange.announced`); 18153 (`interaction.stateChanges`); 18155 (`interaction.formChanges`); 18163 (`interaction.formChanges`, `interaction.routeChange.announced`, `interaction.routeChange.nextFocusAfter`); 18170 (`interaction.focusOrder`, `structure.graphics`, `structure.links`, `structure.lists`, `transcript`) |

#### 18102

**`interaction.routeChange.nextFocusAfter`**: cause (b). One capture of ours, in the second set only, landed on the skip link with “off screen” added. Which moment it caught is inferred, not recorded.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 4 | 4 | 3 | “REPORTS and TESTIMONIES, button, focused, collapsed” |
| V1 | 0 | 0 | 0 | 1 | “Skip to main content, link, focused, linked, off screen, same page” |

1st set, each capture in order: gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

2nd set, each capture in order: gp V0, ours V1, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`structure.headings`**: cause (c). guidepup differs from itself: the home-page carousel has turned to another slide in some of its captures. In the first set ours was the same every time.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 2 | 4 | “["Footer menu, navigation landmark, Footer menu, heading, level 2", "R…” (2233 characters) |
| V1 | 1 | 0 | 1 | 0 | + “clickable, 2 slash 3, grouping, Serving Congress and the Nation, headi…” (81 characters); + “1 slash 3, grouping, $62.5 Billion in Financial Benefits in Fiscal Yea…” (94 characters); − “clickable, 1 slash 3, grouping, $62.5 Billion in Financial Benefits in…” (105 characters); − “2 slash 3, grouping, Serving Congress and the Nation, heading, level 2” |
| V2 | 0 | 0 | 1 | 0 | + “1 slash 3, grouping, $62.5 Billion in Financial Benefits in Fiscal Yea…” (94 characters); − “clickable, 1 slash 3, grouping, $62.5 Billion in Financial Benefits in…” (105 characters); − “2 slash 3, grouping, Serving Congress and the Nation, heading, level 2” |

1st set, each capture in order: gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V2, ours V0. guidepup differs from itself: **yes**.

**`structure.landmarks`**: cause (c). guidepup differs from itself: the home-page carousel has turned to another slide in some of its captures. In the first set ours was the same every time.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 4 | 4 | “["banner landmark, navigation landmark, Search component, region, sear…” (404 characters) |
| V1 | 1 | 0 | 0 | 0 | + “banner landmark, navigation landmark, Search component, region, search…” (123 characters); + “section, Enter Your Email Address, edit, Enter Your Email Address, , S…” (78 characters); − “banner landmark, navigation landmark, Search component, region, search…” (113 characters); − “section, Enter Your Email Address, edit, Enter Your Email Address” |

1st set, each capture in order: gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`structure.links`**: cause (c). guidepup differs from itself: the home-page carousel has turned to another slide in some of its captures. In the first set ours was the same every time.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 3 | 4 | “["Footer menu, navigation landmark, list, with 3 items, list, with 4 i…” (5797 characters) |
| V1 | 1 | 0 | 0 | 0 | + “1 slash 3, grouping, READ MORE, link” |
| V2 | 0 | 0 | 1 | 0 | − “2 slash 3, grouping, READ MORE, link”; − “3 slash 3, grouping, READ MORE, link” |

1st set, each capture in order: gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: gp V0, ours V0, gp V2, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

**`structure.lists`**: cause (b). Ours once a set reads slide 1 as current where every other capture has slide 2 current: the carousel had not turned yet. Inferred from ours finishing its read in under half guidepup's time.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 4 | 3 | “["banner landmark, navigation landmark, list, with 5 items, REPORTS an…” (426 characters) |
| V1 | 0 | 1 | 0 | 1 | + “clickable, list, clickable, with 3 items, current, 1, 2, 3”; − “clickable, list, clickable, with 3 items, 1, current, 2, 3” |

1st set, each capture in order: gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

2nd set, each capture in order: gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`transcript`**: cause (b). The value only ours gave is the carousel one of `structure.lists` (slide 1 still current). The values only guidepup gave are its own variation (cause c): it differs from itself in both sets.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 3 | 3 | 3 | “["same page, link, Skip to main content", "banner landmark, same page,…” (2530 characters) |
| V1 | 1 | 0 | 0 | 0 | + “clickable, same page, link, Skip to main content”; + “out of list, Search component, region, search landmark, Search, edit, …” (115 characters); + 1 more; − “same page, link, Skip to main content”; − “out of list, Search component, region, search landmark, Search, edit, …” (88 characters); − 1 more |
| V2 | 0 | 0 | 1 | 0 | + “clickable, same page, link, Skip to main content”; − “same page, link, Skip to main content” |
| V3 | 0 | 1 | 0 | 1 | + “list, clickable, with 3 items, current, 1, 2, 3”; − “list, clickable, with 3 items, 1, current, 2, 3” |

1st set, each capture in order: gp V0, ours V0, gp V1, ours V3, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: gp V0, ours V0, gp V0, ours V3, gp V0, ours V0, gp V2, ours V0. guidepup differs from itself: **yes**.


#### 18103

**`interaction.routeChange.nextFocusAfter`**: cause (c). guidepup differs from itself in both sets: focus after the in-page route change lands on “Home”, “Shop” or “Labs and Major Programs”.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 2 | 0 | 2 | 1 | “Home, link, focused, visited, linked, same page, National Institute of…” (95 characters) |
| V1 | 1 | 0 | 2 | 0 | “Shop, link, focused, linked” |
| V2 | 1 | 4 | 0 | 2 | “Labs and Major Programs, button, focused, collapsed” |
| V3 | 0 | 0 | 0 | 1 | “Loading complete” |

1st set, each capture in order: gp V0, ours V2, gp V1, ours V2, gp V2, ours V2, gp V0, ours V2. guidepup differs from itself: **yes**.

2nd set, each capture in order: gp V0, ours V3, gp V0, ours V2, gp V1, ours V0, gp V1, ours V2. guidepup differs from itself: **yes**.


#### 18104

**`dialogEvents`**: cause (a). All 8 captures of ours label the dialog's opening “scroll” and all 8 of guidepup's “timer”. The label means a scroll came at most 250 ms before the dialog opened, or nothing did: with ours the page scrolled then. What scrolled it is not recorded.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 0 | 4 | 0 | “[{"event": "dialogOpened", "focusMovedIn": true, "modal": true, "name"…” (266 characters) |
| V1 | 0 | 4 | 0 | 4 | + “{"event": "dialogOpened", "focusMovedIn": true, "modal": true, "name":…” (133 characters); − “{"event": "dialogOpened", "focusMovedIn": true, "modal": true, "name":…” (132 characters) |

1st set, each capture in order: ours V1, gp V0, ours V1, gp V0, ours V1, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V1, gp V0, ours V1, gp V0, ours V1, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

**`interaction.controls`**: cause (b). One capture of ours in the first set lacks “clickable” on the Search button, which the other 7 of ours and all of guidepup's have. Inferred: it was read before the page's script had attached its click handler.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 4 | 4 | “["main landmark, section, Subscribe, button", "Email required star, ed…” (728 characters) |
| V1 | 0 | 1 | 0 | 0 | + “banner landmark, navigation landmark, Search, button, collapsed”; − “banner landmark, navigation landmark, clickable, Search, button, colla…” (74 characters) |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`interaction.formChanges`**: cause (c). guidepup gives the odd value itself (an empty announcement, or the document's name), and differs between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 4 | 3 | “[{"after": "Loading page", "baselineQuiet": true, "control": "banner l…” (133 characters) |
| V1 | 1 | 0 | 0 | 1 | + “{"after": "", "baselineQuiet": true, "control": "banner landmark, Home…” (119 characters); − “{"after": "Loading page", "baselineQuiet": true, "control": "banner la…” (131 characters) |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V1, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`interaction.routeChange.announced`**: cause (c). guidepup gives the odd value itself (an empty announcement, or the document's name), and differs between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 4 | 3 | “Loading page” |
| V1 | 1 | 0 | 0 | 1 | “” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V1, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`interaction.routeChange.headingAfter`**: cause (b). Ours hears the carousel heading after the route change in 5 of 8 and guidepup's value in 3 of 8, so the same code gives both: it depends on the moment. guidepup is the same all 8 times.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 1 | 4 | 2 | “main landmark, Powering today, Transforming tomorrow., heading, level …” (71 characters) |
| V1 | 0 | 3 | 0 | 2 | “Front page carousel, carousel, Front page carousel, heading, level 2” |

1st set, each capture in order: ours V1, gp V0, ours V1, gp V0, ours V1, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V1, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`interaction.routeChange.nextFocusAfter`**: cause (c). guidepup gives the odd value itself (an empty announcement, or the document's name), and differs between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 4 | 4 | “Policy and Priorities, button, focused, collapsed” |
| V1 | 1 | 0 | 0 | 0 | “Department of Energy, document, focused, read only” |

1st set, each capture in order: ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`structure.formFields`**: cause (b). One capture of ours in the first set lacks “clickable” on the Search button, which the other 7 of ours and all of guidepup's have. Inferred: it was read before the page's script had attached its click handler.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 4 | 4 | “["main landmark, section, Subscribe, button", "Email required star, ed…” (728 characters) |
| V1 | 0 | 1 | 0 | 0 | + “banner landmark, navigation landmark, Search, button, collapsed”; − “banner landmark, navigation landmark, clickable, Search, button, colla…” (74 characters) |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`transcript`**: cause (b). The value only ours gave is one capture without “clickable” on the Search button (read before the script attached, inferred). The value only guidepup gave, a “blank” line, is its own variation: 1 of 4 in each set.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 3 | 3 | 4 | “["same page, link, Skip to main content", "Official website of the Uni…” (2633 characters) |
| V1 | 1 | 0 | 1 | 0 | + “blank” |
| V2 | 0 | 1 | 0 | 0 | + “clickable, same page, link, Skip to main content”; + “button, collapsed, Search”; − “same page, link, Skip to main content”; − “clickable, button, collapsed, Search” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V1, ours V2, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.


#### 18107

**`interaction.focusContext.control`**: cause (c). The page rotates a headline through “research plus innovation”, “stories of impact” and two more. guidepup differs from itself on it between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 5 | 6 | 5 | 6 | “Canvas, link, focused, linked” |
| V1 | 1 | 0 | 1 | 0 | “research plus innovation.” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

**`interaction.focusOrder`**: cause (c). The page rotates a headline through “research plus innovation”, “stories of impact” and two more. guidepup differs from itself on it between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 0 | 3 | 3 | “["STUDENTS, link, focused, linked", "FACULTY and STAFF, link, focused,…” (6760 characters) |
| V1 | 2 | 0 | 1 | 0 | + “stories of impact., section, focused”; − “research plus innovation., section, focused” |
| V2 | 1 | 5 | 1 | 2 | + “campus plus university news., section, focused”; − “research plus innovation., section, focused” |
| V3 | 0 | 0 | 1 | 0 | + “arts plus culture., section, focused”; − “research plus innovation., section, focused” |
| V4 | 0 | 1 | 0 | 0 | + “arts plus culture.”; + “campus plus university news., section, focused”; − “Campus Experience, link, focused, linked”; − “research plus innovation., section, focused” |
| V5 | 0 | 0 | 0 | 1 | + “research plus innovation.”; + “stories of impact., section, focused”; − “Campus Experience, link, focused, linked”; − “research plus innovation., section, focused” |

1st set, each capture in order: ours V2, gp V1, ours V2, gp V0, ours V2, gp V0, ours V4, gp V1, ours V2, gp V2, ours V2, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V2, gp V0, ours V5, gp V3, ours V0, gp V0, gp V1, ours V2, gp V0, ours V0, gp V2, ours V0. guidepup differs from itself: **yes**.

**`interaction.formChanges`**: cause (c). The page rotates a headline through “research plus innovation”, “stories of impact” and two more. guidepup differs from itself on it between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 5 | 6 | 6 | 6 | “[{"after": "Loading page", "baselineQuiet": true, "control": "banner l…” (168 characters) |
| V1 | 1 | 0 | 0 | 0 | + “{"after": "research plus innovation.", "baselineQuiet": true, "control…” (179 characters); − “{"after": "Loading page", "baselineQuiet": true, "control": "banner la…” (166 characters) |

1st set, each capture in order: ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`interaction.routeChange.announced`**: cause (c). The page rotates a headline through “research plus innovation”, “stories of impact” and two more. guidepup differs from itself on it between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 5 | 6 | 6 | 6 | “Loading page” |
| V1 | 1 | 0 | 0 | 0 | “research plus innovation.” |

1st set, each capture in order: ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`structure.headings`**: cause (c). The page rotates a headline through “research plus innovation”, “stories of impact” and two more. guidepup differs from itself on it between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 5 | 6 | 5 | 6 | “["content info landmark, Northwestern Resources, heading, level 2", "Q…” (3184 characters) |
| V1 | 1 | 0 | 1 | 0 | + “campus plus university news.”; − “News from Northwestern, heading, level 2” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V1, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V1, ours V0, gp V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

**`structure.landmarks`**: cause (c). The page rotates a headline through “research plus innovation”, “stories of impact” and two more. guidepup differs from itself on it between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 6 | 5 | 6 | “["main menu, navigation landmark, list, with 7 items, About, link", "b…” (394 characters) |
| V1 | 2 | 0 | 0 | 0 | + “research plus innovation.”; − “Ask Northwestern, region, Ask Northwestern, button, collapsed” |
| V2 | 1 | 0 | 0 | 0 | + “campus plus university news.”; − “Ask Northwestern, region, Ask Northwestern, button, collapsed” |
| V3 | 0 | 0 | 1 | 0 | + “arts plus culture.”; − “Ask Northwestern, region, Ask Northwestern, button, collapsed” |

1st set, each capture in order: ours V0, gp V2, ours V0, gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V1, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, gp V0, ours V0, gp V0, ours V0, gp V3, ours V0. guidepup differs from itself: **yes**.

**`structure.links`**: cause (c). The page rotates a headline through “research plus innovation”, “stories of impact” and two more. guidepup differs from itself on it between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 1 | 6 | 5 | 6 | “["content info landmark, list, with 8 items, Cookie Settings, link", "…” (5082 characters) |
| V1 | 2 | 0 | 0 | 0 | + “stories of impact.”; − “Canvas, link” |
| V2 | 1 | 0 | 0 | 0 | + “campus plus university news.”; − “Canvas, link” |
| V3 | 1 | 0 | 0 | 0 | + “arts plus culture.”; − “Canvas, link” |
| V4 | 1 | 0 | 0 | 0 | + “campus plus university news.”; − “Academics, link” |
| V5 | 0 | 0 | 1 | 0 | + “stories of impact.”; − “Walking biohybrid robots combine embedded electronics with organic mus…” (98 characters) |

1st set, each capture in order: ours V0, gp V1, ours V0, gp V2, ours V0, gp V0, ours V0, gp V1, ours V0, gp V3, ours V0, gp V4. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, gp V5, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

**`structure.lists`**: cause (c). The page rotates a headline through “research plus innovation”, “stories of impact” and two more. guidepup differs from itself on it between its own captures.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 6 | 5 | 6 | “["banner landmark, global links, navigation landmark, list, with 6 ite…” (362 characters) |
| V1 | 1 | 0 | 0 | 0 | + “research plus innovation.”; − “banner landmark, global links, navigation landmark, list, with 6 items…” (86 characters) |
| V2 | 1 | 0 | 0 | 0 | + “arts plus culture.”; − “main landmark, list, with 1 item, MORE NEWS, link” |
| V3 | 0 | 0 | 1 | 0 | + “stories of impact.”; − “banner landmark, global links, navigation landmark, list, with 6 items…” (86 characters) |

1st set, each capture in order: ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V2, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V3, ours V0, gp V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

**`transcript`**: cause (b). Repeated in the second set: guidepup reads the rotating headline “arts plus culture.” and ours never does in 12 captures. Ours reads in under half the time and reaches that place at its own moment of the rotation (inferred).

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 1 | 0 | 0 | 0 | “["same page, link, Skip to main content", "banner landmark, global lin…” (1964 characters) |
| V1 | 1 | 0 | 0 | 0 | + “arts plus culture.”; + “main menu, navigation landmark, list, with 7 items, link, About”; + 2 more; − “QUICK LINKS”; − “out of list, greater”; − 2 more |
| V2 | 1 | 0 | 0 | 0 | + “main menu, navigation landmark, list, with 7 items, link, About”; + “stories of impact.”; + 1 more; − “link, ALUMNI”; − “Welcome to our innovative, collaborative and multidimensional communit…” (72 characters); − 1 more |
| V3 | 1 | 0 | 0 | 0 | + “arts plus culture.”; + “main menu, navigation landmark, list, with 7 items, link, About”; + 2 more; − “edit, Search or ask a question”; − “campus plus university news.”; − 2 more |
| V4 | 1 | 0 | 0 | 0 | + “arts plus culture.”; + “main menu, navigation landmark, list, with 7 items, link, About”; + 1 more; − “link, ALUMNI”; − “edit, Search or ask a question”; − 1 more |
| V5 | 1 | 0 | 0 | 0 | + “main menu, navigation landmark, list, with 7 items, link, About”; + “stories of impact.”; + 1 more; − “campus plus university news.”; − “Welcome to our innovative, collaborative and multidimensional communit…” (72 characters); − 1 more |
| V6 | 0 | 0 | 1 | 0 | + “main menu, navigation landmark, list, with 7 items, link, About”; + “research plus innovation.”; − “campus plus university news.”; − “link, Campus Experience” |
| V7 | 0 | 0 | 1 | 0 | + “main menu, navigation landmark, list, with 7 items, link, About”; + “research plus innovation.”; − “QUICK LINKS”; − “campus plus university news.” |
| V8 | 0 | 0 | 1 | 0 | + “main menu, navigation landmark, list, with 7 items, link, About”; + “arts plus culture.”; − “link, PARENTS and FAMILIES”; − “campus plus university news.” |
| V9 | 0 | 0 | 1 | 0 | + “main menu, navigation landmark, list, with 7 items, link, About”; + “arts plus culture.”; − “same page, link, Skip to main content”; − “out of grouping, heading, level 1, Northwestern University Home Page” |
| V10 | 0 | 0 | 1 | 0 | + “main menu, navigation landmark, list, with 7 items, link, About”; + “arts plus culture.”; − “campus plus university news.”; − “stories of impact.” |
| V11 | 0 | 0 | 1 | 0 | + “arts plus culture.”; + “research plus innovation.”; + 2 more; − “link, PARENTS and FAMILIES”; − “out of list, greater”; − 2 more |
| V12 | 0 | 1 | 0 | 0 | + “main menu, navigation landmark, list, with 7 items, link, About”; − “out of grouping, heading, level 1, Northwestern University Home Page”; − “stories of impact.” |
| V13 | 0 | 5 | 0 | 2 | + “main menu, navigation landmark, list, with 7 items, link, About”; − “stories of impact.” |
| V14 | 0 | 0 | 0 | 1 | + “main menu, navigation landmark, list, with 7 items, link, About”; − “campus plus university news.” |
| V15 | 0 | 0 | 0 | 3 | + “main menu, navigation landmark, list, with 7 items, link, About”; + “research plus innovation.”; − “campus plus university news.”; − “stories of impact.” |

1st set, each capture in order: ours V12, gp V0, ours V13, gp V1, ours V13, gp V2, ours V13, gp V3, ours V13, gp V4, ours V13, gp V5. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V13, gp V6, ours V14, gp V7, ours V15, gp V8, gp V9, ours V13, gp V10, ours V15, gp V11, ours V15. guidepup differs from itself: **yes**.


#### 18142

**`transcript`**: cause (b). 2 of 8 captures of ours start at “clickable, Cookie preferences, region” with two “blank” lines; the other 6 are word for word guidepup's, which is the same all 8 times. Ours starts reading sooner (inferred as the difference).

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 2 | 4 | 4 | “["heading, level 2, Select your cookie preferences", "We use cookies t…” (2733 characters) |
| V1 | 0 | 2 | 0 | 0 | + “clickable, Cookie preferences, region, heading, level 2, Select your c…” (87 characters); + “blank”; + 1 more; − “heading, level 2, Select your cookie preferences”; − “link, Children's Illustrated, curated by Bow Windows Bookshop, ABA, IL…” (72 characters) |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.


#### 18146/newshour

**`interaction.controls`**: cause (a). One capture of ours in 8 prefixes “content info landmark,” to the first item of each element list. Same page, same jump to the end of the page recorded before the lists; guidepup never says it. Why NVDA announced the landmark that once is not known. It did not come back.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 4 | 4 | “["section, Subscribe, button", "Enter your email address, edit, Enter …” (234 characters) |
| V1 | 0 | 1 | 0 | 0 | + “content info landmark, section, Subscribe, button”; − “section, Subscribe, button” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`structure.formFields`**: cause (a). One capture of ours in 8 prefixes “content info landmark,” to the first item of each element list. Same page, same jump to the end of the page recorded before the lists; guidepup never says it. Why NVDA announced the landmark that once is not known. It did not come back.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 4 | 4 | “["section, Subscribe, button", "Enter your email address, edit, Enter …” (234 characters) |
| V1 | 0 | 1 | 0 | 0 | + “content info landmark, section, Subscribe, button”; − “section, Subscribe, button” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`structure.graphics`**: cause (a). One capture of ours in 8 prefixes “content info landmark,” to the first item of each element list. Same page, same jump to the end of the page recorded before the lists; guidepup never says it. Why NVDA announced the landmark that once is not known. It did not come back.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 4 | 4 | “["Raymond James, graphic, link", "Consumer Cellular, graphic, link", "…” (899 characters) |
| V1 | 0 | 1 | 0 | 0 | + “content info landmark, list, with 4 items, Viewers Like You, graphic, …” (74 characters); − “Viewers Like You, graphic, link” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`structure.headings`**: cause (a). One capture of ours in 8 prefixes “content info landmark,” to the first item of each element list. Same page, same jump to the end of the page recorded before the lists; guidepup never says it. Why NVDA announced the landmark that once is not known. It did not come back.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 4 | 4 | “["Support our journalism, heading, level 2, link", "main landmark, PBS…” (543 characters) |
| V1 | 0 | 1 | 0 | 0 | + “content info landmark, Support our journalism, heading, level 2, link”; − “Support our journalism, heading, level 2, link” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`structure.links`**: cause (a). One capture of ours in 8 prefixes “content info landmark,” to the first item of each element list. Same page, same jump to the end of the page recorded before the lists; guidepup never says it. Why NVDA announced the landmark that once is not known. It did not come back.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 4 | 4 | “["Raymond James, graphic, link", "Consumer Cellular, graphic, link", "…” (3557 characters) |
| V1 | 0 | 1 | 0 | 0 | + “content info landmark, list, with 4 items, Viewers Like You, graphic, …” (74 characters); − “Economy, heading, level 2, See all, link” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.


#### 18150

**`interaction.formChanges`**: cause (c). “visited, same page” against “same page” is the browser's visited state of one link: each stack gave each value once or more (ours 1 of 8, guidepup 1 of 8).

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 3 | 4 | “[{"after": "same page", "baselineQuiet": true, "control": "News, link"…” (89 characters) |
| V1 | 0 | 1 | 1 | 0 | + “{"after": "visited, same page", "baselineQuiet": true, "control": "New…” (96 characters); − “{"after": "same page", "baselineQuiet": true, "control": "News, link",…” (87 characters) |

1st set, each capture in order: gp V0, ours V1, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

2nd set, each capture in order: gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

**`interaction.routeChange.announced`**: cause (c). “visited, same page” against “same page” is the browser's visited state of one link: each stack gave each value once or more (ours 1 of 8, guidepup 1 of 8).

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 3 | 4 | “same page” |
| V1 | 0 | 1 | 1 | 0 | “visited, same page” |

1st set, each capture in order: gp V0, ours V1, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

2nd set, each capture in order: gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

**`transcript`**: cause (c). “visited, same page” against “same page” is the browser's visited state of one link: each stack gave each value once or more (ours 1 of 8, guidepup 1 of 8).

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 4 | 3 | 4 | “["out of section, navigation landmark, list, with 2 items, same page, …” (2691 characters) |
| V1 | 0 | 0 | 1 | 0 | + “list, with 2 items, same page, link, Home”; − “out of section, navigation landmark, list, with 2 items, same page, li…” (78 characters) |

1st set, each capture in order: gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

2nd set, each capture in order: gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.


#### 18151/search

**`interaction.formChanges`**: cause (c). guidepup differs from itself in both sets: it announces the page title after the route change in 3 of 8 captures and nothing in 5. Ours gave nothing all 8 times, which may also be its earlier moment.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 2 | 4 | “[{"after": "", "baselineQuiet": true, "control": "main landmark, list,…” (136 characters) |
| V1 | 1 | 0 | 2 | 0 | + “{"after": "crates dot io: Rust Package Registry", "baselineQuiet": tru…” (170 characters); − “{"after": "", "baselineQuiet": true, "control": "main landmark, list, …” (134 characters) |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V1, ours V0, gp V1, ours V0, gp V0. guidepup differs from itself: **yes**.

**`interaction.routeChange.announced`**: cause (c). guidepup differs from itself in both sets: it announces the page title after the route change in 3 of 8 captures and nothing in 5. Ours gave nothing all 8 times, which may also be its earlier moment.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 2 | 4 | “” |
| V1 | 1 | 0 | 2 | 0 | “crates dot io: Rust Package Registry” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V1, ours V0, gp V1, ours V0, gp V0. guidepup differs from itself: **yes**.


#### 18153

**`interaction.controls`**: cause (b). A carousel turns by itself. In the first set guidepup is one value all 6 times and ours another all 6 times: ours reads while an earlier slide is current.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 5 | 0 | 0 | “["content info landmark, list, with 6 items, Site Feedback, button", "…” (635 characters) |
| V1 | 0 | 1 | 0 | 0 | + “Carousel Page 2, button”; + “Carousel Page 1 (Current Slide), button”; − “Carousel Page 2 (Current Slide), button”; − “Carousel Page 1, button” |

1st set, each capture in order: gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`interaction.focusOrder`**: cause (b). A carousel turns by itself. In the first set guidepup is one value all 6 times and ours another all 6 times: ours reads while an earlier slide is current.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 5 | 0 | 0 | “["Here’s how you know, button, focused, collapsed", "Home, link, focus…” (2886 characters) |
| V1 | 0 | 1 | 0 | 0 | + “Learn about efforts to reduce PFAS, link, focused, linked”; + “Carousel Page 1 (Current Slide), button, focused”; − “Discover EPA's Accomplishments, link, focused, linked”; − “Carousel Page 2 (Current Slide), button, focused” |

1st set, each capture in order: gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`interaction.routeChange.nextFocusAfter`**: cause (b). One capture of ours in 6 lands on the skip link after the route change; guidepup never does. Inferred to be the moment, as on 18163, where both stacks give the same pair of values.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 5 | 0 | 0 | “Search, edit, focused, Search EPA dot gov, blank” |
| V1 | 0 | 1 | 0 | 0 | “Skip to main content, link, focused, linked, same page” |

1st set, each capture in order: gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1. guidepup differs from itself: **no**.

**`interaction.stateChanges`**: cause (c). guidepup differs from itself (3 values); ours is its commonest one all 6 times. The values counted against ours are guidepup's two single ones.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 6 | 0 | 0 | “[{"after": "About EPA, button, focused, expanded", "afterSource": "foc…” (898 characters) |
| V1 | 1 | 0 | 0 | 0 | + “{"after": "Environmental Topics, button, focused, expanded", "afterSou…” (166 characters); + “{"after": "Environmental Topics, button, focused, expanded", "afterSou…” (217 characters); − “{"after": "Environmental Topics, button, focused, expanded", "afterSou…” (156 characters) |
| V2 | 1 | 0 | 0 | 0 | + “{"after": "About EPA, button, focused, expanded", "afterSource": "focu…” (134 characters); − “{"after": "About EPA, button, focused, expanded", "afterSource": "focu…” (212 characters) |

1st set, each capture in order: gp V1, ours V0, gp V0, ours V0, gp V0, ours V0, gp V2, ours V0, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **yes**.

**`structure.formFields`**: cause (b). A carousel turns by itself. In the first set guidepup is one value all 6 times and ours another all 6 times: ours reads while an earlier slide is current.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 5 | 0 | 0 | “["content info landmark, list, with 6 items, Site Feedback, button", "…” (635 characters) |
| V1 | 0 | 1 | 0 | 0 | + “Carousel Page 2, button”; + “Carousel Page 1 (Current Slide), button”; − “Carousel Page 2 (Current Slide), button”; − “Carousel Page 1, button” |

1st set, each capture in order: gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`structure.headings`**: cause (b). A carousel turns by itself. In the first set guidepup is one value all 6 times and ours another all 6 times: ours reads while an earlier slide is current.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 1 | 0 | 0 | “["content info landmark, Follow., heading, level 2", "Ask., heading, l…” (1013 characters) |
| V1 | 0 | 5 | 0 | 0 | + “list, with 1 item, EPA Delivers Solutions to Reduce PFAS Exposure, hea…” (83 characters); − “list, with 1 item, 500 Environmental Accomplishments by Trump EPA, hea…” (83 characters) |

1st set, each capture in order: gp V0, ours V1, gp V0, ours V1, gp V0, ours V1, gp V0, ours V0, gp V0, ours V1, gp V0, ours V1. guidepup differs from itself: **no**.

**`structure.links`**: cause (b). A carousel turns by itself. In the first set guidepup is one value all 6 times and ours another all 6 times: ours reads while an earlier slide is current.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 5 | 0 | 0 | “["content info landmark, list, with 4 items, EPA’s Instagram, link", "…” (2024 characters) |
| V1 | 0 | 1 | 0 | 0 | + “list, with 1 item, Learn about efforts to reduce PFAS, link”; − “list, with 1 item, Discover EPA's Accomplishments, link” |

1st set, each capture in order: gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`structure.lists`**: cause (b). A carousel turns by itself. In the first set guidepup is one value all 6 times and ours another all 6 times: ours reads while an earlier slide is current.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 5 | 0 | 0 | “["banner landmark, Primary navigation, navigation landmark, list, with…” (542 characters) |
| V1 | 0 | 1 | 0 | 0 | + “main landmark, list, with 1 item, EPA Delivers Solutions to Reduce PFA…” (98 characters); − “main landmark, list, with 1 item, 500 Environmental Accomplishments by…” (98 characters) |

1st set, each capture in order: gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0. guidepup differs from itself: **no**.

**`transcript`**: cause (b). A carousel turns by itself. In the first set guidepup is one value all 6 times and ours another all 6 times: ours reads while an earlier slide is current.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 0 | 0 | 0 | “["same page, link, Skip to main content", "slide 4 of 4", "out of regi…” (3031 characters) |
| V1 | 1 | 0 | 0 | 0 | + “Official website of the United States government, region, button, coll…” (96 characters); − “slide 4 of 4” |
| V2 | 1 | 0 | 0 | 0 | + “slide 4 of 4”; + “slide 2 of 4”; − “list, with 1 item, heading, level 2, EPA Delivers Solutions to Reduce …” (83 characters); − “link, Register to attend an EPA grant webinar” |
| V3 | 1 | 0 | 0 | 0 | + “Official website of the United States government, region, button, coll…” (96 characters); + “slide 2 of 4”; − “slide 4 of 4”; − “link, Learn more about Careers at EPA” |
| V4 | 0 | 1 | 0 | 0 | + “Official website of the United States government, region, button, coll…” (96 characters); + “slide 3 of 4”; + 6 more; − “slide 4 of 4”; − “slide 5 of 4”; − 6 more |
| V5 | 0 | 4 | 0 | 0 | + “Official website of the United States government, region, button, coll…” (96 characters); + “slide 3 of 4”; + 6 more; − “slide 4 of 4”; − “slide 5 of 4”; − 6 more |
| V6 | 0 | 1 | 0 | 0 | + “Official website of the United States government, region, button, coll…” (96 characters); + “slide 1 of 4”; + 2 more; − “slide 4 of 4”; − “slide 5 of 4”; − 3 more |

1st set, each capture in order: gp V1, ours V4, gp V0, ours V5, gp V0, ours V5, gp V2, ours V6, gp V3, ours V5, gp V0, ours V5. guidepup differs from itself: **yes**.


#### 18155

**`interaction.formChanges`**: cause (c). One capture of guidepup's in the second set heard an empty announcement; ours never did.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 4 | 3 | 4 | “[{"after": "Loading page", "baselineQuiet": true, "control": "banner l…” (167 characters) |
| V1 | 0 | 0 | 1 | 0 | + “{"after": "", "baselineQuiet": true, "control": "banner landmark, clic…” (153 characters); − “{"after": "Loading page", "baselineQuiet": true, "control": "banner la…” (165 characters) |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V1. guidepup differs from itself: **yes**.

**`transcript`**: cause (b). One capture of ours, the first, lacks the “blank” line all others have: the line that the frame on 18182 adds late (see “The blank line”). Inferred to be the same here.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 3 | 4 | “["same page, link, Skip to main content", "banner landmark, button, co…” (2560 characters) |
| V1 | 0 | 0 | 1 | 0 | + “clickable, same page, link, Skip to main content”; + “out of region, blank”; + 2 more; − “same page, link, Skip to main content”; − “out of region, navigation landmark, clickable, list, with 6 items, but…” (91 characters); − 2 more |
| V2 | 0 | 1 | 0 | 0 | + “Honesty and Integrity. Our employees adhere to the highest standards o…” (97 characters); − “blank” |

1st set, each capture in order: ours V2, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V0, ours V0, gp V1, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.


#### 18163

**`interaction.formChanges`**: cause (c). Each stack gave each of the two values: an announcement of “Loading page” or nothing, and focus on the skip link or the first menu link.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 4 | 2 | “[{"after": "Loading page", "baselineQuiet": true, "control": "banner l…” (179 characters) |
| V1 | 1 | 0 | 0 | 2 | + “{"after": "", "baselineQuiet": true, "control": "banner landmark, King…” (165 characters); − “{"after": "Loading page", "baselineQuiet": true, "control": "banner la…” (177 characters) |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V1, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

**`interaction.routeChange.announced`**: cause (c). Each stack gave each of the two values: an announcement of “Loading page” or nothing, and focus on the skip link or the first menu link.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 4 | 4 | 2 | “Loading page” |
| V1 | 1 | 0 | 0 | 2 | “” |

1st set, each capture in order: ours V0, gp V0, ours V0, gp V0, ours V0, gp V1, ours V0, gp V0. guidepup differs from itself: **yes**.

2nd set, each capture in order: ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V1, gp V0. guidepup differs from itself: **no**.

**`interaction.routeChange.nextFocusAfter`**: cause (c). Each stack gave each of the two values: an announcement of “Loading page” or nothing, and focus on the skip link or the first menu link.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 3 | 3 | 4 | “Study , link, focused, linked, same page” |
| V1 | 0 | 1 | 1 | 0 | “Skip to main content, link, focused, linked, same page” |

1st set, each capture in order: ours V1, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

2nd set, each capture in order: ours V0, gp V1, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.


#### 18164

**`interaction.formChanges`**: cause (b). The page types its headline letter by letter. Ours reads half words (“hel”, “connects peo”, “inspires ou”) in 5 of 6; guidepup, later, is the same all 6 times.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 2 | 0 | 0 | “[{"after": "Loading page", "baselineQuiet": true, "control": "Main sit…” (197 characters) |
| V1 | 0 | 1 | 0 | 0 | + “{"after": "hel", "baselineQuiet": true, "control": "Main site navigati…” (186 characters); − “{"after": "Loading page", "baselineQuiet": true, "control": "Main site…” (195 characters) |
| V2 | 0 | 1 | 0 | 0 | + “{"after": "he", "baselineQuiet": true, "control": "Main site navigatio…” (185 characters); − “{"after": "Loading page", "baselineQuiet": true, "control": "Main site…” (195 characters) |
| V3 | 0 | 1 | 0 | 0 | + “{"after": "Research saves lives. Research feeds the world. Research he…” (413 characters); − “{"after": "Loading page", "baselineQuiet": true, "control": "Main site…” (195 characters) |
| V4 | 0 | 1 | 0 | 0 | + “{"after": "helps a", "baselineQuiet": true, "control": "Main site navi…” (190 characters); − “{"after": "Loading page", "baselineQuiet": true, "control": "Main site…” (195 characters) |

1st set, each capture in order: ours V1, gp V0, ours V2, gp V0, ours V0, gp V0, ours V0, gp V0, ours V3, gp V0, ours V4, gp V0. guidepup differs from itself: **no**.

**`interaction.routeChange.announced`**: cause (b). The page types its headline letter by letter. Ours reads half words (“hel”, “connects peo”, “inspires ou”) in 5 of 6; guidepup, later, is the same all 6 times.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 2 | 0 | 0 | “Loading page” |
| V1 | 0 | 1 | 0 | 0 | “hel” |
| V2 | 0 | 1 | 0 | 0 | “he” |
| V3 | 0 | 1 | 0 | 0 | “Research saves lives. Research feeds the world. Research helps animals…” (230 characters) |
| V4 | 0 | 1 | 0 | 0 | “helps a” |

1st set, each capture in order: ours V1, gp V0, ours V2, gp V0, ours V0, gp V0, ours V0, gp V0, ours V3, gp V0, ours V4, gp V0. guidepup differs from itself: **no**.

**`interaction.routeChange.headingBefore`**: cause (b). The page types its headline letter by letter. Ours reads half words (“hel”, “connects peo”, “inspires ou”) in 5 of 6; guidepup, later, is the same all 6 times.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 5 | 0 | 0 | “main landmark, Cornell University, heading, level 1” |
| V1 | 0 | 1 | 0 | 0 | “feeds the world” |

1st set, each capture in order: ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`interaction.stateChanges`**: cause (b). The page types its headline letter by letter. Ours reads half words (“hel”, “connects peo”, “inspires ou”) in 5 of 6; guidepup, later, is the same all 6 times.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 4 | 0 | 0 | “[{"after": "toggle the Life at Cornell sub-menu, menu button, focused,…” (1517 characters) |
| V1 | 0 | 1 | 0 | 0 | − “{"after": "toggle the Life at Cornell sub-menu, menu button, focused, …” (237 characters) |
| V2 | 0 | 1 | 0 | 0 | + “{"after": "connects people.", "afterSource": "focus", "control": "togg…” (155 characters); − “{"after": "toggle the Life at Cornell sub-menu, menu button, focused, …” (217 characters) |

1st set, each capture in order: ours V0, gp V0, ours V1, gp V0, ours V0, gp V0, ours V0, gp V0, ours V2, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`transcript`**: cause (b). The page types its headline letter by letter. Ours reads half words (“hel”, “connects peo”, “inspires ou”) in 5 of 6; guidepup, later, is the same all 6 times.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 6 | 1 | 0 | 0 | “["same page, link, Skip to content", "Main site navigation, banner lan…” (2383 characters) |
| V1 | 0 | 1 | 0 | 0 | + “connects peo”; − “Main navigation, navigation landmark, list, with 6 items, link, About …” (77 characters) |
| V2 | 0 | 1 | 0 | 0 | + “inspires ou”; − “link, Research” |
| V3 | 0 | 1 | 0 | 0 | + “connects peopl”; + “co”; + 3 more; − “Main site navigation, banner landmark, link, Learn how Cornell is addr…” (95 characters); − “same page, link, Cornell dot edu Homepage”; − 3 more |
| V4 | 0 | 1 | 0 | 0 | + “inspires our f”; − “link, Public Engagement” |
| V5 | 0 | 1 | 0 | 0 | + “matt”; − “link, Academics” |

1st set, each capture in order: ours V1, gp V0, ours V2, gp V0, ours V3, gp V0, ours V4, gp V0, ours V0, gp V0, ours V5, gp V0. guidepup differs from itself: **no**.


#### 18170

**`interaction.controls`**: cause (b). guidepup is one value all 4 times (carousel stopped: “Play carousel”). Ours reads it still turning, or not yet drawn, in 2 of 4.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 2 | 0 | 0 | “["clickable, content info landmark, Give feedback, region, Give feedba…” (858 characters) |
| V1 | 0 | 1 | 0 | 0 | + “Pause carousel, button”; − “Play carousel, button” |
| V2 | 0 | 1 | 0 | 0 | + “clickable, main landmark, Next slide for prism Visual Nav list, button”; + “clickable, carousel controls, navigation landmark, Previous carousel c…” (94 characters); + 2 more; − “clickable, content info landmark, Give feedback, region, Give feedback…” (78 characters); − “main landmark, Next slide for prism Visual Nav list, button”; − 3 more |

1st set, each capture in order: ours V0, gp V0, ours V1, gp V0, ours V2, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`interaction.focusOrder`**: cause (c). Tiles of a shop's home page load and turn: guidepup differs from itself on this field. Ours also reads earlier, so part of what differs may be the moment.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 1 | 0 | 0 | “["Skip to Main Content, link, focused, linked, same page", "Walmart Ho…” (2756 characters) |
| V1 | 1 | 0 | 0 | 0 | + “Shop now LEGO registered Rollbacks and more, link, focused, linked”; − “Shop now Skip the guessing, give a gift card, link, focused, linked” |
| V2 | 0 | 1 | 0 | 0 | + “Shop now LEGO registered Rollbacks and more, link, focused, linked”; + “Shop now Top 100 plus gifts they’ll love, link, focused, linked”; + 1 more; − “Shop now Festive pet picks from $4.97, link, focused, linked”; − “Shop now A universe of epic gear, link, focused, linked”; − 1 more |
| V3 | 0 | 1 | 0 | 0 | + “Shop now LEGO registered Rollbacks and more, link, focused, linked”; + “Shop now Top 100 plus gifts they’ll love, link, focused, linked”; − “Shop now Skip the guessing, give a gift card, link, focused, linked”; − “Shop now Festive pet picks from $4.97, link, focused, linked” |
| V4 | 0 | 1 | 0 | 0 | + “Walmart Homepage, link, focused, visited, linked, same page”; + “Departments , menu button, focused, collapsed, sub Menu”; + 5 more; − “Walmart Homepage, link, focused, linked, same page”; − “Departments , menu button, focused, collapsed, sub Menu, off screen”; − 28 more |

1st set, each capture in order: ours V2, gp V0, ours V3, gp V1, ours V4, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

**`structure.formFields`**: cause (b). guidepup is one value all 4 times (carousel stopped: “Play carousel”). Ours reads it still turning, or not yet drawn, in 2 of 4.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 2 | 0 | 0 | “["clickable, content info landmark, Give feedback, region, Give feedba…” (858 characters) |
| V1 | 0 | 1 | 0 | 0 | + “Pause carousel, button”; − “Play carousel, button” |
| V2 | 0 | 1 | 0 | 0 | + “clickable, main landmark, Next slide for prism Visual Nav list, button”; + “clickable, carousel controls, navigation landmark, Previous carousel c…” (94 characters); + 2 more; − “clickable, content info landmark, Give feedback, region, Give feedback…” (78 characters); − “main landmark, Next slide for prism Visual Nav list, button”; − 3 more |

1st set, each capture in order: ours V0, gp V0, ours V1, gp V0, ours V2, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`structure.graphics`**: cause (c). Tiles of a shop's home page load and turn: guidepup differs from itself on this field. Ours also reads earlier, so part of what differs may be the moment.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 0 | 0 | 0 | “["clickable, main landmark, list, with 4 items, Lego toy car and figur…” (762 characters) |
| V1 | 1 | 0 | 0 | 0 | + “clickable, main landmark, list, with 4 items, Nintendo Switch console …” (191 characters); + “Nintendo Switch console box on stacked green gift boxes with an espres…” (145 characters); + 1 more; − “clickable, main landmark, list, with 4 items, Lego toy car and figure …” (196 characters); − “Two children in matching festive pajamas sit on a rug with red and gre…” (112 characters); − 1 more |
| V2 | 0 | 1 | 0 | 0 | + “clickable, main landmark, list, with 4 items, Cat in green cube bed an…” (159 characters); + “Nintendo Switch console box on stacked green gift boxes with an espres…” (145 characters); − “clickable, main landmark, list, with 4 items, Lego toy car and figure …” (196 characters); − “Two children in matching festive pajamas sit on a rug with red and gre…” (112 characters); − 1 more |
| V3 | 0 | 1 | 0 | 0 | + “clickable, main landmark, list, with 4 items, Decorated Christmas tree…” (174 characters); + “Nintendo Switch console box on stacked green gift boxes with an espres…” (145 characters); + 1 more; − “clickable, main landmark, list, with 4 items, Lego toy car and figure …” (196 characters); − “Lego toy car and figure on a green gift box. Price: twenty two dollars…” (150 characters); − 2 more |
| V4 | 0 | 1 | 0 | 0 | + “clickable, main landmark, list, with 4 items, Decorated Christmas tree…” (174 characters); + “Nintendo Switch console box on stacked green gift boxes with an espres…” (145 characters); − “clickable, main landmark, list, with 4 items, Lego toy car and figure …” (196 characters); − “Holiday gift cards including Happy Holidays debit card, Starbucks card…” (124 characters); − 1 more |
| V5 | 0 | 1 | 0 | 0 | + “Nintendo Switch console box on stacked green gift boxes with an espres…” (145 characters) |

1st set, each capture in order: ours V2, gp V0, ours V3, gp V1, ours V4, gp V0, ours V5, gp V0. guidepup differs from itself: **yes**.

**`structure.landmarks`**: cause (b). guidepup is one value all 4 times (carousel stopped: “Play carousel”). Ours reads it still turning, or not yet drawn, in 2 of 4.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 4 | 2 | 0 | 0 | “["Primary, navigation landmark, list, with 2 items, Departments, menu …” (646 characters) |
| V1 | 0 | 1 | 0 | 0 | + “clickable, carousel controls, navigation landmark, Pause carousel, but…” (73 characters); − “clickable, carousel controls, navigation landmark, Play carousel, butt…” (72 characters) |
| V2 | 0 | 1 | 0 | 0 | + “Walmart Site-Wide, search landmark, Search, combo box, collapsed, has …” (121 characters); + “clickable, carousel controls, navigation landmark, Pause carousel, but…” (73 characters); − “Walmart Site-Wide, search landmark, Search, combo box, collapsed, has …” (155 characters); − “clickable, carousel controls, navigation landmark, Play carousel, butt…” (72 characters); − 1 more |

1st set, each capture in order: ours V0, gp V0, ours V1, gp V0, ours V2, gp V0, ours V0, gp V0. guidepup differs from itself: **no**.

**`structure.links`**: cause (c). Tiles of a shop's home page load and turn: guidepup differs from itself on this field. Ours also reads earlier, so part of what differs may be the moment.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 1 | 0 | 0 | “["clickable, content info landmark, list, with 23 items, Delete Accoun…” (1535 characters) |
| V1 | 1 | 0 | 0 | 0 | + “clickable, list, with 4 items, Shop now Top 100 plus gifts they’ll lov…” (77 characters); + “Shop now LEGO registered Rollbacks and more, link”; − “clickable, list, with 4 items, Shop now LEGO registered Rollbacks and …” (80 characters); − “Shop now Festive pet picks from $4.97, link” |
| V2 | 0 | 1 | 0 | 0 | + “clickable, list, with 4 items, Shop now Festive pet picks from $4.97, …” (74 characters); + “Shop now Skip the guessing, give a gift card, link”; + 2 more; − “clickable, list, with 4 items, Shop now LEGO registered Rollbacks and …” (80 characters); − “Shop now Stocking stuffers from $1.47, link”; − 2 more |
| V3 | 0 | 1 | 0 | 0 | + “clickable, list, with 4 items, Shop now Stocking stuffers from $1.47, …” (74 characters); + “Shop now Skip the guessing, give a gift card, link”; − “Baby, link”; − “Auto, link”; − 7 more |
| V4 | 0 | 1 | 0 | 0 | + “clickable, main landmark, list, with 13 items, Arts and Crafts, link”; + “clickable, list, with 4 items, Shop now The Holiday Shop, link”; + 3 more; − “clickable, content info landmark, list, with 23 items, Delete Account,…” (75 characters); − “number IYWYK, link, Walmart In the Know is a social media photo feed”; − 26 more |

1st set, each capture in order: ours V2, gp V0, ours V3, gp V1, ours V4, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

**`structure.lists`**: cause (c). Tiles of a shop's home page load and turn: guidepup differs from itself on this field. Ours also reads earlier, so part of what differs may be the moment.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 1 | 0 | 0 | “["banner landmark, Account and Cart, navigation landmark, list, with 4…” (453 characters) |
| V1 | 1 | 1 | 0 | 0 | + “main landmark, clickable, list, with 4 items, Marvel Studios Avengers …” (149 characters); − “main landmark, clickable, list, with 4 items, Cat in green cube bed an…” (153 characters) |
| V2 | 0 | 1 | 0 | 0 | + “main landmark, clickable, list, with 4 items, Nintendo Switch console …” (152 characters); − “main landmark, clickable, list, with 4 items, Cat in green cube bed an…” (153 characters) |
| V3 | 0 | 1 | 0 | 0 | + “main landmark, clickable, list, with 4 items, Two children in matching…” (151 characters); − “main landmark, clickable, list, with 4 items, Cat in green cube bed an…” (153 characters); − “content info landmark, list, with 23 items, All Departments, link” |

1st set, each capture in order: ours V2, gp V0, ours V1, gp V1, ours V3, gp V0, ours V0, gp V0. guidepup differs from itself: **yes**.

**`transcript`**: cause (c). Tiles of a shop's home page load and turn: guidepup differs from itself on this field. Ours also reads earlier, so part of what differs may be the moment.

| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |
|---|---|---|---|---|---|
| V0 | 3 | 0 | 0 | 0 | “["link", "banner landmark, same page, link, Skip to Main Content", "sa…” (2456 characters) |
| V1 | 1 | 0 | 0 | 0 | + “graphic, Decorated Christmas tree with multicolored ornaments and star…” (108 characters); + “graphic, a cozy living room.”; + 2 more; − “graphic, Bubble Grand Slam set and red speaker.”; − “graphic, gift card holder.”; − 5 more |
| V2 | 0 | 1 | 0 | 0 | + “list, with 4 items, graphic, Nintendo Switch console box on stacked gr…” (126 characters); + “graphic, a cozy living room.”; + 5 more; − “list, with 4 items, graphic, Cat in green cube bed and dog in festive …” (127 characters); − “link, Shop now LEGO registered Rollbacks and more”; − 2 more |
| V3 | 0 | 1 | 0 | 0 | + “list, with 4 items, graphic, Nintendo Switch console box on stacked gr…” (126 characters); + “Tech, toys, beauty and more”; + 2 more; − “list, with 4 items, graphic, Cat in green cube bed and dog in festive …” (127 characters); − “graphic, room.”; − 24 more |
| V4 | 0 | 1 | 0 | 0 | + “Loading complete”; + “clickable, banner landmark, same page, link, Skip to Main Content”; + 23 more; − “link”; − “banner landmark, same page, link, Skip to Main Content”; − 19 more |
| V5 | 0 | 1 | 0 | 0 | + “list, with 4 items, graphic, Nintendo Switch console box on stacked gr…” (126 characters); + “Tech, toys, beauty and more”; + 14 more; − “list, with 4 items, graphic, Cat in green cube bed and dog in festive …” (127 characters); − “graphic, Two children in matching festive pajamas sit on a rug with re…” (105 characters); − 10 more |

1st set, each capture in order: ours V2, gp V0, ours V3, gp V1, ours V4, gp V0, ours V5, gp V0. guidepup differs from itself: **yes**.


### Every value only one stack gave

#### In the first captures
- 18102 `structure.headings`, only guidepup (2): “1 slash 3, grouping, $62.5 Billion in Financial Benefits in Fiscal Yea…” (94 characters); “clickable, 2 slash 3, grouping, Serving Congress and the Nation, headi…” (81 characters)
- 18102 `structure.landmarks`, only guidepup (2): “banner landmark, navigation landmark, Search component, region, search…” (123 characters); “section, Enter Your Email Address, edit, Enter Your Email Address, , S…” (78 characters)
- 18102 `structure.links`, only guidepup (1): “1 slash 3, grouping, READ MORE, link”
- 18102 `structure.lists`, only ours (1): “clickable, list, clickable, with 3 items, current, 1, 2, 3”
- 18102 `transcript`, only ours (1): “list, clickable, with 3 items, current, 1, 2, 3”
- 18102 `transcript`, only guidepup (3): “clickable, same page, link, Skip to main content”; “heading, level 3, link, Integrated Facilities Construction Corp.”; “out of list, Search component, region, search landmark, Search, edit, …” (115 characters)
- 18103 `interaction.routeChange.nextFocusAfter`, only guidepup (2): “Home, link, focused, visited, linked, same page, National Institute of…” (95 characters); “Shop, link, focused, linked”
- 18104 `dialogEvents`, only ours (1): “{"event": "dialogOpened", "focusMovedIn": true, "modal": true, "name":…” (133 characters)
- 18104 `dialogEvents`, only guidepup (1): “{"event": "dialogOpened", "focusMovedIn": true, "modal": true, "name":…” (132 characters)
- 18104 `interaction.controls`, only ours (1): “banner landmark, navigation landmark, Search, button, collapsed”
- 18104 `interaction.formChanges`, only guidepup (1): “{"after": "", "baselineQuiet": true, "control": "banner landmark, Home…” (119 characters)
- 18104 `interaction.routeChange.headingAfter`, only ours (1): “Front page carousel, carousel, Front page carousel, heading, level 2”
- 18104 `interaction.routeChange.nextFocusAfter`, only guidepup (1): “Department of Energy, document, focused, read only”
- 18104 `structure.formFields`, only ours (1): “banner landmark, navigation landmark, Search, button, collapsed”
- 18104 `transcript`, only ours (2): “button, collapsed, Search”; “clickable, same page, link, Skip to main content”
- 18104 `transcript`, only guidepup (1): “blank”
- 18107 `interaction.focusContext.control`, only guidepup (1): “research plus innovation.”
- 18107 `interaction.focusOrder`, only ours (1): “arts plus culture.”
- 18107 `interaction.focusOrder`, only guidepup (2): “research plus innovation., section, focused”; “stories of impact., section, focused”
- 18107 `interaction.formChanges`, only guidepup (1): “{"after": "research plus innovation.", "baselineQuiet": true, "control…” (179 characters)
- 18107 `interaction.routeChange.announced`, only guidepup (1): “research plus innovation.”
- 18107 `structure.headings`, only guidepup (1): “campus plus university news.”
- 18107 `structure.landmarks`, only guidepup (2): “campus plus university news.”; “research plus innovation.”
- 18107 `structure.links`, only guidepup (3): “arts plus culture.”; “campus plus university news.”; “stories of impact.”
- 18107 `structure.lists`, only guidepup (2): “arts plus culture.”; “research plus innovation.”
- 18107 `transcript`, only guidepup (3): “arts plus culture.”; “research plus innovation.”; “stories of impact.”
- 18142 `transcript`, only ours (1): “clickable, Cookie preferences, region, heading, level 2, Select your c…” (87 characters)
- 18146/newshour `interaction.controls`, only ours (1): “content info landmark, section, Subscribe, button”
- 18146/newshour `structure.formFields`, only ours (1): “content info landmark, section, Subscribe, button”
- 18146/newshour `structure.graphics`, only ours (1): “content info landmark, list, with 4 items, Viewers Like You, graphic, …” (74 characters)
- 18146/newshour `structure.headings`, only ours (1): “content info landmark, Support our journalism, heading, level 2, link”
- 18146/newshour `structure.links`, only ours (1): “content info landmark, list, with 4 items, Viewers Like You, graphic, …” (74 characters)
- 18150 `interaction.formChanges`, only ours (1): “{"after": "visited, same page", "baselineQuiet": true, "control": "New…” (96 characters)
- 18150 `interaction.routeChange.announced`, only ours (1): “visited, same page”
- 18151/search `interaction.formChanges`, only guidepup (1): “{"after": "crates dot io: Rust Package Registry", "baselineQuiet": tru…” (170 characters)
- 18151/search `interaction.routeChange.announced`, only guidepup (1): “crates dot io: Rust Package Registry”
- 18153 `interaction.controls`, only ours (2): “Carousel Page 1 (Current Slide), button”; “Carousel Page 2, button”
- 18153 `interaction.focusOrder`, only ours (2): “Carousel Page 1 (Current Slide), button, focused”; “Learn about efforts to reduce PFAS, link, focused, linked”
- 18153 `interaction.routeChange.nextFocusAfter`, only ours (1): “Skip to main content, link, focused, linked, same page”
- 18153 `interaction.stateChanges`, only guidepup (3): “{"after": "About EPA, button, focused, expanded", "afterSource": "focu…” (134 characters); “{"after": "Environmental Topics, button, focused, expanded", "afterSou…” (166 characters); “{"after": "Environmental Topics, button, focused, expanded", "afterSou…” (217 characters)
- 18153 `structure.formFields`, only ours (2): “Carousel Page 1 (Current Slide), button”; “Carousel Page 2, button”
- 18153 `structure.headings`, only ours (1): “list, with 1 item, EPA Delivers Solutions to Reduce PFAS Exposure, hea…” (83 characters)
- 18153 `structure.links`, only ours (1): “list, with 1 item, Learn about efforts to reduce PFAS, link”
- 18153 `structure.lists`, only ours (1): “main landmark, list, with 1 item, EPA Delivers Solutions to Reduce PFA…” (98 characters)
- 18153 `transcript`, only ours (10): “Administrator Zeldin signed a Memorandum of Understanding with Mexico …” (91 characters); “decades-long Tijuana River sewage crisis.”; “link, Haitian Creole”; “link, Read more about the MOU”; “list, with 1 item, heading, level 2, U dot S. and Mexico Reach Agreeme…” (119 characters); “list, with 3 items, link, Explore drinking water resources”; “out of list, clickable, button, Carousel Page 1, button, Carousel Page…” (138 characters); “out of list, clickable, button, Carousel Page 1, button, Carousel Page…” (138 characters); “slide 1 of 4”; “slide 3 of 4”
- 18153 `transcript`, only guidepup (2): “slide 4 of 4”; “slide 5 of 4”
- 18155 `transcript`, only ours (1): “Honesty and Integrity. Our employees adhere to the highest standards o…” (97 characters)
- 18163 `interaction.formChanges`, only guidepup (1): “{"after": "", "baselineQuiet": true, "control": "banner landmark, King…” (165 characters)
- 18163 `interaction.routeChange.nextFocusAfter`, only ours (1): “Skip to main content, link, focused, linked, same page”
- 18164 `interaction.formChanges`, only ours (4): “{"after": "Research saves lives. Research feeds the world. Research he…” (413 characters); “{"after": "he", "baselineQuiet": true, "control": "Main site navigatio…” (185 characters); “{"after": "hel", "baselineQuiet": true, "control": "Main site navigati…” (186 characters); “{"after": "helps a", "baselineQuiet": true, "control": "Main site navi…” (190 characters)
- 18164 `interaction.routeChange.announced`, only ours (4): “Research saves lives. Research feeds the world. Research helps animals…” (230 characters); “he”; “hel”; “helps a”
- 18164 `interaction.routeChange.headingBefore`, only ours (1): “feeds the world”
- 18164 `interaction.stateChanges`, only ours (1): “{"after": "connects people.", "afterSource": "focus", "control": "togg…” (155 characters)
- 18164 `transcript`, only ours (8): “co”; “connects peo”; “connects peopl”; “insp”; “inspi”; “inspires ou”; “inspires our f”; “matt”
- 18170 `interaction.controls`, only ours (4): “Pause carousel, button”; “Search, combo box, collapsed, has auto complete, editable, opens list,…” (85 characters); “clickable, carousel controls, navigation landmark, Previous carousel c…” (94 characters); “clickable, main landmark, Next slide for prism Visual Nav list, button”
- 18170 `interaction.focusOrder`, only ours (6): “Departments , menu button, focused, collapsed, sub Menu”; “Next slide for prism Visual Nav list, button, focused”; “Services , menu button, focused, collapsed, sub Menu”; “Shop now The Holiday Shop, link, focused, linked”; “Shop now Top 100 plus gifts they’ll love, link, focused, linked”; “Walmart Homepage, link, focused, visited, linked, same page”
- 18170 `structure.formFields`, only ours (4): “Pause carousel, button”; “Search, combo box, collapsed, has auto complete, editable, opens list,…” (85 characters); “clickable, carousel controls, navigation landmark, Previous carousel c…” (94 characters); “clickable, main landmark, Next slide for prism Visual Nav list, button”
- 18170 `structure.graphics`, only ours (2): “clickable, main landmark, list, with 4 items, Cat in green cube bed an…” (159 characters); “clickable, main landmark, list, with 4 items, Decorated Christmas tree…” (174 characters)
- 18170 `structure.graphics`, only guidepup (1): “clickable, main landmark, list, with 4 items, Nintendo Switch console …” (191 characters)
- 18170 `structure.landmarks`, only ours (2): “Walmart Site-Wide, search landmark, Search, combo box, collapsed, has …” (121 characters); “clickable, carousel controls, navigation landmark, Pause carousel, but…” (73 characters)
- 18170 `structure.links`, only ours (8): “Shop now Skip the guessing, give a gift card, link”; “Shop now The Holiday Shop, link”; “Shop now Top 100 plus gifts they’ll love, link”; “banner landmark, Walmart Homepage, visited, same page, link”; “clickable, list, with 4 items, Shop now Festive pet picks from $4.97, …” (74 characters); “clickable, list, with 4 items, Shop now Stocking stuffers from $1.47, …” (74 characters); “clickable, list, with 4 items, Shop now The Holiday Shop, link”; “clickable, main landmark, list, with 13 items, Arts and Crafts, link”
- 18170 `structure.links`, only guidepup (1): “clickable, list, with 4 items, Shop now Top 100 plus gifts they’ll lov…” (77 characters)
- 18170 `structure.lists`, only ours (2): “main landmark, clickable, list, with 4 items, Nintendo Switch console …” (152 characters); “main landmark, clickable, list, with 4 items, Two children in matching…” (151 characters)
- 18170 `transcript`, only ours (24): “Loading complete”; “Tech, toys, beauty and more”; “The Holiday Shop”; “Top 100 plus gifts they’ll love”; “Walmart Site-Wide, search landmark, Search, combo box, collapsed, has …” (121 characters); “clickable, banner landmark, same page, link, Skip to Main Content”; “graphic, Holiday gift cards including Happy Holidays debit card, Starb…” (106 characters); “link, Auto”; “link, Baby”; “link, Beauty”; “link, Fashion”; “link, Home”; “link, Household”; “link, Personal Care”; “link, Pets”; “link, Shop now The Holiday Shop”; “link, Shop now Top 100 plus gifts they’ll love”; “link, Tech”; “link, Toys”; “link, Wellness”; “list, with 4 items, graphic, Nintendo Switch console box on stacked gr…” (126 characters); “list, with 4 items, graphic, Two children in matching festive pajamas …” (125 characters); “out of list, list, with 13 items, link, Grocery”; “visited, same page, link, Walmart Homepage”
- 18170 `transcript`, only guidepup (1): “list, with 4 items, graphic, Cat in green cube bed and dog in festive …” (127 characters)

#### In the second captures
- 18102 `interaction.routeChange.nextFocusAfter`, only ours (1): “Skip to main content, link, focused, linked, off screen, same page”
- 18102 `structure.headings`, only guidepup (2): “1 slash 3, grouping, $62.5 Billion in Financial Benefits in Fiscal Yea…” (94 characters); “clickable, 2 slash 3, grouping, Serving Congress and the Nation, headi…” (81 characters)
- 18102 `structure.lists`, only ours (1): “clickable, list, clickable, with 3 items, current, 1, 2, 3”
- 18102 `transcript`, only ours (1): “list, clickable, with 3 items, current, 1, 2, 3”
- 18102 `transcript`, only guidepup (1): “clickable, same page, link, Skip to main content”
- 18103 `interaction.routeChange.nextFocusAfter`, only ours (2): “Labs and Major Programs, button, focused, collapsed”; “Loading complete”
- 18103 `interaction.routeChange.nextFocusAfter`, only guidepup (1): “Shop, link, focused, linked”
- 18104 `dialogEvents`, only ours (1): “{"event": "dialogOpened", "focusMovedIn": true, "modal": true, "name":…” (133 characters)
- 18104 `dialogEvents`, only guidepup (1): “{"event": "dialogOpened", "focusMovedIn": true, "modal": true, "name":…” (132 characters)
- 18104 `interaction.formChanges`, only ours (1): “{"after": "", "baselineQuiet": true, "control": "banner landmark, Home…” (119 characters)
- 18104 `interaction.routeChange.announced`, only ours (1): “”
- 18104 `interaction.routeChange.headingAfter`, only ours (1): “Front page carousel, carousel, Front page carousel, heading, level 2”
- 18104 `transcript`, only guidepup (1): “blank”
- 18107 `interaction.focusContext.control`, only guidepup (1): “research plus innovation.”
- 18107 `interaction.focusOrder`, only ours (1): “research plus innovation.”
- 18107 `interaction.focusOrder`, only guidepup (1): “arts plus culture., section, focused”
- 18107 `structure.headings`, only guidepup (1): “campus plus university news.”
- 18107 `structure.landmarks`, only guidepup (1): “arts plus culture.”
- 18107 `structure.links`, only guidepup (1): “stories of impact.”
- 18107 `structure.lists`, only guidepup (1): “stories of impact.”
- 18107 `transcript`, only guidepup (1): “arts plus culture.”
- 18150 `interaction.formChanges`, only guidepup (1): “{"after": "visited, same page", "baselineQuiet": true, "control": "New…” (96 characters)
- 18150 `interaction.routeChange.announced`, only guidepup (1): “visited, same page”
- 18150 `transcript`, only guidepup (1): “list, with 2 items, same page, link, Home”
- 18151/search `interaction.formChanges`, only guidepup (1): “{"after": "crates dot io: Rust Package Registry", "baselineQuiet": tru…” (170 characters)
- 18151/search `interaction.routeChange.announced`, only guidepup (1): “crates dot io: Rust Package Registry”
- 18155 `interaction.formChanges`, only guidepup (1): “{"after": "", "baselineQuiet": true, "control": "banner landmark, clic…” (153 characters)
- 18155 `transcript`, only guidepup (3): “clickable, same page, link, Skip to main content”; “navigation landmark, clickable, list, with 6 items, button, collapsed,…” (76 characters); “out of region, blank”
- 18163 `interaction.formChanges`, only ours (1): “{"after": "", "baselineQuiet": true, "control": "banner landmark, King…” (165 characters)
- 18163 `interaction.routeChange.announced`, only ours (1): “”
- 18163 `interaction.routeChange.nextFocusAfter`, only guidepup (1): “Skip to main content, link, focused, linked, same page”
