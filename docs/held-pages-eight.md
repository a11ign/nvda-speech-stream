# Eight held pages again, with our NVDA on worker 0.30.25 (A11-1033)

## Design, committed before the first job

This part is not edited after the first job. The design file is `measure/results/held_pages_eight_design.json`.

- **Release: 0.30.25, exactly.** It is the first release with both `screenreader-worker` #230 and #232, so it is the smallest
  step from the 0.30.21 of guidepup's captures. The core is one commit on A11-1005's trial commit that changes only the worker.
- **Our NVDA:** the build of A11-1005, run 51856297007. **The body:** A11-1005's, unchanged.
- **Pages, two captures of ours each, one a job, each page on one box.** `a11y-worker-14`: 18128, 18129, 18122, 18157.
  `a11y-worker-16`: 18176, 18114, 18123, 18158. Every page's first capture comes before any page's second.
- **guidepup:** A11-1005's captures of these pages, named by job id in the design file (the void one among them). Not
  captured again.
- **Judge:** A11-1005's `own_clock.py` and `forty_pages.py readers`, unchanged. It compares two readers only within one box,
  so `eight_pages.py join` copies the fetched jobs and names one box in the copies' manifests, keeping the real one as
  `capturedOn`.
- **A second try:** a void or failed capture gets one, on the same box. A capture of ours with no document or a hidden page
  gets none and is `no match`. Nothing is submitted that cannot end within 55 minutes of the first capture's start.
- **`announced`, for each page:** `same` when every value ours gave is one guidepup gave on the page. Where a line differs,
  the answer says whether guidepup's own two also differ there.
- **A11-1012#1** (18114, 18122, 18123, 18157, 18176): holds for a page when `announced` is `same`. It passes when all five
  hold.
- **A11-1012#2:** passes when the saving over those five pages is above 35%: one minus ours' seconds over guidepup's, over
  pairs.
- **A11-1013#1:** for each of 18128 (a count of suggestions in `focusReveal.revealedNames`), 18129 ("content info landmark"
  in `structure.links`) and 18158 ("clickable" in the transcript's first line), whether each capture of ours has it. It
  passes when all of them do. A11-1013 traced 18158's to a page reload, not to our reader, so each 18158 capture records
  whether the page was reloaded (`documentReplaced`).
- **18128's `announced`** cannot be compared where guidepup's probe was skipped at its deadline.

## Result

Captured 2026-12-27, 03:00:53Z to about 03:36Z. All 16 captures of ours counted at the first try: none failed, was void,
was hidden or ended in no document. No served hash of the eight pages differed from the design when judged. The first two
jobs, `fj-20261227T030051Z-24bc68` (18128, `a11y-worker-14`) and `fj-20261227T030053Z-15323f` (18176, `a11y-worker-16`),
ran worker code `46067681ca92f9ea`, the code of 0.30.25, as did the other 14. `measure/results/held_pages_eight*.json` hold
the figures and every job id. No page text is committed.

**The judge: `open`**, with `no match` over the words it read. `moreDifferent` 4.5 (p = 0.0062) and `onlyOwn` 18
(p = 0.0074) are no match; `onlyGuidepup` 5 (p = 0.47) is not. It is `open` because leaving out any one of 4 guidepup
captures (the two of 18128, the two of 18157) changes the verdict. No place is empty.

### `announced`, page by page

| page | ours | guidepup's two differ there | what differs |
|---|---|---|---|
| 18114 | differs | no | guidepup empty twice; ours "Loading page" twice |
| 18122 | differs | no | guidepup the page's name twice; ours empty once, the same name once |
| 18123 | differs | no | guidepup empty twice; ours empty once, "Loading page" once |
| 18157 | differs | no | guidepup "visited" twice; ours a long run of the page from "clickable, main landmark" on, twice (1524 characters) |
| 18176 | same | yes | guidepup empty once, "Loading page" once; ours empty twice |
| 18128 | guidepup gave none | no | guidepup's probe was skipped at its deadline, both times; ours "Loading page" twice |
| 18129 | same | no | |
| 18158 | same | no | |

For the four pages that differ, the activation that ends our probe ran #230's `preparation` (one cancel, not given up) and
ended on `endingEvent` `gainFocus`, as it did on 18176, which matches. **The cause is not traced.** The answers compare
`announced` only; the judge's other one-sided values are in `held_pages_eight.json`.

### The three After-merge lines

| line | answer | from |
|---|---|---|
| A11-1012#1 | **does not pass** | only 18176 is `same`; 18114, 18122, 18123 and 18157 differ |
| A11-1012#2 | **passes** | 38.3% saved on the five pages, over 10 pairs |
| A11-1013#1 | **does not pass as written** | 18128 and 18129 have their value in both captures of ours; 18158 has "clickable" in neither |

- 18128: both captures of ours hold the count of suggestions in `focusReveal.revealedNames`, and `revealStartReload`
  records a reload before the reveal walk.
- 18129: both hold "content info landmark" in `structure.links`.
- 18158: neither of ours was reloaded (`documentReplaced`) and neither has "clickable"; both of guidepup's counted captures
  were reloaded and have it. A11-1013 traced this one to the reload, not to our reader.

Job ids of ours, two a page: 18114 `030745Z-0904f8`, `030758Z-1eb606`; 18122 `030741Z-37e1a0`, `030753Z-2ad01b`; 18123
`030746Z-2aca00`, `030800Z-167177`; 18157 `030743Z-257ee2`, `030755Z-0cc003`; 18176 `030053Z-15323f`, `030756Z-3acb24`;
18128 `030051Z-24bc68`, `030749Z-314bf6`; 18129 `030740Z-13dee5`, `030751Z-1b09db`; 18158 `030748Z-0f77f8`,
`030802Z-0679a0` (each after `fj-20261227T`).

### Time

| 8 pages | guidepup | ours | saved |
|---|---|---|---|
| median seconds a capture | 389.1 | 234.9 | 39.6% |
| seconds over 16 pairs | 6139.0 | 3904.4 | 36.4% |

### What the run does not separate

Reader, release, box and day move together: ours is 0.30.25 on 14 and 16, guidepup's is 0.30.21 on other boxes a day
earlier. 0.30.22 changed the first buffer refresh for both readers, so a difference in a sweep or the transcript may be the
release's. These eight pages were chosen because they differed, so they say nothing new about other pages.

## Put back

14 and 16 were deployed with no trial (the play read both back on the manifest and cleared their trial records), and only
then was our NVDA removed. One guidepup capture of 18106 on each then finished on worker code `e0750baae1d7c498`:
`fj-20261227T034051Z-11190f` (14) and `fj-20261227T034051Z-2eff06` (16). `fleet:status` at 03:47Z:

```
fleet on the manifest — Windows: 26300.9711; Edge: 156.0.4314.42; NVDA: 2026.3.2; Worker code: e0750baae1d7c498; Display: 1920x1080; all 11 boxes that answered
fleet UNKNOWN — the 11 compared agree, and 4 of 15 could not be compared.
```

The 4 are `a11y-worker-2` to `5`, parked by the chairman's choice. No lease was held.

**For A11-933:** with both fixes our NVDA still gives an `announced` guidepup did not on four of the five route-change
pages, and saves 36% of the capture time on these eight. The switch is the person's.
