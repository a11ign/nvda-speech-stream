# The seventh comparison: 18182 with its frame repaired (A11-964)

## Fixed before the first capture

This part was committed before any capture of this run, and is not edited by the results below it.

**Page.** 18182 alone, as the shared page server serves it on the agents host with `a11ign/announcement-emulator` at `9c234c5`
(A11-963): `served` `061fdc67b4a7a68812d6f7ff448a811af0b75e1ce46ad6af0aa2f1056585272c`. In a plain Chromium the
`data.census.gov Search` frame's script is 200 and its search field is in the accessibility tree. Both backends load it from
that one host.

**Counts.** 16 captures of each backend: 8 of each on each of boxes 7 and 9, one capture a job. Box 7 runs guidepup first and box 9
ours first, alternating. The boxes run side by side. One second try for each void or failed capture, as the rule says.

**The other three pages of the fifth comparison are not captured.** The ticket asks for them if the wait changed when the reading
starts. The wait is not built (`docs/buffer-at-the-read.md`).

**Versions.** `@a11ign/screenreader-worker` 0.30.12 on trial for both backends, guidepup 0.41.1, our NVDA of run 51221135139, as in the
sixth comparison, so that only the page is new.

**Body.** `reuseScreenReader: false`, `probeForms: false`, `probeFocus`, `probeNavigation`, `probeFocusContext` and
`probeFocusReveal` true, `frozenPage: {}`, `steps: 50`, `screenReaderBackend` `guidepup` or `own`.

**Pass rule: the sixth's, unchanged.** `measure/repeat_comparison.py`'s, run by `measure/page_again.py`, with the earlier runs of the
third and fourth comparisons and the fifth's result as `--before`. None of the three rule files is edited.

Those earlier runs read the broken page. The report therefore also counts the values ours gave that only an earlier run licensed
(guidepup never gave them in this run). If there are any, they are named beside the verdict and do not change it.

**Stop rule.** The 16 captures a side are not cut short by what they show.

**Beside the comparison, and no part of it.** The
[ticket's Decisions](https://linear.app/a11ign/issue/A11-964/our-nvda-stack-starts-reading-only-when-nvdas-buffer-has-settled-then)
ask whether the repaired page still makes the buffer change seen 3.25 to 3.95 s after the read began. Run 51221135139 records no
buffer, so after the 32 captures, two more of ours on each box use the build that does (commit `e364b98`, run 51751867381). They
are not judged, counted or pooled.

## The result

**18182: match.** A match switches nothing. Figures: `measure/results/seventh_comparison.json`.

**Values only an earlier run licensed: none.** Every value ours gave, guidepup also gave in this run, and ours gave every value
guidepup did. So the third and fourth comparisons, which read the broken page, decide nothing here.

The match says ours did not differ from guidepup more than guidepup differs from itself in 16 captures a side. It does not say the
page reads the same every time: it does not (below), and the "blank" line was missing from one capture of each backend.

## Both runs of 18182, side by side

The page was repaired between them, so they are two different pages. They are not pooled, and neither licenses a value for the other.

| | sixth (A11-958), frame broken | seventh (this run), frame repaired |
|---|---|---|
| counted captures of each backend | 16 (8 on each of boxes 7 and 9) | 16 (8 on each of boxes 7 and 9) |
| fields that varied | `transcript` | `transcript` |
| fields that never varied | 33 | 33 |
| guidepup against itself (pairs that differ) | 7 of 56 | 7 of 56 |
| ours against guidepup | 66 of 128 | 16 of 128 |
| `p` | 0.0086 | 0.75 |
| new values from ours | 1 | 0 |
| guidepup's values ours never gave | 0 | 0 |
| guidepup read "blank" | 15 of 16 | 15 of 16 |
| ours read "blank" | 8 of 16 | 15 of 16 |
| time saved by ours | 53.9% | 53.5% |
| result | **no match** | **match** |

### What varied

Only `transcript` (51 lines). 30 captures read a line "blank" after `button, Search Button`; two did not, one of ours
(`fj-20261225T104004Z-071447`, box 9) and one of guidepup's (`fj-20261225T104000Z-219046`, box 7). With "blank" left out, the first 49
of the other lines are the same in all 32. No capture read the "Trending" line twice.

### Time

| | |
|---|---|
| time saved by ours | 53.5% over 16 pairs (box 7: 53.1%, box 9: 53.9%) |
| mean time of a capture | ours 172.5 s, guidepup 371.3 s |
| cost of the wait, seconds a capture | none: it is not built |

## The buffer change, and whether the repaired page still makes it

The ticket's Decisions speak of one change at 3.25 to 3.94 s. **It is two changes**, which the four step-1 recordings
(`docs/buffer-at-the-read.md`) show apart once each node's place is compared at each buffer length. That document's "the first came
3.25 to 3.95 s" puts them together: the first change was A in the two captures that read "blank" and B in the other two.

| | characters | where in the buffer | in the first 50 lines of the step-1 recordings | first seen |
|---|---|---|---|---|
| A | 1 | inside the `data.census.gov Search` frame, which was one character long | the two that read "blank" | 3.25 and 3.54 s |
| B | 5 | after the start of the release link that ends the Events section, before "Back to Header" | all four | 3.90 to 4.42 s |

**They behave differently afterwards.** B goes back and forth for the rest of each capture, so something on the page keeps
adding and removing those characters. A does not: in the two "blank" captures it is added once during the read and removed much
later, around the 286th key, and the other two did not have it in that document at all. B's nodes are **not named**: the recording keeps 400 fields, the last of them well before that
spot. A's exact node is not recorded either; the fields around it are the frame's own.

### On the repaired page

**Yes, it still makes both, in all four.** Four captures of ours, two on each box, after the 32 and no part of them, with the recording build:

| job | box | buffer before the read | A (+1) | B (+5) | "blank" |
|---|---|---|---|---|---|
| `fj-20261225T115603Z-3e12c3` | 7 | 6459, unchanged | 3.79 s | 4.76 s | read |
| `fj-20261225T115605Z-3664a7` | 9 | 6459, unchanged | 3.99 s | 4.94 s | read |
| `fj-20261225T115607Z-23ed72` | 7 | 6459, unchanged | 3.54 s | 4.63 s | read |
| `fj-20261225T115609Z-0b6a91` | 9 | 6459, unchanged | 3.11 s | 4.79 s | read |

- **A is still in the frame**, now rendered: after the start of its Search Button and before the "Trending Arrow" graphic. That is
  where "blank" is read. It was first seen while the cursor was at the frame's first two stops, and is removed once, around the
  289th key.
- **B is at the same place** as before, and comes and goes as before.
- Times are from the snapshot at the read's first `downArrow`, to NVDA's update. They are not the time the page changed.
- Four captures say nothing about how often "blank" is missed, and the recording takes time on NVDA's main thread.

The comparison matched, so there is no first difference to place before or after that moment.

So the repair changed what is at that spot, and ours now reads "blank" about as often as guidepup. It did not stop the page changing
while it is read. **Why ours read "blank" less often in the sixth run and not in this one is not settled**: these captures do not
show what differs.

## The run

- **Committed before the first capture:** the part above "The result", commit `d6cd383`, 2026-12-25T10:35:02Z. The first job,
  `fj-20261225T104000Z-219046`, was submitted 2026-12-25T10:40:00.537Z.
- **Versions:** worker 0.30.12 (code `37e32ccdf48c6c70`, core `49ae2e76`), guidepup 0.41.1, our NVDA of run 51221135139 (NVDA
  2026.3.2), Edge 156.0.4314.42, Windows 26300.9711.
- **Page host:** the shared page server on the agents host, started 10:29:11Z from `9c234c5`, the same process and `served` after the run.
- **Jobs:** 32, one capture each, submitted 10:40:00 to 10:40:49Z. The job IDs are in the figures. Captures ran 10:40 to 11:53Z on
  both boxes.
- **Counted:** 32 of 32. No void or failed capture, no job that never started, so no second try. Both backends left the `landmarks`
  and `links` sweeps unfinished in all 32.
- **NVDA starts:** fresh in all 32. guidepup 4.0 to 5.8 s, ours 3.7 to 6.2 s. One of ours (`fj-20261225T104046Z-150009`, box 7)
  restarted NVDA once, after NVDA had said "English" by itself; its line 2 still read "English, ".

### The boxes afterwards

Boxes 7 and 9 were deployed back to the pinned worker (the trial records cleared, 12:08Z) and our NVDA removed. `fleet:status` then
showed both `ready` on worker code `e0750baae1d7c498`, and all 11 boxes that answered on the manifest; boxes 2 to 5 are parked.

One smoke capture on each box after that (guidepup, the pinned worker, no trial) finished: `fj-20261225T120845Z-16bd4f` (box 7) and
`fj-20261225T120845Z-34e8d5` (box 9).

## For the Owner

On the repaired page our stack matches guidepup on 18182, and reads it in less than half the time. The sixth comparison's no match
was on a page with a broken frame. The fifth comparison's other three pages were not captured again.

A match switches nothing: no pin moved and guidepup stays installed. Please take this to the user, who decides. Two things to say
with it: the page still changes while it is read, so a line can be there in one capture and not in the next, for either backend; and
what differed in the sixth run's "blank" rate is not explained.
