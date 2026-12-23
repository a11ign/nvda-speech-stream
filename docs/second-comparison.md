# The second comparison (A11-903, step 4 of 4)

**Verdict (2026-12-23): no match. guidepup stays, and A11-814's steps 9 to 13 do not run.** On 18174, guidepup given time to reach the
route change recorded another heading after it than ours did (`interaction.routeChange.headingAfter`), and no experiment shows why.
The run is also cut short: the guard page, 18117, did not run.

18181, the page that failed the first comparison, now matches: 47 lines and every list equal, on both boxes.

No new time saving is given. These runs are not a time measurement.

## What ran

Boxes a11y-worker-14 and -16, one-page fleet jobs. Worker 0.29.2, guidepup 0.41.1, our NVDA of run 51221135139 (NVDA 2026.3.2).
Box 14 ran guidepup then ours for each page, box 16 ours then guidepup. 18181, 18174, 18103 and 18118 by both backends on both boxes:
16 captures, all finished. Three more for the experiments.

The figures and job IDs are in `measure/results/second_comparison.json`. Its differences are those of
`measure/timed_comparison.py --pages 5 --boxes 2` on the 16 compared captures.

A first gate run on worker 0.29.1 read 47 lines on both backends, but our first line lacked `out of edit, `. Our backend left focus mode
before NVDA's buffer refresh, which guidepup does not; screenreader-worker 0.29.2 removed that. Those captures are not compared.

The captures took 40.1 minutes on box 14 and 38.2 on box 16, of the 45 allowed, the first gate run included. The guard would have taken
box 14 past 45, so it was dropped, as the plan says. It could not have changed the verdict.

## Page by page

| page | result |
|---|---|
| 18181 | Match. 47 lines from both, no list differs. Ours found focus mode, left it in one try and read in browse mode. |
| 18103 | Match by explanation: ours also lists "Back to top" in `structure.formFields` and `interaction.controls`. The experiment shows why. |
| 18118 | Match, and it proves little: both transcripts are 2 lines (`toggle button, not pressed`, `link`). |
| 18174 | **No match.** See below. |
| 18117 (guard) | Not run. |

## Causes and experiments

| page | difference | cause | experiment |
|---|---|---|---|
| 18181 (first comparison) | 2 lines against 47 | Our key reached NVDA before the document had taken focus, and focus mode then played no sound. | Fixed: the add-on reports the mode and the worker reads it. The pages above now match. |
| 18103 | "Back to top" listed by ours only | The button fades out, and our sweep asks for the next field before the fade ends. | **Passed.** Ours with no pause between keys lists it (9 fields); with `ownStepPauseMs: 500` it does not (8, as guidepup). Box 16, one run each. The 8-field form-field sweeps, guidepup's too, ended unfinished (`silent`); the 9-field ones finished. |
| 18174 | `dialogEvents`, `interaction.focusReveal`, `interaction.formChanges` | A deadline cut guidepup's full capture before these probes. | guidepup with `steps: 50` reaches them, and all three equal ours on both boxes. |
| 18174 | `interaction.routeChange` | The deadline explains why guidepup's full capture has none. It does not explain what the short one heard. | **Failed**, on `headingAfter` only. |

The 18174 experiment was to pass if all four fields equalled ours. Three did. The heading after the link was pressed:

- ours (both boxes): `Global Navigation, navigation landmark, Slashdot, visited, same page, link, heading, level 2`, the heading the link is in;
- guidepup, `steps: 50` (box 14, one run): `clickable, Stellantis to Pause All North American Production in Early 2027, link, heading, level 2`.

The captures do not show whether the backends, the shorter read before the probe, or the page account for it.

### 18174's other differences

- `transcript`, box 14: one line, where ours has `English` and guidepup does not. guidepup's own two boxes disagree on it too.
- `transcript` and `structure.links`, box 16: guidepup's page came up in another state before NVDA started (`pageSettled` `26/218/22/10`
  and 265 tab stops, against `26/220/22/10` and 266). The differing items are ones guidepup's own boxes disagree on. The odd capture was
  not taken again: it would have passed the 45 minutes.

## What a match is worth here

Many sweeps did not finish (`incomplete` in the figures file): on 18103 links for both backends and form fields for guidepup, on 18118
graphics, headings and links, and on 18174 headings, landmarks, links and lists. A match between two partial lists covers only what both
reached. None of ours cut short a sweep that guidepup finished.

18182 and 18135 were not compared. 18182's differences from the first comparison stay untraced.

## What is left

1. Explain or fix `headingAfter` on 18174: capture it with each backend at the same `steps`, and read where each one's cursor was when the
   probe asked for the next heading.
2. Run the guard, 18117, in the next comparison.

## After the run

Both boxes were deployed back to the manifest and read back, our NVDA was removed from both, and a smoke capture finished on each
(fj-20261223T051002Z-000f00 and fj-20261223T051002Z-1d633a: 20 lines, worker code 5936b67530156a24, NVDA 2026.3.2). Boxes 2 to 5 stayed
off. The fleet's pin did not move.
