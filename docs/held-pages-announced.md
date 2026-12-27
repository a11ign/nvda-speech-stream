# Do our NVDA and guidepup draw `announced` alike? (A11-1035)

`routeChange.announced` is the first phrase NVDA speaks after Enter on the page's first link.

## Design, committed before the first job

This part is not edited after the first job. The design file is `measure/results/held_pages_announced_design.json`.

- **Release: 0.30.25, exactly,** on trial core `bec407aaf5a0923bccb845ffa3b05acccd55d080`. **Our NVDA:** the build of run
  51856297007. **Bodies:** A11-1033's, which differ only in `screenReaderBackend`.
- **Pages:** 18114, 18122, 18123, 18157, 18176, each served as A11-1033's design had it.
- **Boxes:** `a11y-worker-6` and `8` to `16`. Box 7 is left to A11-1022.
- **Layout: 40 pairs.** A pair is one capture by each reader of one page on one box, back to back. Each page has one pair on
  each of 8 boxes and no box has a page twice: 4 pairs a box. On each page each reader goes first in 4 pairs, and on each
  box the reader that goes first changes from pair to pair. One job a capture, all submitted in the design's order.
- **A second try:** a capture that failed, was void or gave no `announced` gets one, on the same box, the same for both
  readers. A timed-out activation with a recorded empty string is a value and gets none. A box that fails for a reason that
  is not the page's is put back, and its unfinished pairs move to boxes that have not had the page, if the time allows.
- **Time:** nothing is submitted that cannot end within 60 minutes of the first capture's start. No early stop on the result.

### The rule

- **The value** is the recorded `announced`, cut to its first 60 characters. An empty string is a value. A capture with no
  `announced` (probe skipped or in error), or one that failed or was void, gives no value.
- **Page test:** Fisher's exact test, two-sided, on the table reader by value with as many columns as there are values. p is
  the sum of the probabilities of every table with the same margins that is no more probable than the observed one.
- **Pooled test:** the statistic is the sum over pages and values of (guidepup's count - ours)² / (both counts). The two
  readers are swapped within each pair, so within page and box. All swaps are counted exactly, page by page, and the five
  distributions combined. A pair with one value missing is left out of this test and stays in the page test.
- **Answer:** `same draw` when the pooled p is above 0.05 and no page's p is below 0.01. Otherwise `differs`, naming each
  page below 0.01. If there is none, say "no single page below 0.01" and name the page that adds most to the statistic.
- **Too few:** a page with fewer than 6 values from either reader is named as `too few` beside the answer.
- **Fixed second reading:** the same two tests with timed-out activations taken out as no value. It does not change the
  answer. If it would give another one, the answer line says so.

## Result

**`differs` on 18114, and `same draw` without the timed-out activations (too few then on 18114).** All 8 of guidepup's captures of 18114 are empty
because its activation timed out after 5000 ms, so without them that page has no value of guidepup's left: the second
reading says nothing about 18114 (`too few` there).

Captured 2026-12-27, 04:15:04Z to 04:58:53Z, on the ten boxes of the design. All 80 captures counted at the first try: none
failed, was void or gave no `announced`, and no pair moved. `measure/results/held_pages_announced.json` holds a row for
each capture with its job id, value, cause of an empty value and, for ours, the first two phrases and their milliseconds.
No page text is committed: `text A` stands for a value that is not one of NVDA's words the ticket quotes, or "Loading
complete".

### The table, reader by value (8 captures a reader a page)

| page | value | guidepup | ours | page p |
|---|---|---|---|---|
| 18114 | empty | **8** (all timeouts) | 1 (the link's own word came first) | **0.0014** |
| | "Loading page" | 0 | **7** | |
| 18122 | empty (no phrase when the value was taken) | 4 | 5 | 1.00 |
| | text A (the page's name, 31 characters) | 4 | 3 | |
| 18123 | empty (the link's own words came first) | 4 | 6 | 0.61 |
| | "Loading page" | 4 | 2 | |
| 18157 | "visited" | 4 | 2 | 0.61 |
| | text A (the long text, 1524 characters) | 4 | 6 | |
| 18176 | empty (the link's own words came first) | 5 | 7 | 0.57 |
| | "Loading page" | 3 | 1 | |

| test | main reading | without timeouts (all guidepup's) |
|---|---|---|
| pooled permutation p (statistic) | **0.0085** (16.17), 40 pairs | 0.44 (3.72), 32 pairs |
| pages below 0.01 | 18114 | none |
| too few | none | 18114 |

### How often each reader disagrees with itself

Pairs of one reader's captures of a page that differ, of all 28 such pairs.

| page | guidepup | ours |
|---|---|---|
| 18114 | 0 of 28 | 7 of 28 |
| 18122 | 16 of 28 | 15 of 28 |
| 18123 | 16 of 28 | 12 of 28 |
| 18157 | 16 of 28 | 12 of 28 |
| 18176 | 15 of 28 | 7 of 28 |

### Why 18114 differs

- **guidepup: there is no phrase to order.** In all 8 captures the route's line in `sweepLog` is
  `route ERROR route timed out after 5000ms`, and the worker records an empty `announced`. The link was followed all the
  same: the title and the first heading changed, as in all 8 of ours. It was the only activation that timed out or errored
  in any of the 80 captures. **Why guidepup's activation does not return there is not traced:** the record holds no phrase
  and no time for it.
- **Ours, 7 captures:** "Loading page" came first, 250 to 313 ms after the key, and "Loading complete" 1 to 2 ms after it.
- **Ours, 1 capture** (`a11y-worker-6`): the link's own word (4 characters) came at 232 ms and "Loading page" 1 ms later.
  The worker leaves the link's own words out, so the value is empty.

On 18122, where the pages do not differ, 2 of our 5 empty captures have the page's name in our own record all the same, at
534 and 642 ms (`a11y-worker-10` and `12`): it came after the value was taken.

On 18114 the difference is therefore not a draw between two phrases: it is guidepup's timeout against our reader's phrase.

### What `same draw` means here

No difference shown, not proof of none. With 8 against 8, a page gets below 0.01 only at about 8-0 against 2-6. On 18122,
18123, 18157 and 18176 both readers gave the same two values, in proportions these tests cannot tell apart.

### Limits

- One release (0.30.25), one build of our NVDA, ten boxes, one hour.
- Five pages chosen because they had differed. This says nothing about other pages.
- guidepup gives no second phrase and no time, so the two readers' timing is not compared.
- The records name no build of our NVDA. It is the one the play installed from the pin file.
- After the first job the script changed in two ways, neither of which changes a figure: it refuses more unsuitable
  captures, and the answer line names what the second reading has too few of.

## Put back

The ten boxes were deployed with no trial (the play read all ten back on the manifest and cleared their trial records), and
only then was our NVDA removed. One guidepup capture of 18106 on each then finished on worker code `e0750baae1d7c498`
(jobs `fj-20261227T050522Z-3c3b2a`, `fj-20261227T050523Z-214db3`, `fj-20261227T050524Z-077e77`, `fj-20261227T050524Z-29fab5`, `fj-20261227T050525Z-1400b6`, `fj-20261227T050525Z-3cf1a9`, `fj-20261227T050526Z-2838fb`, `fj-20261227T050527Z-142830`, `fj-20261227T050527Z-3576ef`, `fj-20261227T050528Z-16490b`). `fleet:status` at 05:11Z:

```
fleet on the manifest — Windows: 26300.9711; Edge: 156.0.4314.42; NVDA: 2026.3.2; Worker code: e0750baae1d7c498; Display: 1920x1080; all 11 boxes that answered
fleet UNKNOWN — the 11 compared agree, and 4 of 15 could not be compared.
```

The 11 are boxes 6 to 16. The 4 are boxes 2 to 5, parked by the chairman's choice.
