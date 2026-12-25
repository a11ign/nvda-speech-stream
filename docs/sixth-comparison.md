# The sixth comparison: 18182 alone (A11-958)

## Why one 18182 capture lacked "English, "

Written and committed before any box was touched for this run. The cause is **named, not fixed**.

The capture is `fj-20261224T225333Z-3471c2` (guidepup, box 7, pass 4 of the fifth comparison). The figures below come from
`measure/page_again.py --table` over the 141 captures stored from the third, fourth and fifth comparisons and A11-943, 41 of them
of 18182.

### Certain, from NVDA's source (commit `4bdd1e4c`, the one `nvda/pin.json` names)

`getSpeechSequenceWithLangs` in `source/speech/languageHandling.py` names a language only when it differs from
`_speechState.lastReportedLanguage`, and then records it. That value is `None` when NVDA starts speech (`SpeechState` in
`speech.py`), and in these two files nothing else sets it: a page load does not clear it. So on this page NVDA says "English"
once in the life of its process. The line lacks "English, " when that same NVDA has already said it.

### What the captures show

- Of the 41 captures of 18182, 7 lack "English, " on line 2. Six of them reused an NVDA, after another capture of the page on that
  box. The seventh is the capture above, whose NVDA was started fresh.
- Two captures reused an NVDA and still have it: the first guidepup capture on box 7 in the third and in the fourth comparison. A
  reused NVDA that has not yet spoken English text fits the source.
- Of 15 guidepup captures of 18182 with a fresh NVDA, 14 have it and 1 does not.

### What differed in that capture

- Its NVDA took **12.3 s** to start. The other 60 fresh guidepup starts in the four stored sets, over the four pages, took 4.0 to
  6.2 s (median 4.5).
- Nothing shows a second start attempt. The record has no `nvdaStartAttempt`, `nvdaRecycle` or `speechChannelRestart` mark.
  guidepup 0.41.1 can also retry once inside its own `start` without a mark, after 30 s without NVDA joining (12.3 s rules that
  out) or after the process fails to spawn (the record cannot rule that out).
- Its page shape, count of tabbable elements, load and settle times, focus (`iframe`), first phrase heard and buffer marks are like
  those of the other guidepup captures on box 7.

### Probable, not proven

NVDA spoke English text by itself before line 2 was read, which used up the announcement. Our backend's records show that this
happens. In `fj-20261224T225809Z-177e24` and `fj-20261224T225812Z-34fa5d` (ours, box 9), `ownNvdaRecord.late` holds a phrase no key
caused, starting "clickable, English, ", heard about 4 s after NVDA's first focus speech and before the first command had ended
(the record never saw that command's key marker come back). In both, the
liveness check then heard nothing, so the worker restarted NVDA, and the new process said "English, " again on line 2. Had the
liveness check been answered there would have been no restart, and by the source line 2 would have lacked it.

### What the records cannot show

guidepup keeps only the first phrase of each command and drops what NVDA says between commands (`NVDAClient.js`), so the odd capture's record cannot
show an earlier "English". **The one record that would** is everything NVDA spoke from its start to line 2 in that capture,
which `ownNvdaRecord.late` already holds for ours.

### Is it how a backend starts NVDA?

Partly, so it is named here and not fixed. Both backends start NVDA with the page already open, so either NVDA can speak first. What
differs is that guidepup leaves no trace of it. Nothing shows a fault in our start.

## The run: incomplete, because of the network

**18182 was not compared.** 5 of the 32 captures finished and 27 failed to load the page, so 27 places are empty. The unchanged
rule calls a run with an empty place `no match` and `incomplete`, and `measure/results/sixth_comparison.json` records that. It is
**not a finding about either screen reader**: the failed captures ended before NVDA was started and are evidence for neither side.
The fifth comparison stays recorded as no match, and nothing here changes it.

### What happened

- Worker 0.30.12 (code `37e32ccdf48c6c70`) on boxes 7 and 9, 16 captures queued on each, in the fifth's order and with its body.
- The 27 failures say `CDP: no Page.loadEventFired within 30000ms`: the first at 01:19Z, on both boxes and both backends.
- No second try was used. Before using any, one check capture was run on each box, twice (01:49Z and 01:55Z). All four failed the
  same way. The job IDs are `fj-20261225T014953Z-0cddcc`, `fj-20261225T014954Z-314210`, `fj-20261225T015520Z-00142a` and
  `fj-20261225T015521Z-21b71a`. They are not part of the comparison.

### Why the network

- New connections from the machine that serves the page were slow or failing in the same hour: at 02:11Z, 5 of 20 connections to
  github.com took 2 to 5 s where the others took under 12 ms, and deploys failed with connection timeouts to github.com and to the
  control plane.
- The page server logged a connection from box 7 as `Connection timed out` at 01:37:12Z, and the page itself was served in under
  1 s when asked for on that machine.

What broke the network is not known from here.

### The 5 captures that finished

All 5 had a fresh NVDA, started in 3.9 to 5.5 s, and read "English, " on line 2. They are too few to say anything about the cause
above or about a match.

### The boxes afterwards, as of 03:23Z

- Our NVDA was removed from boxes 7 and 9 at about 01:58Z, and both were deployed back to the pinned worker by 02:33Z (worker code
  `e0750baae1d7c498`). Each was on the trial for under 90 minutes.
- `fleet:status` still lists both as on trial for A11-958. The boxes are on the manifest; the listing was not cleared, because every
  later deploy stopped on a timeout to github.com or to the control plane.
- Both smoke captures without a trial failed to load the page (`fj-20261225T032052Z-1f03c9` on box 7,
  `fj-20261225T032053Z-08d376` on box 9), so **no capture has yet finished on the manifest's worker code** on either box.
- Box 9's `/health` answered at 02:47Z and timed out at 03:23Z, while the machine still answered on the local network.
