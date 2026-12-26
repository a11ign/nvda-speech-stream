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
