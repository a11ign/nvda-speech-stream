# The fourth comparison (A11-939)

**Verdict (2026-12-24): no match. guidepup stays.** 18117 and 18135/search match with no difference at all. 18174 and 18182 do not.
No pin moved.

**Time saving on these four pages: 52.9%** (ours 2826 s, guidepup 6002 s, 16 pairs). These captures read 50 lines each (`steps: 50`), so
this is not the same measurement as A11-814's 58.6%, which read whole pages.

## The heading check

One guidepup capture of 18117 on a11y-worker-14 ran first (`fj-20261224T182322Z-0fb557`, trial code `6be75765fb6a59f6`). `headingBefore`
and `headingAfter` were both non-empty and the page was not bare, so the comparison ran. This capture is not in the comparison.

## What ran

Boxes a11y-worker-14 and -16 (18174, then 18117) and a11y-worker-7 and -9 (18182, then 18135/search), each backend twice on each box:
32 compared captures, all finished, on trial worker 0.30.10 (code `6be75765fb6a59f6`, protocol 53). guidepup 0.41.1, our NVDA of run
51221135139 (NVDA 2026.3.2). Boxes 14 and 7 ran guidepup first, boxes 16 and 9 ran ours first. Job IDs, the void captures and every
difference are in `measure/results/fourth_comparison.json`; the differences are those of
`measure/timed_comparison.py --pages 4 --boxes 2 --passes 2 --void-bare` on the compared captures and the second tries. The void rule
was committed in that script before the first deploy (`d7bd6ac`). A review after the run fixed two cases that did not occur in it (a capture
that never started, and a failed second try on a bare page); the figures are the same before and after.

## Page by page

| page | saving | result | what differs |
|---|---|---|---|
| 18174 | 51.3% | **No match** | `headingAfter` on box 14, both passes. The one on box 16, pass 1, is covered: guidepup's own two differ. |
| 18117 | 50.2% | **Match** | Nothing. |
| 18182 | 52.2% | **No match** | Box 9, pass 2: ours has fewer items (a bare page). Box 7: `nextFocusAfter` in pass 2, one transcript line in both passes. |
| 18135/search | 57.3% | **Match** | Nothing. |

No sweep of ours was cut short where guidepup's finished. Many sweeps finished for neither backend (`incomplete` in the figures file), so
a match on those lists covers only what both reached.

## Each difference

No difference was given a reason by hand.

### 18174, `routeChange.headingAfter`

guidepup and ours heard "Stellantis" or "Slashdot". Both backends gave both. The `headingFromTop` marks show what decided it: what
Control+Home read, with the page's first link the same ("Slashdot") in all eight captures.

| box | pass | Control+Home read, guidepup / ours | `h` then said, guidepup / ours | reason |
|---|---|---|---|---|
| 14 | 1 and 2 | the "Slashdot" heading / a link above it | Stellantis / Slashdot | **none: no match** |
| 16 | 1 | a link / the heading | Slashdot / Stellantis | `guidepupDiffers` |

Why Control+Home reads the heading in one capture and the link above it in another was not traced.

### 18182, box 9, pass 2: our second try was bare as well

Our capture met a page with no link, was void and was captured again. The second try was bare too, so it counts as it is.

| field | guidepup | ours | verdict |
|---|---|---|---|
| `formChanges` | the route change | nothing | **no match** (fewer items) |
| `stateChanges` | the "Here's how you know" button expanded | nothing | **no match** (fewer items) |
| `routeChange.control`, `announced`, `headingBefore`, `headingAfter`, `nextFocusAfter` | the link followed and what was heard | none, empty or "no next heading" | `pageChanged` (the first link differs) |

### 18182, box 7, pass 2, `routeChange.nextFocusAfter`

guidepup: "INTERNATIONAL DATABASE, link". Ours: "Explore Census Data, document". **No match.** Both backends gave both values in this
run (guidepup on box 9, which makes box 9's pass 1 `guidepupDiffers`; ours in the two second tries on box 7), but guidepup's two
captures on box 7 agree. Which value a capture gets was not traced.

### 18182, box 7, both passes, `transcript`

guidepup's second line is "English, An official website of the United States government". Ours has no "English, ". **No match.**

The two captures of ours here are the second tries. A second try goes on the same box after the jobs already queued, so both ran after
another capture of ours, and the worker reused the running NVDA (`nvdaStart` `reused: true`). Every other capture of ours on 18182
started NVDA and said "English, ", including the two void ones on box 7. So the line is missing where NVDA had already been speaking,
which the design's alternating order otherwise avoids. NVDA's source was not read to confirm it.

## Void captures

A capture is void when its route-change probe met a page with no link.

| backend | void |
|---|---|
| guidepup | 0 |
| ours | 3 |

| box | pass | void job | second try | second try bare? |
|---|---|---|---|---|
| 7 | 1 | `fj-20261224T183608Z-324933` | `fj-20261224T190135Z-397cdd` | no |
| 7 | 2 | `fj-20261224T183611Z-3261e9` | `fj-20261224T190137Z-1e6047` | no |
| 9 | 2 | `fj-20261224T184051Z-2dfcf8` | `fj-20261224T190138Z-3cf4af` | yes, counted |

All three are on 18182. Counting the second tries, ours met a bare page in 4 of 7 captures of 18182 and guidepup in 0 of 4. In the third
comparison each backend met one. This run does not say why.

## After the run

Boxes 7, 9, 14 and 16 were deployed back to the manifest and our NVDA was removed from them. The longest any box was away was 68 minutes
(a11y-worker-14, limit 90). `fleet:status`, read at 2026-12-24T19:30Z from control's `main`:

```
fleet on the manifest — Windows: 26300.9711; Edge: 156.0.4314.42; NVDA: 2026.3.2; Worker code: e0750baae1d7c498; Display: 1920x1080; all 11 boxes that answered
```

No trial is listed. Boxes 2 to 5 are parked and did not answer. A smoke capture finished on each of the four boxes
(`fj-20261224T193056Z-3d5d87`, worker code `e0750baae1d7c498`). The fleet's pins did not move and guidepup stays installed.

## For the Owner

The verdict is no match, so the switch is not asked for and guidepup stays installed. A fix or a fifth comparison is yours to ask for.
The differences that count against us:

1. The bare page on 18182, which cost ours two items on box 9 and was met far more often by ours than by guidepup.
2. Three differences in what was heard that both backends can show or that follow the run's order (18174's heading, 18182's next focus,
   and "English, " after a reused NVDA). The rule has no reason for them, so they count.
