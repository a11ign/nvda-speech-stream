# The third comparison (A11-933, step 2 of 2)

**Verdict (2026-12-24): no match. guidepup stays, and A11-814's steps 9 to 13 do not run.** The one cause is ours. Worker 0.30.9, the
release step 1 of this ticket made, records `""` for guidepup's `headingBefore` and `headingAfter`, so those two fields differ on all
four pages. The fix is a further screenreader-worker change. **A fourth comparison needs the Owner.**

**Time saving on these four pages: 52.8%** (ours 2834 s, guidepup 6005 s, 16 pairs). These captures read 50 lines each (`steps: 50`), so
this is not the same measurement as A11-814's 58.6%, which read whole pages.

## What ran

Boxes a11y-worker-14 and -16 (18174, then 18117) and a11y-worker-7 and -9 (18182, then 18135/search), each backend twice on each box:
32 captures, all finished, all on trial worker 0.30.9 (code `f95256a10655248c`, protocol 53). guidepup 0.41.1, our NVDA of run
51221135139 (NVDA 2026.3.2). Box 14 and box 7 ran guidepup first, box 16 and box 9 ran ours first. Two more captures on box 7 for the
landmark experiment. Job IDs, every difference and its verdict are in `measure/results/third_comparison.json`; the differences are those
of `measure/timed_comparison.py --pages 4 --boxes 2 --passes 2` on the 32 compared captures.

## Page by page

| page | saving | result | what differs |
|---|---|---|---|
| 18174 | 51.4% | **No match** | Both headings (recorded). Box 14, pass 2: one graphic (the page changed) and two links (guidepup's own two differ). |
| 18117 (guard) | 49.7% | **No match** | Both headings (recorded), nothing else. |
| 18182 | 52.4% | **No match** | Both headings (recorded). Box 7, pass 2: ours has no route change entry and no state change where guidepup has one of each. The rest is explained below. |
| 18135/search | 57.2% | **No match** | Both headings (recorded), nothing else. |

No sweep of ours was cut short where guidepup's finished. Many sweeps finished for neither backend (`incomplete` in the figures file), so
a match on those lists covers only what both reached.

## The one cause: guidepup's headings are not recorded

guidepup's `spokenPhraseLog()` returns its live array. Step 1's change to `firstHeadingFromTop` (`src/capture-probes.ts`) kept that
array and read its length after pressing `h`, by which time it held what `h` said, so the heading came out empty. Ours returns a copy and
is not affected. Its test's fake returned a copy too, which is why the tests passed.

The mark beside the probe (`headingFromTop.top`) still holds what guidepup heard: it ends with what `h` said. The script reads that into
`heardSame`. **It changes no verdict**: the rule compares what each backend recorded.

Of the 31 heading differences with a mark to read, ours heard the same as guidepup in 27. The other four:

- **18174, box 16, pass 1, `headingAfter`**: guidepup heard "Slashdot", ours "Stellantis". guidepup's own two captures on box 16 differ in
  the same way, so this is the ticket's first reason.
- **18182, box 7** (three): in one capture of each backend the page had no link when the probe read it. See below.

## The other differences

- **18182, box 7.** One guidepup capture and one capture of ours met a page with no link at the route-change probe (`firstLink` is
  `null`, and Control+Home read the page's address). Neither then followed a link or changed a state. guidepup's was pass 1 and ours was
  pass 2, so each pair differs one way, and both `routeChange.control`, `announced`, `nextFocusAfter`, `formChanges` and `stateChanges`
  differ. guidepup's own two captures differ, so the script gives `guidepupDiffers` or `pageChanged`. In pass 2 ours holds **fewer** items
  than guidepup in `formChanges` and `stateChanges`; those two are counted **no match**, under the ticket's rule for fewer items. Why the
  page was bare was not traced further; it is filed as a finding.
- **18182, box 9, `stateChanges`** (both passes): guidepup's own two captures differ in this item (the button "expanded" or "collapsed",
  with or without its landmarks). The script gives no reason, because ours matches neither as a whole; the reason `guidepupDiffers` is
  written by hand.
- **18182, `structure.landmarks`**: no difference this time. The last item is the icon in all eight captures, and in both runs of the
  experiment (`ownStepPauseMs` 0 and 500, box 7). The first comparison's "Back to Header" did not reproduce, so it stays unexplained.

## What the recordings showed before any box

| page | difference | cause |
|---|---|---|
| 18174 | `routeChange.headingAfter`: "Slashdot" or "Stellantis" | Ours has given both. `h` searches on from where Control+Home left the caret (`cursorManager.py` `script_topOfDocument`, `browseMode.py` `_quickNavScript`, at `release-2026.3.2`): from a link above the "Slashdot" heading it finds that heading, from the heading itself the next one. Each answer is right for the page state it met. This run shows guidepup giving both too. |
| 18182, box 14 | `routeChange.announced` and `formChanges[].after` empty | Our defect: speech that came after a silent Enter was filed as late. Fixed by step 1, in 0.30.9. |
| 18182, box 16 | `routeChange`, `formChanges`, `stateChanges` | guidepup's activation budget was spent. |
| 18135/search | `routeChange`, `formChanges` | guidepup skipped the probe on its deadline. |

## After the run

Boxes 7, 9, 14 and 16 were deployed back to the manifest and our NVDA was removed from them, 66 minutes after the first deploy (limit:
90). `fleet:status`, read at 2026-12-24T17:26Z from control's `main`:

```
fleet on the manifest — Windows: 26300.9711; Edge: 156.0.4314.42; NVDA: 2026.3.2; Worker code: e0750baae1d7c498; Display: 1920x1080; all 11 boxes that answered
```

No trial is listed. Boxes 2 to 5 are parked and did not answer. A smoke capture finished on each of the four boxes
(`fj-20261224T172644Z-15b000`, worker code `e0750baae1d7c498`). The fleet's pins did not move and guidepup stays installed.

## What is left, for the Owner

1. The heading fix is a11ign/screenreader-worker#216 and needs a release. Until then no worker from 0.30.9 should reach the fleet: guidepup's route-change
   headings are empty on it.
2. Whether to run a fourth comparison. The headings are the only recorded difference on 18117 and 18135/search. 18182 also has the bare
   page on box 7, which both backends met once.
