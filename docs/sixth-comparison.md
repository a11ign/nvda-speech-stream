# The sixth comparison: 18182 alone (A11-958)

**18182: no match.** The fifth comparison (`docs/fifth-comparison.md`) stays recorded as no match. Nothing is switched.

Figures: `measure/results/sixth_comparison.json`. The rule is `measure/repeat_comparison.py`, unchanged.
`measure/page_again.py` runs it with the same relabellings counted by tally, because listing them for eight captures of each
backend on each box is 165,636,900 combinations.

## Both runs of 18182, side by side

| | fifth (A11-944) | sixth (this run) |
|---|---|---|
| counted captures of each backend | 8 (4 on each of boxes 7 and 9) | 16 (8 on each of boxes 7 and 9) |
| fields that varied | `transcript` | `transcript` |
| fields that never varied | 33 | 33 |
| guidepup against itself (pairs that differ) | 5 of 12 | 7 of 56 |
| ours against guidepup | 19 of 32 | 66 of 128 |
| `p` | 0.179 | 0.0086 |
| new values from ours | 0 | 1 |
| guidepup's values ours never gave | 1 | 0 |
| lines without "English, " | 1 capture | none |
| time saved by ours | 52.8% | 53.9% |
| result | **no match** (part 2) | **no match** (parts 1 and 3) |

The two runs are not pooled, and neither licenses a value for the other.

### What decided this run

Both are in `transcript`, which holds 51 lines.

- **A new value (part 1).** Two of ours, both on box 7, read "graphic, Trending Arrow, Trending Right Now:". guidepup gave it in
  no capture of this run or of the third and fourth comparisons.
- **More different than guidepup from itself (part 3).** A line "blank" was read by 15 of guidepup's 16 captures and by 8 of
  ours. With it gone, the 51 lines end one line later. In the fifth run the counts were 7 of 8 and 3 of 8, the same direction, and the
  test did not find it at the 5% level. No capture of either backend in the third or fourth comparison (worker 0.30.9 and 0.30.10)
  read "blank".

Where the two come from is traced under "The 'blank' line and the second 'Trending' line"; why ours and guidepup meet them at different rates is
**not settled** by the stored captures.

## The "blank" line and the second "Trending" line

Traced from the 32 stored captures, with no box time, after the verdict. It changes neither the verdict nor the rule.

**NVDA did not speak "blank" in those captures because the cursor never read a blank line there.** No key outran the speech, our
stream lost nothing and our reader joined nothing: every down arrow around the line has exactly one utterance and ran to
`scriptDone`, and the utterance after `data.census.gov Search` is already the next line.

### The keys, one capture of each (ours, box 7)

Each row is one down arrow from `ownNvdaRecord.steps`. The number is the milliseconds from the key to the start of the speech. The record
holds **no clock time for the key and none for the end of speech**. "From" is the object at the cursor as the speech was made,
which is where the key before it had left the cursor.

| step | with it: `fj-20261225T045447Z-39afb2` | from | without it: `fj-20261225T045451Z-104f1f` | from |
|---|---|---|---|---|
| 28 | "data dot census dot gov Search, frame, clickable", 16 | heading | the same, 16 | heading |
| 29 | **"blank"**, 17 | section | "out of frame, graphic, Trending Arrow, Trending Right Now:", 16 | section |
| 30 | "out of frame, graphic, Trending Arrow, …", 18 | internal frame "data.census.gov Search" | "link, INTERNATIONAL DATABASE", 23 | graphic |
| 31 | "link, INTERNATIONAL DATABASE", 24 | graphic | "link, DATA TOOLS", 33 | link |

The next key therefore did what it should: it read the line after the last one spoken.

### The two "Trending" lines

In `fj-20261225T045456Z-3c660c` and `…396dc5` (both ours, box 7), step 29 said "out of frame, graphic, Trending Arrow, …" and step 30
said "graphic, Trending Arrow, …" again, **from the internal frame**, the position that reads "blank" in the eight captures that have
it. So our 16 captures are of three kinds:

| ours | captures | cursor stop inside the frame after "Search" | read there |
|---|---|---|---|
| "blank" | 8 | yes | "blank" |
| two "Trending" lines | 2 | yes | the graphic, which the next key then read again |
| neither | 6 | no | (no stop) |

guidepup had "blank" in 15 of 16 and neither line in 1 (`…12f6d1`); it keeps no record of where its cursor was.

**The served page did not differ in anything recorded.** All 32 loaded it from one server, `domCensus` is identical in all of them, and the page holds one "Trending Arrow" image. What the records do not hold is NVDA's buffer at that spot.

### The page is broken at that spot

The `data.census.gov Search` frame never renders. Its document asks for `/assets/index-f7c57a57.js`, and the frozen page server
answers **404**: it holds that file only under `/__o/data.census.gov/assets/`. The server's log on the earlier page host shows 404
for all 56 requests of that file by boxes 7 and 9 since 2026-12-24 22:00Z, and ai-server answers the same today. The frame's search field ("This is a type in text search
bar" in the file's source) is in no capture. So the line that varies is inside a frame that is empty only because of the snapshot.

### Does ours' speed cause it?

**Not by sending a key before NVDA speaks.** Whether reading sooner meets a different buffer is **not settled**.

| | ours | guidepup |
|---|---|---|
| time per line in the read-through (mean of 16) | 146 ms | 402 ms |
| key to speech, steps 28 to 30 | 15 to 39 ms | not recorded |
| buffer refresh to the first line | 0.41 to 0.46 s | 2.3 to 2.6 s |

So ours waits about 120 ms or more after speech starts before the next key, and reaches this line about 4 s after the refresh where guidepup takes about 12 s. Inside ours the pace does not predict the line (141 to 149 ms per line with it, 140 to 159 ms
without), and the one guidepup capture without it ran at guidepup's usual pace. The two backends differ in both pace and start delay
in every capture, so these captures cannot separate those from anything else that differs between them. The 53.9% is the whole capture's
time, not the pause at this line.

### The smallest fix

1. **The page, which is certain to be wrong:** `middleware/agreement/frozen_pages.py` in `a11ign/announcement-emulator` should
   answer a mirrored frame's root-relative request (`/assets/…`) with the file it holds under `/__o/<host>/assets/…`. The widget would
   then render as it does live. Whether that ends the variation is not known before a capture of the repaired page, and it changes
   what every backend hears there.
2. **To settle why ours differs**, one capture of ours that lacks "blank" and one that has it must record NVDA's buffer: its text and
   control fields between the "Search" line and the "Trending" line at the start of the read-through, and the cursor's buffer offsets
   after each of steps 28 to 30. That belongs in `addon/globalPlugins/nvdaSpeechStream/__init__.py` of this repository, beside the
   `from` it already records.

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

### What this run says about that cause

It neither supports it nor rules it out: the value did not come up. All 32 captures read "English, " on line 2.

| | NVDA start | restarts | unasked "English" before the first command ended |
|---|---|---|---|
| guidepup, 16 captures | 4.2 to 9.7 s | 1 capture | cannot be seen |
| ours, 16 captures | 4.4 to 5.4 s | none | none |

The one slow guidepup start (9.7 s, `fj-20261225T045446Z-12f6d1`) followed a restart of NVDA, and that capture read "English, ".
All 32 started NVDA fresh (`reused: false`).

## The run

- **Page host:** ai-server, port 18182, for both backends. The ticket records this in
  [Decisions](https://linear.app/a11ign/issue/A11-958/our-nvda-stack-against-guidepup-trace-the-one-line-18182-read-without):
  snapshot page-043 (`63bd3ae8`) served by code `27c7624`. The answers from ai-server and from the host the earlier runs used had the
  same md5, `5ac87cc8578f086e730d6753deb7e8eb`.
- **Versions:** worker 0.30.12 (code `37e32ccdf48c6c70`, core `49ae2e76`), guidepup 0.41.1, our NVDA of run 51221135139 (NVDA
  2026.3.2), Edge 156.0.4314.42, Windows 26300.9711.
- **Order:** box 7 guidepup then ours, box 9 ours then guidepup, eight times each, one job each. The 32 job IDs are in the figures.
- **Smoke before it:** one capture on each box with the new page host, on the pinned worker, both finished
  (`fj-20261225T042305Z-302b83`, `fj-20261225T042410Z-07ef88`).
- **Counted:** 32 of 32. No void, failed, empty or bare capture, no job that never started, and so no second try. Both backends left
  the `landmarks` and `links` sweeps unfinished in every capture; ours cut no sweep short that guidepup finished.
- **Box time:** captures ran 73 minutes on box 7 (04:54 to 06:07Z) and 72 on box 9 (05:12 to 06:24Z).

### The boxes afterwards

This report was finished while boxes 7 and 9 were still being put back from the trial. Where they ended is in a comment on
[the ticket](https://linear.app/a11ign/issue/A11-958/our-nvda-stack-against-guidepup-trace-the-one-line-18182-read-without).

## The first run: incomplete, recorded and not used

An earlier run the same night loaded the page from the usual host: 5 of 32 captures finished and 27 ended with
`CDP: no Page.loadEventFired within 30000ms`, on both backends and both boxes, before NVDA was started. Four check captures failed
the same way and no second try was used. It is **evidence for neither side**, none of it is pooled, and its figures are in
`measure/results/sixth_comparison_incomplete.json`.

The page host's network is the likely cause. From that host, in the same hours, 5 of 20 new connections to github.com took 1 to 5 s
where the rest took under 12 ms, and its page server logged a connection from box 7 as `Connection timed out`. What broke the
network is not known from here. Our NVDA was removed from boxes 7 and 9 afterwards and both were deployed back to the pinned
worker by 02:33Z, each under 90 minutes after its trial started.

## For the Owner

The verdict for 18182 is no match: ours misses a "blank" line far more often than guidepup, and twice read the "Trending" line
again. Both sit in a search frame that never renders on the frozen page. The switch is the chairman's decision and is not asked for
here. No pin moved and guidepup stays installed. Settling the "English, " cause would need what NVDA says before the first key kept
for guidepup too.

Both fixes the trace names are filed: **A11-963** (the page server's 404 for a mirrored frame) and **A11-964** (record NVDA's buffer,
start reading when it has settled, then the seventh comparison).
