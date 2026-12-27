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
