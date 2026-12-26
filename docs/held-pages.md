# Held pages: do our NVDA and guidepup agree on a moving page that stands still? (A11-974)

## Fixed before the first capture

This part, down to "The result", was committed before any capture of this run and is not edited by what follows it.
The pages, their `served` hashes, their boxes and the request body are in `measure/results/held_pages_design.json`.

**A held page answers whether the two readers agree, not what a visitor hears.**

### The question

A11-969's verdict (no match) rests on 81 values only ours gave, 79 of them on four pages that move by script. The two
readers look at those pages at different moments. Here the page's script timers are held (`frozenPage.holdTimers`,
screenreader-worker 0.30.17), in the browser and for both backends alike, so the moment should no longer matter.

### The captures

- **18164, 18107, 18153 and 18170, 6 captures of each backend; 18106 and 18142 as guards, 4 of each.** 64 captures, one a
  job, alternating, each page on one box. Which backend goes first takes turns over the pages. 18164 is submitted and read
  first.
- **Versions.** `@a11ign/screenreader-worker` 0.30.17 on trial for both backends, guidepup 0.41.1, our NVDA of run
  51856297007 (`measure/results/page_races_build.json`).
- **Page hashes** are A11-969's, checked before and after. A page whose hash changed is not judged.
- **A capture counts as held only by its `timersHeld` mark**, never by its request. After the first capture on each box its
  mark must show something parked, and ours a `documentFocus`; otherwise what is queued is cancelled on every box.
- **Before the other boxes**, the released worker is smoked on one box (pages 18100 and 18114), as screenreader-worker's
  `CLAUDE.md` asks.

### The rule

`docs/twenty-pages.md`, unchanged, through `together.compare` with 6 pages in place of 20: one page's rule, the second
capture of a failing page, the three figures over all pages, void and failed captures. The second captures of a failing page
belong to the rule, but only when they can end inside the hour; probably none can, and the report then says that "no
difference came back" was not tested.

**One hour of captures**, from the first capture's start to the last one's end. Nothing is started that cannot end within
it: it is cancelled and its place named. The counts are not cut because a result looks settled.

### What each outcome means

| outcome | it means |
|---|---|
| **match** | The two stacks read alike. What is left on moving pages is the moment of looking, which guidepup does not repeat either: two of its own captures of 18107 gave the same transcript in 3% of pairs. |
| **no match** | Each difference is named with its times and NVDA's own events. It is a real difference of ours, hidden until now by the movement, **unless** the mark shows an unprompted change of text before it was read. Then the page was not still, and that difference is not explained. |
| **open** | A place is empty because the hour ended or a second try failed, or a capture carries no `timersHeld` mark. The rule itself calls an empty place no match; the report prints that, says so if the empty place alone caused it, and gives the figures over what was captured. |

One page's no match is often chance at these counts. The three figures over all six decide.

### Also reported

- For each page, how often two captures of guidepup gave the same transcript (the whole of it, line by line), two of ours,
  and one of each, **held** (this run) and **not held** (A11-969's counted captures, both sets).
- The split of the 81 values only ours gave by page, rebuilt from A11-969's first set.
- What the hold parked on each page, and every unprompted change.
- 18164 first: the Owner's second look (2026-12-25, chosen after seeing the data, so it guides and decides nothing) found
  22 values only ours gave there, 9.0 by chance.

## The result

### In plain words

**A held page answers whether the two readers agree, not what a visitor hears.**

- **18107 reads the same when it is held.** 36 of 36 pairs of one capture of each gave the same transcript; not held it was
  1 of 144 (1%). 18153 went from 12% to 36 of 36.
- **By the rule fixed beforehand the result is `match`.** All 64 places are filled and none of the three figures over the
  six pages reaches 1 in 60.
- **That `match` rests on one capture.** Looked at afterwards, so it decides nothing: without one guidepup capture of 18170,
  in which the page did not stand still in a later document, "values only ours gave" goes from p 0.506 to p 0.001, past the
  line. Leaving out any other single capture leaves every figure above it.
- **18170 still differs.** 4 of our 6 transcripts hold a carousel slide (pet toys) that none of guidepup's six gave. The
  page's own marks show that it changed on ours and not on guidepup's five ordinary captures, so this is not evidence about
  the reader either way.

**What is not shown.**

- **No second captures were taken**, so "no difference came back" was not tested. The rule asked for them on 18106, 18107,
  18164 and 18170 (8 a side); none could end inside the hour.
- **Six pages only**, four of them moving.
- **The hold does not stop timers that start after input.** A key or a focus lets a timer run, and each side gives its
  input at its own pace, so a held page can still be in two states by the time the two reach the same place.
- Ours read later than guidepup (first reading key 8.5 s after `documentReady`, guidepup 3.1 s). The hold is meant to make
  that not matter; on 18170 it did not fully.

### The figures over all six pages

| figure | observed | chance of this or more if both were the same | decides no match (1 in 60 or less) |
|---|---|---|---|
| ours against guidepup, less guidepup against itself | 0.1192 | 0.37765 | no |
| values only ours gave | 22 | 0.50637 | no |
| values only guidepup gave | 54 | 0.05926 | no |

Pages with no match: 4 (18106, 18107, 18164, 18170), expected by chance 4.0. It decides nothing.

### How often two captures gave the same transcript

"Held" is this run. "Not held" is A11-969's counted captures, both sets (`measure/results/held_pages.json`).

| page | captures a side, held / not held | two of guidepup, held / not | two of ours, held / not | one of each, held / not |
|---|---|---|---|---|
| 18107 | 6 / 12 | 100% / 3% | 100% / 2% | 100% / 1% |
| 18153 | 6 / 12 | 100% / 55% | 100% / 5% | 100% / 12% |
| 18164 | 6 / 12 | 47% / 100% | 100% / 68% | 67% / 83% |
| 18170 | 6 / 8 | 20% / 4% | 27% / 11% | 0% / 0% |
| 18106 (guard) | 4 / 4 | 100% / 100% | 50% / 100% | 75% / 100% |
| 18142 (guard) | 4 / 4 | 100% / 100% | 100% / 100% | 100% / 100% |

**The split of A11-969's 81 values only ours gave**, rebuilt from its first set by `judge.py`: 18170 32, 18153 25, 18164 18,
18107 4, 18102 1, 18104 1, the other six 0. It is the ticket's split.

**The same figure held, by page:** 18170 16, 18106 4, 18107 2, 18142, 18153 and 18164 0.

### 18164 first

What stood out there when it was not held (22 values only ours gave, 9.0 by chance, both sets pooled) is gone: **held,
ours gave no value on 18164 that guidepup did not.** The page still fails its own rule, the other way round: two values only
guidepup gave.

- `transcript`, the line "clickable, Skip navigation, ..." : guidepup 2 of 6, ours 0 of 6. guidepup read the start of the
  transcript between 3.1 s and 24.2 s after `documentReady` (medians of its read), ours between 8.5 s and 16.3 s.
- `structure.links`, one link about VR training for firefighters: guidepup 1 of 6, ours 0 of 6, in the sweeps that end
  about 72 s after `documentReady` for guidepup and 41 s for ours.
- One of guidepup's captures (`1f8580`) shows 5 unprompted changes of the typed text (`span#typedText`) before its read
  ended. By the design, that capture's difference is not explained. The other capture with the "Skip navigation" line lists
  no text change. guidepup keeps no record of NVDA's events, so what it heard cannot be traced further.

### What still changed after the hold, on each side

Unprompted changes (not within 1 s of an input), from each capture's `timersHeld` mark
(`measure/results/held_pages_changes.json`). A mark lists only the first 20 of each document, so **text changes are a lower
bound** wherever changes were not listed.

| page | side | captures with a change | changes a capture | captures with a listed text change (before the read ended) | most changes not listed in one capture |
|---|---|---|---|---|---|
| 18164 | guidepup | 6 of 6 | 45 to 50 | 1 (1), `span#typedText` | 30 |
| 18164 | ours | 6 of 6 | 55 to 57 | 0 | 25 |
| 18107 | guidepup | 6 of 6 | 21 to 67 | 0 | 46 |
| 18107 | ours | 6 of 6 | 188 to 204 | 6 (0), `span.fade-text` | 180 |
| 18153 | guidepup | 0 of 6 | 0 | 0 | 0 |
| 18153 | ours | 6 of 6 | 4 to 28 | 0 | 4 |
| 18170 | guidepup | 6 of 6 | 4 (five captures), 7332 (one) | 1 (0) | 7308 |
| 18170 | ours | 6 of 6 | 61 to 71 | 0 | 41 |
| 18106 | both | 0 | 0 | 0 | 0 |
| 18142 | guidepup | 4 of 4 | 26 | 0 | 6 |
| 18142 | ours | 4 of 4 | 41 | 0 | 21 |

**A change that is not a change of text can still change what is read.** On 18170 all six of ours list `aria-hidden` and
`inert` changes on the carousel's items 20 to 26 s after the hold, inside each one's read. None of guidepup's five ordinary
captures lists one. The design's exception names changes of text only, so by its letter these explain nothing; we report
them because they hide and show slides.

### Each remaining difference

Per-page rule: 18142 and 18153 match, every field alike. The other four do not. Times are medians after `documentReady`:
read (guidepup 3.1 to 23-24 s, ours 8.5 to 15-16 s), then the sweeps that give `structure.*` (the last ends: guidepup 85 to
145 s, ours 43 to 70 s), then the walk that gives `interaction.focusOrder` (end: guidepup 187 to 314 s, ours 89 to 151 s).
NVDA's events exist for ours only (`ownNvdaRecord`). Every one of ours found its browse buffer `ready` and its quiet wait
ended `quiet` (6.0 s; one capture of 18164 7.5 s). Not held (A11-969) it had run to its 12 s ceiling in every capture of
18107 and 18170, 11 of 12 of 18164 and 7 of 12 of 18153.

**18107** (guidepup 6, ours 6)

- `interaction.focusOrder`: **one stop of 127 differs, index 28** (counting from 0), a slogan that rotates. Ours "stories of
  impact." 6 of 6; guidepup "campus plus university news." 4 and "research plus innovation." 2. In the first document,
  which is the one walked (`walkStartReload`: not reloaded), one-shots that ran after input are 3 in all six of ours and 6
  in all six of guidepup's, and parked chains 2 against 5 or 6. The counts are for the whole capture, not for that stop.
  **That timers started after input moved the slogan further on before guidepup's slower walk reached it is our reading of
  these counts, not something recorded.** No capture keeps the page's own text at that stop, so it cannot be shown to equal
  what was spoken. Ours's record there: NVDA spoke from a focus event, the object named "stories of impact.".
- `structure.graphics`, `headings`, `landmarks`, `links`: a rotating slogan ("arts plus culture.", "campus plus university
  news." and others) that 1 or 2 of guidepup's six captures met in a sweep, and one heading ours gave once. guidepup's sweeps end about twice as late, so they meet more
  of the rotation.

**18170** (guidepup 6, ours 6): 61 values in 11 fields.

- **The carousel** (`transcript`, `structure.graphics`, `links`, `lists`, `focusOrder`). The difference is mostly in what the
  transcript's lines fell on. Captures whose transcript holds each, guidepup / ours: the pet toys slide ("Cat in green cube
  bed ...") 0 / 4; "The Holiday Shop" 1 / 6; the gift card slide ("Skip the guessing ...") 1 / 4; "Toys, clothes and more"
  and "A universe of epic gear" 5 / 0. The sweeps and the focus walk met several of the same slides on both sides (the
  Holiday Shop link: `links` 6 / 2, `focusOrder` 5 / 6), and several values counted as different are one line with and
  without the prefix "clickable, list, with 4 items". Ours read the pet toys line from the browse cursor (a `downArrow`,
  `from.how: caret`, a link) 14.6 s after its first key: it was in NVDA's buffer, not spoken by an event. The carousel goes
  with the `aria-hidden` and `inert` changes above. What starts them on ours and not on guidepup's side is **not
  established**.
- **The rest** (`dialogEvents`, `interaction.controls`, `focusContext.control`, `stateChanges`, `structure.formFields`,
  `landmarks`, part of `links`, `lists`, `focusOrder` and `transcript`): given by 1 or 2 of guidepup's six and by none of
  ours. Most of guidepup's values here come from the one capture below.

**18106** (4 and 4): one capture of ours (`145dc3`) reads the search field ("edit, Enter your keywords") in `transcript`,
`controls` and `formFields`, and "clickable, same page, link, Skip to main content" in `transcript`; the others do not. No change after the hold is listed on either side. Once of four, on a guard that was
alike in every capture not held; not explained.

**18164**: above.

### Where the values only guidepup gave come from (looked at afterwards)

`measure/held_pages/afterwards.py`, written after the result was known. It decides nothing.

| page | values only guidepup gave | from captures (job's last part: how many of them) |
|---|---|---|
| 18170 | 45 (34 from one capture only) | `336088`: 36, `2942f4`: 11, `3772d6`: 11, `32bb40`: 10, `056fba`: 10, `081023`: 10 |
| 18107 | 7 (4 from one capture only) | `387c2f`: 4, `3ad5cf`: 3, `335841`: 2, `309da6`: 1, `092e38`: 1, `18734b`: 1 |
| 18164 | 2 | `28ad20`: 2, `1f8580`: 1 |

**One capture, `fj-20261226T013227Z-336088` (guidepup, 18170).** Its first document, the one read, had 4 changes. A later
one reached the hold's 10 s `ceiling` with timers still running and lists 7,328 changes (7,332 in the capture, 7,308 of them
unlisted); it parked 1,768 chains where the others' are far fewer. So that capture was not held still throughout.

| | with it | without it |
|---|---|---|
| values only guidepup gave | 54, p 0.059 | 20, p 0.117 |
| values only ours gave | 22, p 0.506 | **35, p 0.001** (past the line) |
| ours against guidepup, less guidepup against itself | 0.119, p 0.378 | 0.642, p 0.027 |

It moves "only ours" because that capture gave values that ours also gave and no other guidepup capture did.

### The run

- **Captures.** 64 places filled, no capture failed or void, no second try. From 01:31:20Z to 02:32:17Z on 2026-12-26.
- **The hour was extended to 02:55Z for one place.** The last guidepup capture of 18107 (`fj-20261226T013155Z-174e6b`)
  could not end by 02:31Z and was cancelled. The Owner (Claude, delegated by the chairman) then extended the hour for that
  place alone, before any capture was judged, because the hour was a limit on cost and one empty place
  would have left the whole result open
  ([the ticket](https://linear.app/a11ign/issue/A11-974/do-our-nvda-and-guidepup-agree-on-a-moving-page-that-is-held-still-79),
  "Decisions (Owner (Claude, delegated by the chairman), 2026-12-26)"). It ran as `fj-20261226T022330Z-335841`, same box
  and settings, and ended 02:32:17Z.
- **Held.** Every capture carries a `timersHeld` mark with timers parked. Empty pages (a route change that found no link)
  were met on 18107 and 18142 by every capture of both, as in A11-969.
- **Versions.** screenreader-worker 0.30.17 on trial (a11ign `ded1d6d9`), guidepup 0.41.1, our NVDA of run 51856297007.
  Page hashes as A11-969's, before and after.
- **Boxes.** 8 (18107), 9 (18153), 10 (18164), 12 (18142), 14 (18170), 16 (18106). Smoke of the released worker on box 10
  first: `fj-20261226T011214Z-13804e`, `CORRECTNESS: ok`.
- **Jobs.** Every capture's job is in `held_pages.json` (`captures`).
- **Two faults in `judge.py` that this run did not reach** (no second captures, no page left unjudged): with `--again`, a
  difference's "x of y" counts both sets while its values come from the first; with `--not-judged`, the outcome reads
  `open`. They are not fixed, because the ticket's Decision of 2026-12-26 says nothing else in the judge changes.
- **Time saved by ours** over these pages: 46%.
- **Put back.** Deployed without a trial, our NVDA removed, drift recorded; `fleet:status` read "fleet on the manifest",
  worker code `e0750baae1d7c498` on the 11 boxes that answered, no trial; boxes 2 to 5 stay off.
  A guidepup capture of 18106 on each box afterwards, each done on that code: `fj-20261226T023922Z-31cdd4` (box 8), `fj-20261226T023923Z-164a61` (box 9), `fj-20261226T023923Z-364ce7` (box 10), `fj-20261226T023924Z-234c09` (box 12), `fj-20261226T023925Z-045ca7` (box 14), `fj-20261226T023925Z-24bbe8` (box 16).

### For the Owner

Nothing is switched and guidepup stays. A held page shows the two readers can give the same transcript on 18107 and 18153,
where they almost never did before. It does not settle 18170, and the `match` there is too thin to decide a switch on.
