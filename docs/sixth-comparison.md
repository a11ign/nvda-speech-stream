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
