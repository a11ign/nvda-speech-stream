# Spike report: our own NVDA speech stream beside guidepup (A11-794)

**Recommendation: do not switch yet. It would take the five things listed under "What it would take".** The stream is exact (5,932 of 5,932 utterances match NVDA's own log) and records what guidepup throws away, but it is not meaningfully faster than the way the worker runs guidepup today. Its case is the richer record, not speed.

The ticket's "a fixed 1 s wait on every key" is not what the worker pays. It runs guidepup in `"initial"` mode, so a step that speaks ends at its first utterance. The 1 s applies only to a silent step, and 138 of 5,775 measured steps (2.4%) were silent.

## What was measured

- **Hold:** two boxes, `a11y-worker-16` (box A) and `a11y-worker-14` (box B), from 15:47:53Z to 16:25:02Z (37 minutes of the 60). Both ran worker code `d27e9c0806f878a2`, which is 0.23.11 (A11-793's roll-out). Nothing was running, held or queued when they were taken.
- **How:** throwaway Ansible plays from the control plane. Each box had its two `nvda.ini` files saved with their SHA-256, `loggingLevel = DEBUG` set, and the add-on copied into guidepup's `extracted\userConfig\addons`, with `commands` off and `record` on (the add-on wrote every line to a file). Then a reboot. The four jobs of A11-790's method were submitted, labelled `A11-794`, one capture per page.
- **Captures:** 8 finished and 1 failed. Pages 18135, 18117, 18103, 18181 and 18118 on box A. Pages 18182, 18174, 18118 and 18181 on box B. **18501 has no capture:** nothing was serving the page at 16:07Z (the capture's own error, "nothing is serving ... no HTTP response at all"). The page had answered 200 at 13:5xZ. The row is missing, not zero.
- **Not done:** the client drive (step 5 of the plan). It needs `commands` turned on, which needs a reboot, and an interactive session. The plan says to skip it rather than run late. **The client's own keys were therefore never tested on a real box.** Its tests run against the add-on's Python core and a fake server only.
- **Restore, read back per box:** both `nvda.ini` files match their saved hashes (`6464EE56...E62F`, four of four), 0 `nvdaSpeechStream` folders, 0 leftover backups, the stream file is gone, the new `nvda.log` has 0 `IO` lines and does not name the add-on, `/health` reads `ready` and not `busy`, and no A11-794 lease is held (`fleet lease list`: none held).
- **Every figure below** comes from `measure/results/`, which `python3 -I measure/report.py` writes from the logs and streams of the hold. `python3 -I measure/totals.py` recomputes the totals quoted here. Only counts, times and a few short examples are committed. No raw log, capture or address is.

## Utterance match against NVDA's log

| | box A | box B | both |
|---|---|---|---|
| `Speaking` lines with text in the capture windows | 3,184 | 2,748 | **5,932** |
| stream `speech` events with text | 3,184 | 2,748 | **5,932** |
| matched in order | 3,184 | 2,748 | **5,932** |
| missing from the stream / extra in the stream | 0 / 0 | 0 / 0 | **0 / 0** |

**5,932 of 5,932 is 100%, against the bar of 99.9%** (guidepup's A11-790 figure, which this run reproduces: `measure/compare.py readthrough` prints 1585 of 1587 on A11-790's own files).

Read the match as narrow, in two ways:

1. **The log and the stream read the same NVDA function** (`speech.speak`). The match proves that nothing is lost on the way out of NVDA and over the socket's file twin. It does not prove that the audio was heard, and it says nothing about guidepup.
2. **The two are equal after one normalisation, not byte for byte.** The plan expected `raw` to equal the log line. It does not: **0 of 5,932 are byte-equal**, because NVDA adds or moves language-change commands and drops empty strings between `pre_speech`, where the add-on takes `raw`, and the log line. Comparing the non-empty strings and the non-language commands, in order, every line is equal (`compare.canonical`). `docs/protocol.md` says `raw` is "what the log holds"; **that is wrong and needs correcting** (it says they agree "whenever the language handling changes nothing", which is almost never).

The stream clock agrees with the log's: paired lines are a median of 15 ms apart (95th percentile 55 ms, largest 147 ms), from the add-on's `perf_counter` paired once with the wall clock in `hello`.

**The read-through figure**, A11-790's way (the first utterance of each `downArrow` step against the capture's transcript), is **1467 of 1469 from the stream and the same from the log**. The two missing are the one glyph on 18181 that A11-790 also found ("column 2, ←"), on both boxes. 18501 is not in it.

## One row per page

| page | box | NVDA lines | stream matched | read-through (stream) | key steps | saved at 150 ms (s) | saved at 250 ms (s) | lists beyond the gate's own noise |
|---|---|---|---|---|---|---|---|---|
| 18135 | 16 | 870 | 870 | 204 of 204 | 840 | 115 | 30 | transcript (DEBUG, see below) |
| 18103 | 16 | 557 | 557 | 112 of 112 | 534 | 83 | 28 | `focusEvents.log` (the gate has one pass: its noise is unknown) |
| 18117 | 16 | 926 | 926 | 317 of 317 | 913 | 112 | 19 | none |
| 18118 | 14 | 473 | 473 | 1 of 1 | 464 | 64 | 17 | none |
| 18118 | 16 | 477 | 477 | 1 of 1 | 463 | 63 | 17 | none |
| 18182 | 14 | 869 | 869 | 278 of 278 | 849 | 110 | 22 | transcript (DEBUG, see below) |
| 18174 | 14 | 1053 | 1053 | 468 of 468 | 1036 | 115 | 11 | none |
| **18501** | | | | | | | | **missing: no capture** |
| 18181 | 14 | 353 | 353 | 43 of 44 | 331 | 49 | 16 | none |
| 18181 | 16 | 354 | 354 | 43 of 44 | 329 | 48 | 16 | none |

## Time per step

A step is a key and what NVDA said until the next gesture. Both sides are measured from the same events, over 5,915 key steps. The time sums below (guidepup's floor, the stream's, and the saving) are over the 5,759 of them that have a Control press to pair with and a `settled` event.

- **guidepup's floor**, per step: the gap from its Control press to the key, plus the key to the first utterance (or plus 1,000 ms if the step is silent). The Control-to-key gap is **265 ms** at the median (90th percentile 273 ms) on both boxes. This is `CANCEL_DEBOUNCE_TIMEOUT`, paid before every action. Mean floor: **313 ms (box B) and 318 ms (box A) for a spoken step, 1,218 ms and 1,248 ms for a silent one.** It is a floor: it leaves out the worker's own work.
- **the stream's**, per step: the key to `idle`, under a settle window. No Control press comes first. The key reaches its first utterance in **33 ms at the median** (90th percentile 107 to 114 ms, largest 427 ms).
- **idle is not what ends a step beside guidepup.** 85 to 88% of steps (2,713 of 3,177 on box A, 2,418 of 2,738 on box B) have no `idle` of their own before the next gesture, because guidepup's Control press arrives within the window. Each of the 5,915 steps still gets an `idle` before the next key, whose `after` is at or past the step's own gesture (the client's rule): **0 steps are left without one.** The times here are computed offline from the recorded `settled` and `speech` events, which is what the plan intended.

### The settle window

Late utterances, by window, over both boxes' steps. A late utterance comes after `idle` would already have fired.

| window | late on box A | late on box B | what they are |
|---|---|---|---|
| 0 ms | 3,076 | 2,676 | NVDA's browser sends its focus event after the key returns |
| 50 ms | 650 | 488 | mostly Tab |
| 100 ms | 167 | 118 | Tab 140 and 108, Enter 20 and 6 |
| 150 ms | 37 | 35 | **Tab 18 and 25**, Enter 12 and 6, page loads |
| 250 ms | 12 | 14 | **Tab 0 and 7**, Enter 5 and 4, page loads, desktop steps |
| 500 ms | 7 | 3 | page loads, a title read and a desktop step only |

**No window up to 500 ms misses nothing on box A.** At 500 ms the remaining 7 (box A) and 3 (box B) are all not page walks: the "Loading page" and "Loading complete" that follow Control+Home, NVDA+T reading a title, and one `h` on the desktop. `idle` cannot know a page is still loading, so those need their own wait for the page, whatever the window.

**The choice is 250 ms**, the smallest window at which Tab, the arrows and the letter keys miss nothing on box A. On box B's pages it misses **7 Tab utterances** of 1,004 Tab steps across both boxes. 150 ms looks better and loses Tab's landmark context, which is the thing the stream is for. At 500 ms the stream is slower than guidepup's floor on a spoken step.

| window | spoken step, stream mean (B / A) | silent step, stream mean (B / A) | guidepup floor, spoken (B / A) | guidepup floor, silent (B / A) |
|---|---|---|---|---|
| 150 ms | 204 / 208 ms | 178 / 179 ms | 313 / 318 ms | 1,218 / 1,248 ms |
| 250 ms | 306 / 309 ms | 278 / 279 ms | 313 / 318 ms | 1,218 / 1,248 ms |
| 500 ms | 557 / 559 ms | 528 / 529 ms | 313 / 318 ms | 1,218 / 1,248 ms |

### What this saves, as an estimate

Over the 9 finished captures (5,915 key steps), at the chosen 250 ms:

- guidepup's floor sums to **1,943.4 s**, the stream's to **1,768.1 s**, so the stream saves **175.3 s, about 20 s per capture**. A capture takes 224 to 467 s of wall clock (from the job manifests), so that is 4 to 9%.
- **About 132 s of the 175.3 s comes from the 138 silent steps** (the 1 s wait). On spoken steps the saving at 250 ms is close to nothing (about 7 to 9 ms a step).
- At 150 ms the stream's floor would sum to 1,184.6 s and the saving to 758.6 s, about 84 s per capture, and it would lose Tab's context. Per page, in the table above.
- The stream's saving comes from dropping the Control press and the silent wait. Neither is measured against a run that did so; this is the two sides' floors from the same events, not a stopwatch on a worker.
- The worker's own comment says `{capture: true}` (a full 1 s debounce on every key, for complete announcements) "costs 3x". **That is the comparison the stream wins**: complete announcements at about the cost of `"initial"` (about 306 ms a step against about 313 ms), where `true` would cost about 1,265 ms. This run did not run `true`, so that figure is derived (265 ms plus 1,000 ms), not measured.

## What it records that guidepup does not

- **Utterances after the first.** In the read-through there are none (every `downArrow` step spoke once, as A11-790 found). **Tab has them:** 20 of 1,004 Tab steps spoke more than once, 29 later utterances in all. Every other key (`downArrow`, `NVDA+tab`, the letter keys) had 0. On Tab the first utterance is a landmark or list, and the control comes after it. The stream keeps all three; guidepup in `initial` mode keeps the first:
  - `main landmark`, then `search landmark`, then `Search OpenCourseWare, edit, Search OpenCourseWare, blank` (18135)
  - `list`, then `search landmark`, then `Search for:, edit, Search…, blank` (18117)
- **The source object**, labelled by how it was found: `caret` 79.5% (4,726), `event` 18.6% (1,103), `focus` 1.9% (114) of 5,943 `speech` events. A guess says `focus`, never `event`.
- **Time spent reading the source objects:** mean 8.2 ms, 95th percentile 39.7 ms, largest 68 ms, in NVDA's own speech path. That is 48.5 s over the 9 captures, about 5 s a capture. It does not show in the captures (next section) but it is a cost in NVDA, and it is paid per utterance.
- **Timestamps** on every event, and the trigger of every utterance (`key` 4,774, `event` 1,103, `unknown` 66, over both boxes).

## Did the add-on change the capture?

Each capture was compared, list by list (19 lists a capture), with the same page in A11-793's 0.23.11 gate job (`fj-20261221T112039Z-0aaef9`), whose two passes show the capture's own noise. Eight captures were compared. 18501 was not in the gate and has no capture here.

- Seven of the eight differ from the gate's first pass in **no list beyond the gate's own pass-to-pass noise**, apart from `interaction.focusEvents.log` and `interaction.formChanges`, which differ between the gate's own two passes on most pages (they carry timing).
- **Two transcripts differ by one entry each, and neither is the add-on.** 18135 reads `link, English, ABOUT OCW` where the gate has `link, ABOUT OCW`. 18182 reads `English, An official website of the United States government` where the gate has `An official website of the United States government`. **A11-790's own DEBUG-only captures (0.23.8, no add-on) have the same two entries.** So the `loggingLevel = DEBUG` setting that the witness needs causes them. A11-790 reported that DEBUG moved nothing; **for these two entries that is not so** (see "Found on the path").
- 18103 differs in `focusEvents.log` only, and the gate has one finished pass of 18103 (the other failed), so its noise cannot be measured.
- **Verdict:** the add-on did not change a list beyond what DEBUG and the capture's own noise change. This was measured with the add-on only listening (`commands` off).

## Resilience

The Owner's 15:35 decision asks for this section. Nothing here claims better resilience without a count.

### 1. Each guidepup workaround the worker carries

| workaround | where | with the stream |
|---|---|---|
| The speech-channel shim for a half-open NVDA Remote socket: wraps `tls.connect`, sets TCP keepalive, probes and resets the socket | `src/speech-channel.ts` | **Gone.** There is no NVDA Remote or TLS socket. Replaced by the add-on's 1 s heartbeat and the client's watchdog (3 s), tested against a fake half-open server (`client.test.ts`). Never tested against a real half-open socket. |
| Control before every action, then a 250 ms wait (guidepup's `CANCEL_DEBOUNCE_TIMEOUT`) | guidepup's `NVDAClient.js` | **Gone, in unit tests only.** The add-on emulates the gesture through `inputCore.manager.emulateGesture` and NVDA cancels speech on a key itself. **Not tested live** (the client drive was skipped), so whether an emulated key cancels exactly like a physical one is unknown. |
| The import that throws without NVDA (guidepup builds its screen reader at module scope), worked around by a lazy `await import` in `capture-setup.ts` and by splitting pure helpers out | `src/capture-setup.ts`, `src/file-version.ts`, `src/protocol-version.ts`, `src/capture-pure.ts` | **Gone for the client** (plain sockets, no NVDA import). **Still needed** while guidepup starts and stops NVDA (`nvda.start` 4 times, `nvda.stop` 3). |
| `"initial"` mode, chosen because `{capture: true}` costs a 1 s debounce on every key | `src/capture-setup.ts` | **Replaced by `idle`**, which gives complete announcements at about the cost of `"initial"` (see "What this saves"). |
| `waitForSpeechQuiet`, which reads `spokenPhraseLog` until it stops growing | `src/capture-setup.ts` | **Replaced by** `waitUntilIdle`. Page loads still need their own wait, as above. |
| `structureCrossCheck`, which flags an announcement cut short because `"initial"` keeps only the first phrase | `src/capture-pure.ts` | **Still needed** as a second opinion. The stream makes the fault rarer; it does not prove it cannot happen. |

Not workarounds the stream removes: starting and stopping NVDA, and loading the add-on at all. The add-on rides in guidepup's `extracted\userConfig`, which guidepup copies to `sessionUserConfig` at every start. A change to how guidepup lays out that folder breaks the install, silently.

### 2. What the stream does on a fault, from the code and the tests

| fault | detected or silent | evidence |
|---|---|---|
| NVDA restarts | **Detected** by a client: the socket closes, and the step waiting and every later call are rejected. The add-on's file twin starts a new `hello` and a new `seq`. | Unit-tested (`a socket that closes rejects the step...`). **Seen live once, in the record file only** (below): no client was attached. |
| NVDA hangs | **Detected late, and not as a hang.** The heartbeat comes from the add-on's sender thread, which keeps running when NVDA's main thread is stuck, so the heartbeat does not show it. The client finds it as a step that never reaches `idle`, after `stepTimeoutMs` (10 s). | The step timeout is unit-tested. **A hung NVDA was never seen or simulated.** |
| The socket drops mid-step | **Detected**: the step is rejected and the client is closed. There is no reconnect; the caller connects again. | Unit-tested. Untested live. |
| The add-on fails to load | **Detected**: no `hello` arrives, so `connect` fails ("nothing listening" or "no hello in 5000 ms"). If the port is taken the add-on sends an `error` event and keeps running. A throwing handler is an `error` event and the speech and the key still happen. | Unit-tested in Python and Node. **Loaded on 2 of 2 boxes after a reboot, and again after box B's NVDA restart.** |
| The sender's buffer fills | **Detected**: a `dropped` event with its count, and the client rejects the step instead of shortening it. | Unit-tested. Never happened live (0 dropped). |
| A key command is refused or fails | **Detected**: an `error` event carrying the command id. | Unit-tested. Untested live. |

### 3. What happened on the two boxes, counted

- **Events recorded:** 58,509 (31,336 on box A and 27,173 on box B). **Dropped: 0. Error events: 0. Gaps in `seq`: 0.** (Box B's `seq` restarts at its second `hello`; that is not a gap.)
- **Sessions:** 3 (box A one, box B two). **NVDA restarted once**, on box B at 16:07:51Z. Its log shows a normal exit (`NVDA exit`) within a second of the 18501 capture failing and the worker starting the next one, and a new start at 16:08:05Z. The add-on loaded again, wrote a new `hello`, and its stream matched the log for the rest of the hold (see the match above). No client was attached, so no reconnect was counted. **Reconnects seen: 0, because none could be.**
- **Missed idle: 0 of 5,915 key steps** had no `idle` before the next key. 2,713 and 2,418 had none of their own, for the reason above.
- **Longest silence on the stream:** 1,106 ms (box B) and 1,661 ms (box A), against a heartbeat every 1,000 ms. The client's 3,000 ms watchdog would not have fired falsely. A 1.7 s silence with a 1 s heartbeat means the sender thread was late by 0.7 s once; the cause is not known.
- **guidepup's failures on the same pages.** In this hold: **1 failed capture of 9, 18501**, "nothing is serving": the page server, not guidepup and not NVDA. NVDA restarted within a second of it. In A11-793's gate on the same eight pages (0.23.11): **1 failed of 14, 18103**, "CDP: no Page.loadEventFired within 30000ms": the browser, not the screen reader. **Neither fault involves the speech channel**, so this run cannot say the stream would have done better. Neither run showed a guidepup speech-channel failure (the half-open case the shim exists for), so there is **no count of one to compare against**. The shim's own docs describe a real fault; this hold did not meet it.

**What this adds up to:** the stream lost nothing and dropped nothing in 58,509 events, and every fault path is detected rather than silent in the tests. None of the fault paths was exercised live except one NVDA restart, which was seen in the record file and not through a client. **Better resilience than guidepup is not shown.** What is shown is fewer moving parts (no TLS socket, no Control press, no module-scope import) and a count of zero.

## What it would take to switch

1. **A decision that a transcript holding every utterance is wanted.** Recording more changes the evidence: on Tab, 20 of 1,004 steps gain 29 utterances. That needs a **full recapture and the chairman's pin decision** (an NVDA, Edge or worker pin change is his), and it is a change to evidence under ADR 0021 and ADR 0047.
2. **The client drive that was skipped**, in a second hold of at most 60 minutes: the client alone reads one page through the socket, with keys sent by the client, on a real box. Until then the claim "no Control press is needed" is untested. *A11-799 ran it on two boxes: see `docs/client-drive-report.md` (the figures above stay as they are).*
3. **A settle policy per key.** 250 ms for Tab, the arrows and the letter keys. Enter, Control+Home and anything that loads a page need a wait for the page, not a window. Under that policy, 7 Tab utterances were still late on box B's pages: that wants a measured second run before it is trusted. *A11-799 measured that second run: see `docs/client-drive-report.md` (the figures above stay as they are).*
4. **Which worker calls change.** `nvda.<call>(` matches 106 times in non-test `src`, of which `start` and `stop` (7) stay with guidepup and `press` (31), `spokenPhraseLog` (25) and `perform` (23) are 79 more. The other 20 (`lastSpokenPhrase` 8, `type` 3, `next` 3, `act` 2, `clearSpokenPhraseLog` 2, and 2 more) also need a client equivalent. This is a rewrite of the capture loop, not a swap of one import.
5. **Who starts and stops NVDA.** Guidepup does, and the add-on is installed in its config folder. Without guidepup, something else must start NVDA with the add-on installed, restart it when it exits (box B's did, once), and install the add-on through provisioning. That is out of this spike's scope and is a fleet change (Ansible, `control`).

**The upkeep per NVDA release:** the add-on uses NVDA's internals, not a stable API: `speech.extensions`, `inputCore`, `eventHandler` and others. `addon/test_nvda_names.py` checks every name against NVDA's source at a tag, and `windows-smoke.yml` loads it into a real NVDA. For each new NVDA both need to be re-run against the new tag and `lastTestedNVDAVersion` raised. The NVDA pin is the chairman's. A breaking rename would stop the add-on loading, which a client sees as a missing `hello`.

**The licence.** The worker is AGPL-3.0-or-later and this repository is GPL-3.0-or-later, which can be combined: GPL-3.0 section 13 and AGPL-3.0 section 13 allow it. **An Apache-2.0 package may not import the client** (Apache-2.0 code cannot take GPL-3.0 code into itself without becoming GPL-3.0 in the result). The add-on runs inside NVDA (GPL-2.0-or-later), taken under version 3 here. This is not legal advice.

## Found on the path

- **A11-790's report says DEBUG moved nothing, and its own captures show it moving two transcript entries** (18135 and 18182, above). Filed through `found-on-path.json`.
- **`docs/protocol.md` says `raw` is the log line's text.** It is not byte for byte (above). Fixed in this pull request.
- **`fleet:drift`, run from a stale `control` checkout, reports every box off the manifest** (it compares with the checkout's installed worker, 0.23.8, not the pin). The checkout at `/home/agent/repos/control` is a detached HEAD at #193. Reading each box's `/health` and A11-793's checkout showed the fleet was on 0.23.11. Not fixed: the shared checkout is not this ticket's.

## Done when

| line | where |
|---|---|
| the add-on and the client are on `main` with their tests | steps 1 and 2 (#1, #2) |
| a row for each of the eight pages, or named missing | "One row per page" (18501 missing) |
| the match, the times, the extra record and one recommendation | the sections above |
| `.acceptance/` recomputes the report's totals | `measure/totals.py` and `measure/report.py` |
| both boxes restored, with the read-back | "What was measured" |
