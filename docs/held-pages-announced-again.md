# Do our NVDA and guidepup draw `announced` alike on 18114, with the longer bound? (A11-1041)

A11-1035 (`held-pages-announced.md`) answered `differs` on 18114 only, where all 8 of guidepup's values were activation
time-outs. A11-1038 (screenreader-worker) gave a held activation a longer bound. This compares that one page again.

## Design, committed before the first job

This part is not edited after the first job. The design file is
`measure/results/held_pages_announced_again_design.json`, laid out by `measure/held_pages/announced_draws.py`.

- **Release: 0.30.28, exactly,** on trial core `bc6c8d5aa1926a003b0aae10c6ef3d568b2d0ec9`. **Our NVDA:** the build of run
  51856297007. **Bodies:** A11-1035's, which differ only in `screenReaderBackend`. **Page:** 18114, served as A11-1035's
  design had it, with held timers.
- **Boxes:** `a11y-worker-8` to `14` and `16`. `15` did not answer `fleet:status` before the deploy. Never 2 to 5.
- **Layout: 8 pairs.** A pair is one capture by each reader on one box, back to back. One pair a box. Each reader goes
  first in 4 pairs. One job a capture, all submitted in the design's order.
- **A second try:** as in A11-1035. A capture that failed, was void or gave no `announced` gets one, on the same box, the
  same for both readers. A timed-out activation with a recorded empty string is a value and gets none. A box that fails for
  a reason that is not the page's is put back, and its unfinished pair moves to a free box of 8 to 16 that has not had one, if the time allows.
- **Time:** 60 minutes with box time. No early stop on the result.
- **The rule is A11-1035's, unchanged** (its wording speaks of five pages; here there is one, so the pooled test is that
  page's own permutation test): `same draw` when the pooled p is above 0.05 and no page's Fisher p is below 0.01, otherwise
  `differs`. An empty string is a value. The second reading takes timed-out activations out and does not change the answer.
  A page with fewer than 6 values from either reader is `too few`.
- **Also reported, outside the rule:** the number of guidepup captures with `route ERROR route timed out`. Any one of them
  means A11-1038's longer bound did not hold.

## Result

**`same draw`.** On 18114 both readers gave "Loading page" 5 times and an empty value 3 times. No capture timed out.

Captured 2026-12-27, 07:57Z to 08:05Z, on the eight boxes of the design. All 16 captures counted at the first try: none
failed, was void or gave no `announced`, and no pair moved. Worker code `c57f598fa06029ab`.
`measure/results/held_pages_announced_again.json` holds a row for each capture. No page text is committed beyond phrases
these tickets already quote: `text A`, `B` and `C` stand for the others.

### The table, reader by value

| value | guidepup | ours |
|---|---|---|
| "Loading page" | 5 | 5 |
| empty | 3 | 3 |

| test | main reading | without time-outs (there were none) |
|---|---|---|
| page p (Fisher) | 1.00 | 1.00 |
| pooled permutation p (statistic), 8 pairs | 1.00 (0.00) | 1.00 (0.00) |
| too few | none | none |

| pairs of one reader's captures that differ, of 28 | guidepup | ours |
|---|---|---|
| 18114 | 15 | 15 |

**Guidepup captures with `route ERROR route timed out`: 0 of 8.** A11-1038's longer bound held in this run. A11-1035, on
0.30.25, had 8 of 8.

### Why a value is empty, from each capture's records

All six have the same route line shape: nothing after the key that the probe keeps, and the words it dropped in `heard=`.
The link was followed in all six (the title changed).

| box | reader | what the record shows | job |
|---|---|---|---|
| 9 | guidepup | `heard="Announcement bar, Carousel"`, the pressed control's words. No later phrase of the step is recorded | `fj-20261227T075337Z-2e131d` |
| 10 | guidepup | the same | `fj-20261227T075340Z-3a8fda` |
| 11 | guidepup | the same | `fj-20261227T075343Z-3ab6cb` |
| 12 | ours | the control's words (`text A` at 361 ms, `text B` at 365 ms), then "Loading page" at 396 ms | `fj-20261227T075347Z-1b5753` |
| 13 | ours | `text C` at 371 ms, then the control's words, then "Loading page" at 414 ms | `fj-20261227T075350Z-2d9d30` |
| 14 | ours | the control's words (`text A` at 369 ms, `text B` at 373 ms), then "Loading page" at 402 ms | `fj-20261227T075353Z-32fe9c` |

- **Ours:** "Loading page" was spoken, after the value had been taken. The times are our reader's, in ms after the key.
- **guidepup:** the records do not show whether "Loading page" was spoken.
- **In the five of ours that gave "Loading page"** it was the first phrase, 261 to 438 ms after the key.

**Seen, and not tested by the rule:** all six empty values are the first capture of their pair, which was also the first
capture on that box after the deploy. 6 of the 8 first captures are empty, and 0 of the 8 second ones. A11-1038's two empty
readings were also each box's first pass. The records do not say why. It does not tilt the comparison: each reader went
first on 4 boxes and was empty on 3 of them.

### The other job ids

The ten captures that gave "Loading page": guidepup `fj-20261227T075334Z-0e0fac`, `075349Z-03fc49`, `075352Z-0ecc45`,
`075355Z-114b70`, `075358Z-3225b4`; ours `075335Z-29e708`, `075339Z-126889`, `075342Z-1f0945`, `075345Z-1abac1`,
`075356Z-3aa18f` (each after `fj-20261227T`).

### Free captures, for comparison

The captures above are held. No free capture was taken for this. Saved free captures of 18114 all say "Loading page":
7 of guidepup's (listed in screenreader-worker's `held-activation-bound-a11-1038.md`) and 4 of ours, on releases 0.30.19 to
0.30.21 (`fj-20261226T044618Z-28e1eb`, `065413Z-0ae85d`, `091217Z-1d7da0`, `152157Z-09ccb8`).

### A11-1012's check, page by page

"Two captures of each reader give the same `announced`, or the difference also shows between guidepup's own two", answered
on 8 captures of each reader. 18114 is this run, the other four are A11-1035's (0.30.25).

| page | the readers | guidepup against itself, of 28 pairs | answer |
|---|---|---|---|
| 18114 | the same two values, 5 to 3 each | 15 | met: guidepup shows the difference too |
| 18122 | the same two values, no difference shown | 16 | met, on A11-1035 |
| 18123 | the same two values, no difference shown | 16 | met, on A11-1035 |
| 18157 | the same two values, no difference shown | 16 | met, on A11-1035 |
| 18176 | the same two values, no difference shown | 15 | met, on A11-1035 |

`same draw` means no difference shown, not proof of none. With 8 against 8 a page gets below 0.01 only at about 8-0 against
2-6.

### Limits

- One page, one release (0.30.28), one build of our NVDA, eight boxes, held captures only.
- guidepup gives no second phrase and no time, so the two readers' timing is not compared.

## Put back

The eight boxes (8 to 14 and 16) were deployed with no trial (the play read all eight back on the manifest and cleared
their trial records), and only then was our NVDA removed. The first put-back deploy was refused before touching a box:
it still named `a11y-worker-15` as offline, which had come back. `fleet:status` at 08:14Z:

```
fleet on the manifest — Windows: 26300.9711; Edge: 156.0.4314.42; NVDA: 2026.3.2; Worker code: e0750baae1d7c498; Display: 1920x1080; all 11 boxes that answered
fleet UNKNOWN — the 11 compared agree, and 4 of 15 could not be compared.
```

The 11 are boxes 6 to 16. The 4 are boxes 2 to 5, parked by the chairman's choice.
