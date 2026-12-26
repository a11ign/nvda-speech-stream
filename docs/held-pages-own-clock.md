# Held pages on a clock of their own: do our NVDA and guidepup agree? (A11-986)

## Fixed before the first job

This part, down to "The result", was committed before any job of this run, the smoke included, and is not edited by what
follows it. The pages, their `served` hashes, their boxes and the request body are in
`measure/results/held_pages_own_clock_design.json`.

**A held page answers whether the two readers agree, not what a visitor hears.**

### The question

A11-974 gave `match` by its committed rule, and it rested on one guidepup capture of 18170. Its hold let the page's timers
run in real time, so the two readers met different slides. screenreader-worker 0.30.19 gives a held page a clock of its
own (A11-985). Three of those pages are captured again with it.

### The captures

- **18107, 18164 and 18170, 8 captures of each backend a page**, 48 in all, one a job.
- **Boxes:** two a page, 4 captures of each backend on each (8 and 9, 10 and 12, 14 and 16). The backends alternate on each
  box, and a page's two boxes start with different backends. Should fewer than six be ready, each page has one box and takes
  all 8 there.
- **Body:** A11-974's, `frozenPage.holdTimers` true included.
- **Versions:** `@a11ign/screenreader-worker` 0.30.19 on trial for both backends, guidepup 0.41.1, our NVDA of run
  51856297007 (`measure/results/page_races_build.json`).
- **Page hashes** are A11-974's, checked before and after. A page whose hash changed leaves the result open.
- **A capture counts as held only by its `timersHeld` mark**, never by its request.

### The rule

`docs/twenty-pages.md`'s statistic and lines, unchanged: one page's rule, and the three figures over all pages with
relabelling within each page and box, through `measure/held_pages/own_clock.py`. `judge.py` cannot judge this run by itself:
it is fixed at six pages of one box each. Judged once, when every place is filled or its second try has ended.

**Void.** A capture whose `timersHeld` mark says `void: true`, or whose NVDA was not started fresh, is void. It is taken
again once, on the same box, and every void capture is listed with its backend. Captures of one page, box and backend are
numbered by order of submission. So where a first capture is void and taken again before the rest, its second try takes
pass 2 and the last capture submitted fills the place left over; `secondTry` in the output follows this numbering, and the
report names the real second try by job.

**No second captures of a failing page.** The ticket fixes 8 and says to judge once. So "no difference came back" is not
tested.

**Each capture left out in turn:** the captures that are left are relabelled, and the gap it leaves is not an empty place.

### The smoke, on one box, before any page

The released worker on box 10, pages 18100 and 18114 (screenreader-worker's `CLAUDE.md`, A11-707), once with each backend
with `frozenPage: {}` and once with each with `holdTimers: true`: four jobs, 8 captures. Every capture must be `done`, with
no `reportFocus timed out`, no `NVDA read ""`, no `structure-sweeps-skipped`, a transcript that is not empty and a focus
report; at least one page has headings or links. With the hold, also a `timersHeld` mark with `void: false` and
`clock.beforeReadingMs` 3000. `a11ign-gate-report` runs on all four (baseline `fj-20261224T112912Z-1ac520`); its
`CORRECTNESS: ok` is required for guidepup without the hold. **If any of the four fails, the run stops:** no page is
submitted and the box is put back.

### The first pair of each page

One capture of each backend of each page, on the page's first box; they count as pass 1. For each page the two are compared
for **the page state at the first input**: the transcript's lines for the moving part (the slogan on 18107, the carousel
slides on 18170, the typed text and the slides on 18164), and `clock.beforeReadingMs` 3000 in both. The page sees no input
while the transcript is read. **A different slide or slogan there on any page stops the run**, and the report says what
moved the page. A difference outside the moving part, or a slogan or slide that differs only later, is noted and the run
goes on. A void one is taken again once before comparing; void twice stops the run.

### Time

At most 2 hours of boxes, from the first smoke capture's start to the last compared capture's end. Nothing is submitted
that cannot end within it; what is dropped is an empty place, named. The 8 is not cut because a result looks settled.

### Outcomes

| outcome | when | for A11-933 |
|---|---|---|
| **match** | none of the three figures is at or below 1 in 60, no place is empty, and no single capture left out changes that | it can go to the person with a recommendation to switch, with what is not shown |
| **no match** | a figure is at or below 1 in 60, and stays so with any single capture left out | not yet: the report names each difference and its cause |
| **open** | the verdict changes with one capture left out, either way; or a place is empty, a page's hash changed, or a capture has no `timersHeld` mark | not yet: the report names what left it open |
| **stopped** | the smoke or the first pairs failed | not yet: the report says what failed |

## The first smoke, with worker 0.30.19: a fault of the worker

Written after the design above, which is unchanged. **No page was captured and nothing was judged.** This is not the design's
outcome `stopped` for the question: the ticket's
[Decision](https://linear.app/a11ign/issue/A11-986/do-our-nvda-and-guidepup-agree-when-the-held-page-runs-on-its-own)
(under "Decisions (Owner (Claude, delegated by the chairman), 2026-12-26)") says the fault is the worker's, that A11-988
(screenreader-worker) repairs it, and that the whole smoke is then repeated with that release, by the same rules.

Box 10, 2026-12-26, 04:46:17Z to 05:21:59Z, `@a11ign/screenreader-worker` 0.30.19 on trial (a11ign `0c3aea87`), our NVDA of run
51856297007. Pages 18100 and 18114.

| job | backend | hold | 18100 | 18114 |
|---|---|---|---|---|
| `fj-20261226T044617Z-02dc85` | guidepup | no | done | done |
| `fj-20261226T044618Z-28e1eb` | ours | no | done | done |
| `fj-20261226T044620Z-129299` | guidepup | yes | **void, `ceiling`** | done, not void |
| `fj-20261226T044621Z-377485` | ours | yes | **void, `ceiling`** | done, not void |

- **In all 8 captures:** `done`, no `reportFocus timed out`, no `NVDA read ""`, no `structure-sweeps-skipped`, 50 transcript
  lines, a focus walk, headings and links.
- **Held:** `clock.beforeReadingMs` was 3,000 in all four held captures. On 18100 both backends were void. The clock moved
  116,000 ms for 115 inputs (guidepup) and 117,000 ms for 116 (ours), 2,000 ms less than owed (3,000 + 1,000 an input) in
  each. No unprompted change is listed for either of 18100's first two documents.
- **The cause, as the Decision and A11-988 give it:** the route probe pressed a `target="_blank"` link, the captured page was
  hidden, and the page clock's move waits on real frames that a hidden page does not get. Both held records of 18100 carry
  `route timed out after 5000ms`, and neither record without the hold does.

`a11ign-gate-report` (`@a11ign/screenreader-fleet` 0.16.7, baseline `fj-20261224T112912Z-1ac520`) printed the same for each of
the four jobs:

```text
captures                 2   baseline   128
failed                   0   baseline     2
withStructure            2   baseline   128
allSweepsSkipped         0   baseline     0
emptyWithStructure       0   baseline     0
dialogAtStart            1   baseline     8
walk endings         {"left-page":1,"cap":1}
baseline endings     {"left-page":74,"stalled":26,"cap":28}
CORRECTNESS: ok
```

It does not read the `void` mark.

**Put back.** Box 10 was deployed without a trial and our NVDA removed, and its drift record re-taken at 05:28:12Z.
`fleet:status` then read, of the 11 boxes that answered (2 to 5 stay off), box 10 `ready` on `e0750baae1d7c498` and no trial:

```text
fleet on the manifest — Windows: 26300.9711; Edge: 156.0.4314.42; NVDA: 2026.3.2; Worker code: e0750baae1d7c498; Display: 1920x1080; all 11 boxes that answered
```

A guidepup capture of 18106 on it afterwards, `fj-20261226T052900Z-3674b4`, was `done` on that code.

## The version from here on: 0.30.20

Written before the first job with it. A11-988 is released as `@a11ign/screenreader-worker` 0.30.20
(screenreader-worker #227), and by the Decision above **0.30.20 takes the place of 0.30.19 in the design**, for the smoke and
for every compared capture; `worker` in the design file says so. Nothing else in the design changes: the pages, the boxes,
the rule, the smoke's rules and the outcomes are as committed first. The 2 hours of boxes start again with this smoke.

## The first pairs, with 0.30.20: our NVDA could not read 18164

**No page was judged and nothing is shown either way about whether the two readers agree.** The ticket
[A11-990](https://linear.app/a11ign/issue/A11-990) repairs this; its "Decisions (Owner (Claude, delegated by the chairman),
2026-12-26)" say it blocks this comparison, which is taken up again afterwards. So this is not the design's outcome `stopped`
for the question. The 42 other captures were not submitted.

`measure/results/held_pages_own_clock_first_pairs.json` holds what was found, with no page text.

**The repeated smoke passed.** Box 10, 06:54Z to 07:29Z: `fj-20261226T065411Z-249fe0` (guidepup), `fj-20261226T065413Z-0ae85d`
(ours), `fj-20261226T065414Z-32e670` (guidepup, held), `fj-20261226T065416Z-163994` (ours, held). All 8 captures met the
smoke's list, the four held ones with `void: false` and `beforeReadingMs` 3,000, and `a11ign-gate-report` read
`CORRECTNESS: ok` for each job.

**The first pairs.**

| page | box | guidepup | ours | transcripts | clock before reading |
|---|---|---|---|---|---|
| 18107 | 8 | `18e5f5` done, 429 s | `08fbd8` done, 247 s | equal, 48 lines | 3,000 ms in both |
| 18164 | 10 | `1f6016` done, 317 s | `3202ff` **failed**, taken again as `26a034`, **failed** | not compared | 3,000 ms in all three |
| 18170 | 14 | `037417` done, 396 s | `241047` done, 259 s | equal, 51 lines | 3,000 ms in both |

On 18107 and 18170 the two readers met the same slogan and the same slides at the first input. That is one capture of each
and says nothing about the rule.

**What failed.** Both of ours on 18164 ended with `own-nvda-no-document` ("NVDA has no document"), before any key was pressed
on the page. Their `timersHeld` marks say `void: false` and give the page's own document as `hidden: true`; the first
document of guidepup's 18164, and of the four captures of 18107 and 18170, is `hidden: false`. In A11-974 (worker 0.30.17,
the same box and page) ours read 18164 in 6 of 6. What hides the page is A11-990's to find.

**Versions and boxes.** `@a11ign/screenreader-worker` 0.30.20 on trial (a11ign `ffce580b`), guidepup 0.41.1, our NVDA of run
51856297007. Boxes 8, 9, 10, 12, 14 and 16 on trial; compared captures ran on 8, 10 and 14. The three pages' `served` hashes
were the design's afterwards.

**Put back**, 07:58Z: the six boxes deployed without a trial, our NVDA removed, drift recorded. `fleet:status` then read, with
no trial (2 to 5 stay off):

```text
fleet on the manifest — Windows: 26300.9711; Edge: 156.0.4314.42; NVDA: 2026.3.2; Worker code: e0750baae1d7c498; Display: 1920x1080; all 11 boxes that answered
```

A guidepup capture of 18106 on each afterwards was `done` on that code: `fj-20261226T075836Z-067204` (box 8),
`fj-20261226T075836Z-2482c0` (box 9), `fj-20261226T075837Z-06fb99` (box 10), `fj-20261226T075837Z-252a12` (box 12),
`fj-20261226T075838Z-06090d` (box 14), `fj-20261226T075838Z-23fb1f` (box 16).

## One more rule, added before any further capture

Written after the sections above and before any capture that follows them, by the ticket's
[Decision](https://linear.app/a11ign/issue/A11-986/do-our-nvda-and-guidepup-agree-when-the-held-page-runs-on-its-own)
(under "Decisions (Owner (Claude, delegated by the chairman), 2026-12-26)", the one that names A11-990). The comparison is
taken up again on the worker release that carries A11-990's recording of when a page turns hidden.

- **A capture of ours that ends in `own-nvda-no-document`, or whose page is hidden, counts against our reader.** It is not
  void and is not taken again to replace it. "Its page" is the first document of its `timersHeld` mark; a later document may
  be hidden by a tab the page itself opened.
- **The four failed attempts on 18164 of 07:36Z to 07:58Z stay as failures of our reader on 0.30.20**: two captures
  (`fj-20261226T073626Z-3202ff`, `fj-20261226T074904Z-26a034`), each with one retry inside the worker. guidepup failed none.
- **The first new one is saved with its recording**, and a ticket is opened for it that names A11-990.
- **The report states how many captures of each reader failed**, whatever the verdict on the words is.

How this run applies it, which the Decision does not spell out: `own_clock.py` leaves such a capture's place empty, so no
second try of another capture can fill it; `verdictOnWords` is the verdict of the three figures over what was read, and
`outcome` is **no match** wherever a capture counted against ours. A first pair in which ours counts against does not stop
the run, because the report has to count both readers' failures over the captures; that page's state at the first input is
then read from the first captures of it that both readers finished.

## The version from here on: 0.30.21

Written before any capture with it. screenreader-worker
[0.30.21](https://github.com/a11ign/screenreader-worker/releases/tag/v0.30.21) carries
[#228](https://github.com/a11ign/screenreader-worker/pull/228), A11-990's recording of why a held page was hidden when our
NVDA gets no document. The design's `worker` is now 0.30.21, so the smoke and the first pairs are taken again; the 0.30.20
captures stay above as what that version did and are not judged with the new ones.

**The recording's window script was not run on a box before the smoke.** The ticket's Decision asks for one run of it on box
10's desktop by a way the fleet's commands already offer, and names what to do if there is none. There is none: a fleet job
only takes captures, and `tasks/run-interactive.yml` is a step inside the provisioning and display playbooks, with their own
fixed commands. No playbook was written for it and the box was not changed by hand. So the script has still never run on
Windows, and the first `noDocument` mark, if one comes, is read with that in mind: `windows.ok: false` would be the script's
fault and says nothing about the page.

## The captures wait for A11-993

No capture was taken with 0.30.21: the smoke was not run, and the one deploy of it to box 10 was refused at the lease, so
nothing was started. The ticket's [Decision](https://linear.app/a11ign/issue/A11-986/do-our-nvda-and-guidepup-agree-when-the-held-page-runs-on-its-own)
(under "Decisions (Owner (Claude, delegated by the chairman), 2026-12-26)", the last one) stops the comparison until A11-993
is done. Its reading of the two failed captures on 18164, **very likely and not yet proven**: the box had been without input
for 6 min 52 s and 6 min 16 s, an idle box turns its display off, Edge then hides the page, and our NVDA sends no operating
system input that would wake it, where guidepup's key presses do. A11-993 proves it and fixes it on the boxes. Until it has,
the four failed attempts stay as failures of our reader with no proven cause.

## The cause is proven and fixed; the captures go on

Written before the smoke with 0.30.21. A11-993 ([control#236](https://github.com/a11ign/control/pull/236)) read the display
timeout on AC (5 minutes), showed our NVDA failing on 18164 after 11.5 idle minutes and reading straight after a guidepup
capture, and set the timeout to never; after that our NVDA read 18164 after at least 10 idle minutes, 3 times of 3, with
worker 0.30.21 on box 10. So the four failed attempts of 07:36Z to 07:58Z have their cause, a display turned off on an idle
box, and they stay as failures of our reader, as the ticket's Decision says.

The boxes of this run therefore differ from those of the 0.30.20 captures in one setting: the display stays on. It is the
same for both readers. The counting rule above is unchanged.

## The result

With worker 0.30.21, from 15:21Z to 17:03Z on 26 December 2026. The figures of the judged run are in `measure/results/held_pages_own_clock.json`; the smoke, the first pairs' line counts,
the times of the run and the retries were read from the fetched jobs named below and in that file.

**A held page answers whether the two readers agree, not what a visitor hears.**

### The verdict

**`match`, by the committed rule.** All 48 places are filled. None of the three figures over the three pages is at or below
1 in 60:

| figure | observed | chance of this or more if both were the same |
|---|---|---|
| ours against guidepup, less guidepup against itself | 0.0906 | 0.327 |
| values only guidepup gave | 7 | 0.143 |
| values only ours gave | 4 | 0.426 |

**With each single capture left out in turn it stays `match`, 48 times of 48.** A11-974's `match` did not survive this.

**Captures that failed, per reader**

| worker | guidepup | ours | what they were |
|---|---|---|---|
| 0.30.21, the judged run | 0 of 24 | 0 of 24 | none void, none with a hidden page, no retry inside the worker |
| 0.30.21, the smoke | 0 of 4 | 0 of 4 | |
| 0.30.20, not judged | 0 | **2 captures, 4 attempts** | 18164, `own-nvda-no-document`, the display off (A11-993) |

The four attempts count against our reader, as the ticket's Decision says. A11-993 fixed them by a setting of the box, not of
our reader: **ours still sends no operating system input, so it needs a box whose display stays on, where guidepup wakes it.**

**The first pair of each page** read the same transcript line for line: 48 lines on 18107, 51 on 18164 and 51 on 18170, so
the same slogan and the same slides, with `clock.beforeReadingMs` 3000 in both.

### Per page: the values only one side gave

**No value was in most captures of one side and none of the other**, so none is traced to the page or to the reader. The
highest is 3 of 8. A page alone is judged by one page's rule, which is stricter than the verdict above.

**18107: `match`.** No value from one side only.

**18164: `no match` as one page.** Both values are ours only.

| field | what | captures |
|---|---|---|
| `structure.links` | the headline link about VR and firefighters, alone on its line | 2 of 8 |
| `transcript` | "clickable" in front of the skip navigation line | 1 of 8 |

**18170: `no match` as one page.**

| field | what | only | captures |
|---|---|---|---|
| `interaction.controls` | a "Play carousel" button | guidepup | 2 of 8 |
| `interaction.formChanges` | the skip link's route change, ending in nothing said | ours | 1 of 8 |
| `interaction.formChanges` | the same, ending in "visited" | guidepup | 3 of 8 |
| `interaction.routeChange.announced` | nothing said | ours | 1 of 8 |
| `interaction.routeChange.announced` | "visited" | guidepup | 3 of 8 |
| `interaction.routeChange.nextFocusAfter` | the home link, said as visited | guidepup | 1 of 8 |
| `structure.formFields` | "Play carousel" | guidepup | 2 of 8 |
| `structure.landmarks` | the carousel controls with "Play carousel" | guidepup | 2 of 8 |
| `transcript` | "button, unavailable, Previous carousel card" | guidepup | 2 of 8 |

### How long each side took

Median seconds of one capture:

| page | guidepup | ours |
|---|---|---|
| 18107 | 430 | 245 |
| 18164 | 318 | 193 |
| 18170 | 393 | 259 |
| all 48 | 393 | 245 |

Over the 24 pairs: 9,059 s against 5,533 s, so ours took **39% less**.

### What is still not shown

- **24 of the 64 pages of the primary round have been compared**: A11-933's own four and 20 of the pool of 60. **40 have
  not**: 12 government, 10 app-like, 7 education, 6 commerce and 5 news pages. These three are among the 20, two education and
  one commerce.
- **Held pages:** A11-974 held six pages, and three of them were held again here. No page that is not
  held, so nothing about what a visitor hears on a moving page: `docs/twenty-pages.md` found `no match` there.
- **Pages longer than 50 lines and live pages**: only saved copies, 50 lines read.
- **Lazy content that a scroll handler's own timer brings in** is not loaded with the hold on, on either side.
- **"No difference came back" is not tested**: no second captures of a page that did not match as one page.
- **The recording's window script (A11-990) has never run on Windows.** No capture here needed it.

**For A11-933:** it can go to the person with a recommendation to switch, with what is listed above, and with the need for a
box whose display stays on. **The switch is the person's.**

### The run

- **Versions.** screenreader-worker 0.30.21 on trial (a11ign `0c257ab0`), guidepup 0.41.1, our NVDA of run 51856297007. One
  worker code, `60c1d3bf694c0dc5`, in all 48. Every capture has its `timersHeld` mark with `void: false`.
- **Smoke** (box 10): `fj-20261226T152155Z-2ae0b4`, `…152157Z-09ccb8`, `…152158Z-32c1c1`, `…152200Z-160b1a`. 8 of 8 passed
  the list above; `a11ign-gate-report` read `CORRECTNESS: ok` on all four.
- **Boxes and time.** 8, 9, 10, 12, 14 and 16. From the smoke's start to the last compared capture's end, 1 h 41 min.
- **Put back.** Deployed without a trial, our NVDA removed, drift recorded. `fleet:status` read "fleet on the manifest",
  worker code `e0750baae1d7c498`, on the 11 boxes that answered; boxes 2 to 5 stay off. A guidepup capture of 18106 on each
  box used was done on that code: `fj-20261226T171002Z-0c4882`, `…171002Z-2e20eb`, `…171003Z-2161f9`, `…171004Z-07ea08`,
  `…171004Z-2b33e5`, `…171005Z-1443ca`.
