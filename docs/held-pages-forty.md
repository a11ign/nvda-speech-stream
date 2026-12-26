# The 40 pages not compared yet: do our NVDA and guidepup agree? (A11-1005)

## Fixed before the first job

This part, down to "The result", was committed before any job of this run and is not edited by what follows it. The pages,
their `served` hashes, their boxes, the order on each and the request body are in
`measure/results/held_pages_forty_design.json`, which `measure/held_pages/forty_pages.py design` wrote.

**A held page answers whether the two readers agree, not what a visitor hears.**

### The question

A11-986 gave `match` on three held pages. 40 of the 64 pages of the primary round had not been compared: 12 government, 10
app-like, 7 education, 6 commerce and 5 news. These are all of them, compared before any box is switched to our NVDA.

### The captures

- **Pages:** the 64 of the primary round that the page server serves, less the 20 of `twenty_pages_design.json` and A11-933's
  own four (18117, 18135, 18174, 18182). Each page's `served` hash in `serve.json` is checked before the first job and
  after the last. A page whose hash changed leaves the result open.
- **2 captures of each backend a page, 160 in all, all of a page on one box**, one a job. The order on a page is guidepup,
  ours, ours, guidepup, and ours, guidepup, guidepup, ours on every other page of a box.
- **Boxes 6 to 13**, the longest page first on the box with the least work. 14 and 16 are left to other tickets, 2 to 5 stay
  off.
- **Body and versions: A11-986's.** `steps` 50, `frozenPage.holdTimers` true, `@a11ign/screenreader-worker` 0.30.21 on trial
  for both backends (a11ign `0c257ab0`), guidepup 0.41.1, our NVDA of run 51856297007. 0.30.22 is out and is not used.
- **A capture counts as held only by its `timersHeld` mark**, never by its request.

### How many captures

2 of each is the fewest that can be judged: one of guidepup gives no figure for guidepup against itself. A simulation made
while planning (the three figures over 40 pages, pages and captures drawn from kept runs, 200 runs a cell) added to ours a
difference as large in each varying field as guidepup's own disagreement there. With 2 captures a side the verdict was
`no match` in 85% to 99% of runs, against 4% to 6% with no difference added; with half that difference, in 65% to 91%. It
assumes that these 40 pages vary as the pages of the kept runs do and that ours differs on every page that varies. **A fault
on one page only does not show in the verdict**; the table of one-sided values is what can catch it.

### The rule

`measure/held_pages/own_clock.py` as merged with A11-986, unchanged: the three figures over all pages with relabelling
within each page, each at 1 in 60, the outcomes `match`, `no match` and `open`, and each capture left out in turn.

- **Void or failed:** one second try on the same box.
- **A capture of ours with no document or a hidden page** gets none and makes the outcome `no match`, as in A11-986.
- **No early stop for a result.** 2 is already the fewest. Only time stops the run.

**A page one reader cannot read** leaves an empty place, so the outcome is `open` by the rule, and stays so. 18116 may be
one: guidepup hit the 520 s hard timeout on it twice in the gate (`fj-20261226T132255Z-1f3d55`, `steps` 600; this run asks
for 50). The report then gives: the outcome `open`, naming the page and the reader that failed on it; beside it
`verdictOnWords`, the same three figures over everything that was read, and whether any capture left out changes it; and what
would close it. No second round is run.

### The first pair on each box

No four-arm smoke: the same release passed it on box 10 on 26 December (A11-986). The first page of each box is captured
once with each backend; these are compared captures. Only their state is looked at, never their words. A box passes when
both are `done` with worker code `60c1d3bf694c0dc5`, a `timersHeld` mark with `void: false` and `clock.beforeReadingMs`
3000, a transcript that is not empty and a focus report.

| found | then |
|---|---|
| a box passes | go on with it |
| a failure or void that is the page's (`ceiling`, the hard timeout) | the page's second try later; the box goes on |
| another worker code, no mark, or an empty transcript | drop the box. Its pages move whole to the other boxes, in an addendum below that is pushed before they run |
| the same fault on half the boxes or more | stop, put back, report what failed |

Then all the others, every page's first capture of each backend before any page's second.

### Time

At most 3 hours from the first compared capture's start to the last one's end. The longest box is estimated at 94 minutes.
Nothing is submitted or left queued that cannot end within it (10 minutes for guidepup, 6 for ours). What is dropped is an
empty place, named.

### What the report gives beside the verdict

`forty_pages.py readers` writes `measure/results/held_pages_forty_readers.json`: for each backend every failed, void,
hidden or no-document capture, first and second tries (hidden is counted for guidepup too; it changes no rule); the values
both captures of one reader gave and neither of the other; how many values were given by exactly 2 of a page's 4 captures,
a third of which land on one side by chance alone; and the time saved by page kind. A page one reader never read is left out
of the one-sided list and named. **A value guidepup gave both times and ours never is a fault of ours**, named as one unless
there is evidence that the page or the box caused it.

### After the run

Every box is put back whatever the outcome: a deploy with no trial, our NVDA removed, drift recorded, one guidepup capture of
18106 on each of boxes 6 to 16 by name, and `fleet:status` read to show all 11 on the manifest.

## The first pairs' state, written before the other 144 jobs

Read at 18:19Z on 26 December from the 16 first captures' states, not their words. No box was dropped.

- **Every finished capture** had worker code `60c1d3bf694c0dc5`, its `timersHeld` mark, a transcript and a focus walk.
- **`clock.beforeReadingMs` was not 3000 on two pages:** 5000 on 18166 and 6000 on 18176, the same for both readers where
  both finished. The 3000 in the table above came from three pages. It is how long the page was given to settle before the
  reading, not a sign of a wrong deploy, so it dropped no box.
- **Failed or void, all of them the page's** (`ceiling`, `keptChanging`, the hard timeout): 18116 both readers, 18139 both,
  18166 guidepup, 18112 both, 18160 guidepup. Each gets its second try after the others.

## The result

With worker 0.30.21, from 17:59:14Z to 20:50:15Z on 26 December 2026 (2 h 51 min of the 3 hours). The figures are in
`measure/results/held_pages_forty.json`, the per-reader table and the one-sided values in
`measure/results/held_pages_forty_readers.json`.

**A held page answers whether the two readers agree, not what a visitor hears.**

### The verdict over the 40 pages

**`open`, by the committed rule, and the words that were read do not match.**

| | |
|---|---|
| outcome | **`open`**: 7 of the 40 pages have empty places (26 in all) |
| `verdictOnWords`, the three figures over everything read | **`no match`** |
| captures left out that change it | 0 of 134 |

| figure | observed | chance of this or more if both were the same | at or below 1 in 60 |
|---|---|---|---|
| ours against guidepup, less guidepup against itself | 8.2833 | 0.00018 | **yes** |
| values only ours gave | 49 | 0.00407 | **yes** |
| values only guidepup gave | 15 | 0.649 | no |

33 pages were read by both readers. Taken one page at a time, by one page's rule, 18 of the 40 are `match` and 22 are
`no match`, 7 of the 22 for their empty places.

**Read the two figures that fail with this beside them.** 25 of the values only ours gave in both captures come from the
route-change probe on 18128, 18141 and 18149, which the worker **never ran** in guidepup's captures: it skipped it at its
own deadline (`"skipped": "deadline"`), guidepup being slower. Those are values the two readers were not both asked for. They
are counted as the committed rule counts them, and no figure was made again without them.

### Failed, void and hidden captures

186 captures: 160 asked for and 26 second tries. None was hidden and none ended in no document. None counts against ours by
the rule of A11-986.

| reader | captures | counted | failed | void | hidden |
|---|---|---|---|---|---|
| guidepup | 95 | 66 | 19 | 10 | 0 |
| ours | 91 | 68 | 15 | 8 | 0 |

(failed and void together count first and second tries.)

| page | guidepup | ours | what they were |
|---|---|---|---|
| 18109 | 4 failed | 4 failed | the Tab walk's safety limit; the hold at its `ceiling` |
| 18112 | 4 void | 4 void | `keptChanging`, `ceiling` |
| 18116 | 4 failed | 4 failed | the Tab walk's safety limit; `ceiling` |
| 18121 | 4 void | 4 void | `ceiling` |
| 18139 | 4 failed | 4 failed | the Tab walk's safety limit; `ceiling` |
| 18166 | 4 failed | none, read twice | guidepup: the worker's 520 s hard timeout |
| 18173 | 3 failed | 3 failed | the Tab walk's safety limit; `ceiling` |
| 18158 | 1 void, read on the second try | none | `ceiling` |
| 18160 | 1 void, read on the second try | none | `ceiling` |

**18173 lacks one second try of each reader.** Each first capture of 18173 was to have one. One of each was submitted. The
other two were not: by the estimate made at 20:03Z they would not both have ended within the 3 hours. Ours alone might have,
and it was not tried. That was a miss of this run; 18173's places are empty without it.

### The values only one side gave

40 values were given by both captures of one reader and neither of the other: 33 only ours, 7 only guidepup. 65 values were
given by exactly 2 of a page's 4 captures (33 pages have 4), so about 22 would land on one side by chance alone.

Each page was read on one box, so these captures cannot tell a page from its box. Nothing below is put down to a box.

**Faults of ours: guidepup gave it both times and ours never.** 7 values. No evidence found lays any on the page or the box.

| page | field | what | cause | evidence |
|---|---|---|---|---|
| 18122 | `interaction.formChanges` | after the site's home link is pressed: the page's name is said | **our reader; why is not traced** | ours' record has no speech in the Enter step, in both captures |
| 18122 | `interaction.routeChange.announced` | the same speech | the same | the same |
| 18128 | `interaction.focusReveal.revealedNames` | the count of search suggestions | **our reader** | NVDA said it in ours too (`ownNvdaRecord`, steps 246, 292 and 535) and the revealed names do not hold it |
| 18128 | `interaction.focusReveal.revealedNames` | "available", on its own at the end of the list | our reader; not traced | the list ends differently in both captures of ours |
| 18128 | `interaction.focusReveal.revealedNames` | "suggestions", the same way | the same | the same |
| 18129 | `structure.links` | "content info landmark" said before the footer's logo link | **our reader; not traced** | the link sweeps of all four captures found and stopped alike |
| 18158 | `transcript` | "clickable" said before the first heading | **our reader; not traced** | ours' first line is the heading without it, in both |

**An empty value only guidepup gave is in neither table**, because the rule leaves null and empty text out on guidepup's
side. On 18114 guidepup's `routeChange.announced` was empty both times and ours never was: that is guidepup hearing nothing
where ours said "Loading page", the row below, and not something ours missed.

**Only ours gave.** 33 values.

| page | values | fields | cause | evidence |
|---|---|---|---|---|
| 18128, 18141, 18149 | 7, 9, 9 | `interaction.routeChange.*`; on 18141 and 18149 also `interaction.formChanges` | **the reader: guidepup's time** | the worker logged `routeChange` `skipped: deadline` in every guidepup capture and ran the probe in every one of ours |
| 18114 | 2 | `interaction.formChanges`, `routeChange.announced`: "Loading page" | not traced | both readers ran the probe; guidepup's announcement is empty |
| 18122 | 2 | the same fields, empty | our reader; not traced | the counterpart of the fault above: ours said nothing |
| 18128 | 2 | `focusReveal.revealedNames`: two suggestion names on their own | not traced | the list ends differently in both captures of ours |
| 18129 | 1 | `structure.links`: the footer link without its landmark | not traced | the counterpart of the fault above |
| 18158 | 1 | `transcript`: the first heading without "clickable" | not traced | the counterpart of the fault above |

### The time saved

Over the 66 pairs both readers finished: 22,473 s against 13,133 s, so ours took **42% less**. The median capture took 318 s
with guidepup and 182 s with ours.

| page kind | pairs | guidepup, s | ours, s | saved |
|---|---|---|---|---|
| government | 24 | 8,074 | 4,691 | 42% |
| app-like | 18 | 5,911 | 3,507 | 41% |
| education | 12 | 3,925 | 2,241 | 43% |
| commerce | 6 | 2,218 | 1,279 | 42% |
| news | 6 | 2,345 | 1,415 | 40% |

### What would close it

No second round was run. To fill the empty places: the hold must come to rest, and the Tab walk end, on 18109, 18112,
18116, 18121, 18139 and 18173 (both readers fail there alike), and guidepup must finish 18166 within the worker's 520 s.
Filling them cannot by itself give `match`: the words already read do not. That needs the faults above put right, and a
route-change probe that both readers get to run.

### What is still not shown

- **7 of these 40 pages** have not been compared, so 57 of the primary round's 64 have been.
- **Pages not held**, so nothing about what a visitor hears on a moving page.
- **More than 50 lines, and live pages.**
- **A fault on one page only** can be missed by 2 captures, and does not move the verdict.
- **A difference half as large as guidepup's own** was found in 65% to 91% of the simulated runs, not in all.

### The run

- **Versions.** screenreader-worker 0.30.21 on trial (a11ign `0c257ab0`), guidepup 0.41.1, our NVDA of run 51856297007. One
  worker code, `60c1d3bf694c0dc5`, in every finished capture.
- **Boxes.** 6 to 13, display timeout read as 0 on each before the deploy (`fleet:display`). No box was dropped.
- **Jobs.** One capture each, labelled A11-1005; each is named with its page, backend and state in the results file.
- **Page hashes** were the design's before the first job and after the last.
- **One thing changed in how the judge was fed.** The committed design gave every page the path "/", and 9 pages are served
  under another, so the judge did not know their captures. The committed file is not edited: `forty_pages.py judge-design`
  writes a copy with each url on the served path and nothing else changed, and the judge and `readers` read that copy. The
  captures were submitted by `serve.json`'s own urls, so what was captured did not change.

- **Put back**, from 20:52Z: boxes 6 to 13 deployed without a trial, our NVDA removed, drift recorded. Then one guidepup
  capture of 18106 on each of boxes 6 to 16 by name, all `done` on worker code `e0750baae1d7c498`
  (`fj-20261226T205732Z-1d5ca7`, `…205732Z-3acc9e`, `…205733Z-1e0ad2`, `…205733Z-3c25d8`, `…205734Z-1c7ab6`,
  `…205734Z-3986b3`, `…205735Z-1e3221`, `…205735Z-3ba480`, `…205736Z-1b970f`, `…205736Z-39be48`, `…205737Z-1f6087`), the last
  ending at 21:02:10Z. `fleet:status` read at 21:05Z, with no trial (2 to 5 stay off):

```text
fleet on the manifest — Windows: 26300.9711; Edge: 156.0.4314.42; NVDA: 2026.3.2; Worker code: e0750baae1d7c498; Display: 1920x1080; all 11 boxes that answered
```

**For A11-933:** the switch is not supported by this run yet: the words read on 33 of these pages do not match, seven values
guidepup gave both times our reader never gave, and 7 pages were not compared. **The switch is the person's.**
