# The fifth comparison (A11-944)

**Verdict (2026-12-25): no match. guidepup stays.** 18117, 18135/search and 18174 match. 18182 does not: in `transcript`,
guidepup gave one line, once, that ours never gave (part 2 of the rule). No pin moved.

**Time saving on these four pages: 51.9%** (ours 5770 s, guidepup 11999 s, 32 pairs). The reads are 50 lines long (`steps: 50`). Worker
0.30.12 also adds about 0.5 s to a healthy reload for both backends, so this is not strictly comparable with the fourth comparison's 52.9%.

## The rule, fixed before any capture

The full rule is the docstring of `measure/repeat_comparison.py`, committed with its tests as
`1d522def27c2a6a2b7758449757021e3485dacc5` at 2026-12-24T22:35:37Z. The first job, the check, was submitted at 22:40:52Z, and the first
compared capture at 22:48:33Z. The script has not changed since that commit.

A page matches when, for every field:

1. every value ours gave was also given by guidepup on that page, in this run or in the third or fourth comparison;
2. every value guidepup gave in this run, other than null and `""`, was given by ours on that page in this run;
3. a permutation test over the backend labels within each box (4900 relabellings) does not find at the 5% level that ours differs from
   guidepup more often than guidepup from itself.

Empty values in the earlier runs license nothing: an empty value from ours is new unless guidepup gave it in this run. No field had a new
value, so reading the earlier runs' empty values the other way gives the same verdict.

## The check capture

One guidepup capture of 18174 on a11y-worker-14 (`fj-20261224T224052Z-09fa60`): finished, code `37e32ccdf48c6c70`, NVDA started fresh
(`reused: false`), `headingBefore` and `headingAfter` non-empty, page not empty. It is not in the comparison.

## What ran

Boxes a11y-worker-14 and -16 (18174, then 18117) and a11y-worker-7 and -9 (18182, then 18135/search), four passes of each backend on each
box, alternating, with `reuseScreenReader: false`. Boxes 14 and 7 ran guidepup first, boxes 16 and 9 ran ours first. Trial worker 0.30.12
(code `37e32ccdf48c6c70`, protocol 54), guidepup 0.41.1, our NVDA of run 51221135139 (NVDA 2026.3.2). The 64 job IDs are in
`measure/results/fifth_comparison.json`.

## Page by page

| page | saving | fields that never varied | fields that varied | result |
|---|---|---|---|---|
| 18117 | 48.7% | 34 | none | **Match** |
| 18135/search | 55.7% | 32 | `transcript`, `interaction.focusOrder` | **Match** |
| 18174 | 49.9% | 32 | `interaction.routeChange.headingAfter`, `structure.links` | **Match** |
| 18182 | 52.8% | 33 | `transcript` | **No match** |

## Each field that varied

The pair counts are pairs that differ out of all pairs on the same box, both boxes together.

| page | field | guidepup against itself | ours against guidepup | `p` | new | missing | result |
|---|---|---|---|---|---|---|---|
| 18135/search | `transcript` | 7 of 12 | 14 of 32 | 0.908 | 0 | 0 | match |
| 18135/search | `interaction.focusOrder` | 7 of 12 | 14 of 32 | 0.908 | 0 | 0 | match |
| 18174 | `interaction.routeChange.headingAfter` | 7 of 12 | 12 of 32 | 1.0 | 0 | 0 | match |
| 18174 | `structure.links` | 0 of 12 | 8 of 32 | 0.214 | 0 | 0 | match |
| 18182 | `transcript` | 5 of 12 | 19 of 32 | 0.179 | 0 | 1 | **no match: part 2** |

### 18182, `transcript`

One guidepup capture of the 16 on the page (box 7, pass 4, `fj-20261224T225333Z-3471c2`) read the line near the top without the
"English, " that NVDA says before it. Every other capture of 18182 in this run, of both backends, had "English, ". That capture's NVDA was
started fresh (`reused: false`), so a fresh NVDA does not always say it. Why was not traced.

Ours gave this value twice in the fourth comparison, on box 7, both times in captures that reused a running NVDA and are void under this
rule. No counted capture of either backend gave it in the third or fourth comparison.

## Empty pages, void and failed captures

- Empty pages: none, for either backend.
- Void captures: none. Failed captures: none. So there were no second tries.
- Jobs that never started: none. Sweeps only ours cut short: none.
- Some sweeps finished for neither backend, the same ones in every capture of a page: 18117 `graphics`, `headings`, `landmarks`, `links`,
  `lists`; 18135/search `formFields`, `links`; 18174 `headings`, `landmarks`, `links`, `lists`; 18182 `landmarks`, `links`. A match on
  those lists covers only what both reached.

## What the test cannot see

Four passes on two boxes catch a large difference, not a small one. If guidepup never varies in a field and ours gives another known value
half the time, a trial simulation of 250 runs flagged it in about 64% of them. 18174's `structure.links` is of that shape: guidepup's
captures agreed on each box, ours differed in 8 of 32 pairs, and the test lets it pass. A match means "no more different than guidepup
from itself, as far as 64 captures show". Part 2 can also fail by chance when guidepup gives a rare value once, as on 18182. The rule
still counts that as no match.

## After the run

Boxes 14, 7, 9 and 16 were deployed back to the manifest and our NVDA was removed from them, first time on each. Drift was recorded.

| box | away (limit 150 minutes) |
|---|---|
| 14 | 90 |
| 7 | 91 |
| 9 | 86 |
| 16 | 81 |

`fleet:status`, read at 2026-12-25T00:20Z from control's `main`:

```
fleet on the manifest — Windows: 26300.9711; Edge: 156.0.4314.42; NVDA: 2026.3.2; Worker code: e0750baae1d7c498; Display: 1920x1080; all 10 boxes that answered
```

No trial is listed. Boxes 2 to 5 are parked and box 15 did not answer. A smoke capture without a trial then finished on each of
the four boxes on worker code `e0750baae1d7c498` (box 14 `fj-20261225T000653Z-19217f`, box 7 `fj-20261225T002028Z-18d443`, box 9
`fj-20261225T002029Z-009c2d`, box 16 `fj-20261225T002029Z-1dc25e`). The fleet's pins did not move and guidepup stays installed.

## For the Owner

The verdict is no match, so the switch is not asked for and guidepup stays installed. One field and one part of the rule decided it:
`transcript` on 18182, part 2 (a value guidepup gave once and ours never did). Anything further is yours to ask for.
