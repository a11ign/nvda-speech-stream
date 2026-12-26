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
