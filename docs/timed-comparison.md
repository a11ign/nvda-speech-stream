# The timed comparison (A11-814, step 8 of 13)

**Verdict (2026-12-23): fail. guidepup stays, and steps 9 to 13 do not run.** Ours took 58.6% less capture time, over the 15% needed.
The lists do not match: on page 18181 our transcript holds 2 lines and guidepup's 47, on both boxes.

## What ran

Seven pages, each captured once by each backend on each of two boxes (a11y-worker-14 and -16): 28 captures in one-page fleet jobs, all finished.
Worker 0.28.0, guidepup 0.41.1, our NVDA of run 51164134896 (NVDA 2026.3.2). Box 14 ran guidepup then ours for each page, box 16 ours then guidepup.
Every figure is in `measure/results/timed_comparison.json`, written by `measure/timed_comparison.py --pages 7 --boxes 2`.

## Time

Capture time is the job's own start to finish for the capture, both boxes added.

| page | guidepup | ours | saving |
|---|---|---|---|
| 18103 | 606 s | 241 s | 60.2% |
| 18117 | 932 s | 424 s | 54.5% |
| 18118 | 541 s | 214 s | 60.5% |
| 18135/search | 932 s | 375 s | 59.8% |
| 18174 | 890 s | 387 s | 56.6% |
| 18181 | 396 s | 146 s | 63.2% |
| 18182 | 876 s | 354 s | 59.6% |
| **all** | **5174 s** | **2140 s** | **58.6%** |

Per box: 58.5% on 14 and 58.7% on 16. Without 18181, where ours read less: 58.3%.

## Why it fails: 18181

The page holds a text editor that takes focus. In both of our captures the Escape before the read left NVDA's focus in its "Cell editor" edit
field (our add-on's own record of the steps), so the line-by-line read moved inside an empty field, said `blank` twice and ended. guidepup read
47 lines. The structure lists, read after the field was left, match. The captures show what happened; they do not show why guidepup's NVDA
was in browse mode at the same point. The defect is in our stack (the driver or our build), not in the page.

It was not captured with our driver on NV Access's own NVDA, which would tell the driver from the build: the play installs only our build, and
either answer leaves the verdict as it is.

## What a match is worth here

- Many lists are partial: both backends ran out of the sweep budget on some of the same lists on 18117, 18118, 18135/search, 18174 and 18182,
  and on links on 18103 (`incomplete` in the figures file). A match between two partial lists covers only what both reached.
- On 18118 both backends' transcripts are 2 lines (`toggle button, not pressed`, `link`) on both boxes, although the structure sweeps found
  many more items. The transcripts match, and say almost nothing about the page.

## The other differences

| page | lists | what the captures show |
|---|---|---|
| 18135/search, 18174 | `interaction.routeChange`, `interaction.formChanges` | Explained: guidepup's captures ran out of time before the route-change probe. Ours reached it. |
| 18103 | `structure.formFields`, `interaction.controls` (ours has one more, "Back to top") | Explained by inference. The page shows that button only when scrolled more than 100 px and fades it out. The sweep's last check goes to the top and then asks for the next field: ours asks before the fade ends, guidepup after. The button is in both transcripts, and 42 earlier guidepup captures of the page never list it as a field. On box 14 guidepup's last request got no speech (`silent`, the list marked incomplete); on box 16 it ended normally. Not tested by experiment. |
| 18174 | `dialogEvents`, `interaction.focusReveal` (both boxes); `transcript`, `structure.links` (box 14 only) | Not fully traced. Ours' `dialogEvents` is `null` because the dialog watch could not be read (`not installed`), not because there were none. In box 14's transcript ours lacks `link` in places where guidepup has it. |
| 18182 | `structure.landmarks` (both boxes); `interaction.routeChange`, `formChanges`, `stateChanges` | Not traced. On box 14 ours heard nothing after the route change where guidepup heard the heading; on box 16 ours heard it. |

The rows that are not traced cannot change the verdict. A later comparison would have to explain them.

## The smoke before it (2026-12-22)

Page 18117 on box 14: guidepup 455 s, ours 209 s, guidepup 462 s. Ours matched the second guidepup capture on every list; the two guidepup captures
differed from each other. After the second, no process ran from our NVDA's folder. From the backend mark to `nvdaStart` ours took 3.9 s and guidepup
5.5 s. A stop's duration is not recorded; no capture marked a failed stop.

The first smoke, on worker 0.27.0, found that the worker read what NVDA was asked to say and not what it queued (`U.S.` against `U dot S.`). That was
fixed (`strings` on the add-on's `speech` event) before the runs above.

## After the run

Both boxes were deployed back to the manifest and read back, and our NVDA was removed from them. The first removal failed on box 14: a process
of ours had exited between the play listing it and stopping it. A second run removed it from both.
