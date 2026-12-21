# The client drive on two boxes (A11-799)

A11-794's report (`docs/spike-report.md`) said "do not switch yet" and named five conditions. This report answers the two a measurement can answer (2 and 3) and costs the smaller option, listen-only. **It does not recommend switching, and it does not recommend listen-only.** What is now known is below; the choice is the chairman's. No pin, worker code, `control` file or capture evidence changed.

## The three answers

1. **Is a Control press needed? Not in what was measured.** The client alone pressed 920, 868 and 866 keys on three pages (18117, 18135, 18182) with `commands` on and no Control press from us. Its read-through matched guidepup's capture of the same page on 317 of 317, 203 of 204 and 278 of 278 entries. An emulated key cancelled speech in 60 of 60 trials, as a key injected with `SendInput` did (60 of 60); with no key at all 0 of 60 were cancelled. **Not tested: a hand on a real keyboard**, so "as a physical key does" stands on the injected key.
2. **Does the settle policy hold? For arrows and letters, yes. For Tab, no.** On pages not used to choose it, 480 steps on arrows and letters left 0 late utterances. Tab left 31 late utterances in 28 of 551 Tab steps at 250 ms. The late Tabs are not one page's and not one box's: 18182 shows them on box A as well.
3. **Which faults are silent? One, in 2 of 6 trials: NVDA's main thread suspended after its first utterance.** The step then ends with that utterance and an `idle`, and the rest arrives 15.6 s later. Every other fault that landed on a step was detected. Five of six NVDA restarts did not land mid-step (below), so that fault is mostly untested.

## What was run

One hold of two boxes, `a11y-worker-16` (box A) and `a11y-worker-14` (box B), the same worker code `d27e9c0806f878a2` on both, under a `maintain` lease taken at 17:49:22Z and released at 18:33Z (about 44 minutes of the 60). A11-794's method: `nvda.ini` saved with its SHA-256, DEBUG logging, box A installed and checked before box B was touched, a restore and a read-back. Changes from A11-794: `commands` on as well as `record`; the drive ran as a one-shot scheduled task in the interactive session at `limited` level, as the worker's own task does; the restore also removes the drive's task, folder, processes and Edge profile copy. Both boxes ran at once. The drive and the replay keys are those of step 1 (#4). Nothing was cut by the minute-30 and minute-45 rules: both sequences finished at about minute 41.

Two things went differently from the plan, both in the drive and both found on box A:

- The first replay of 18117 stopped its read-through at the first key (`NVDA+upArrow` did not reach `idle` in 10 s), because the drive aborted a whole part on any step error. A step that never goes quiet is now a failed step and the part goes on; two in a row, or a closed socket, stops it. 18117's read-through was run again alone (329 steps, no error) and that is the figure above. 18182's read-through ran in full both times (313 steps each).
- The drive's own verdict "silent" (the step finished normally but its content is none of the clean runs') was wrong for most trials. Tab moves focus, so no step equals an earlier clean run. Every "silent" trial was checked against the add-on's own record file, and `drive_faults.json` counts the check apart (see c).

## a. Does an emulated key cancel speech?

A long read (`NVDA+downArrow`) was started and one key was pressed while it spoke. 10 trials of each way, key and box (all 10 were run; the early stop needs five trials to agree on whether `cancel` came *and* on its order against the new speech, and the order varied).

| way | trials | `cancel` came | before the key's new speech | after it | no new speech |
|---|---|---|---|---|---|
| our client | 60 | 60 | 34 | 26 | 0 |
| `SendInput` | 60 | 60 | 0 | 38 | 22 |
| no key | 60 | 0 | 0 | 0 | 0 |

Per key and box the same holds (`measure/results/drive_cancel.json`). The median time from the key's `gesture` to `cancel` is 2 to 17 ms for our client and 12 to 43 ms for `SendInput`; the largest is 255 ms.

- **The answer to "does it cancel": yes, in every trial.** The long read ended each time and the new speech was the key's.
- **The order differs and is unexplained.** With our client `cancel` came before the new speech in 34 of 60; with the injected key in none, because its `gesture` event has no command id and the new speech is already out. This may be the way the two keys enter NVDA and not NVDA's behaviour. The replay below does not show a harm: its lists equal guidepup's.
- **An injected key is not a physical one.** It goes through the same NVDA keyboard hook guidepup's keys reach NVDA by, but nobody pressed a keyboard.

## The replay, list by list

The client pressed the keys guidepup pressed on each page (taken from A11-794's saved stream, split into parts, the focus reset before the Tab walk as the worker does). The lists it rebuilt were compared with guidepup's capture of the same page from A11-794's run. The same comparison on A11-794's own stream (`drive_baseline.json`) gives the script's own error, so a difference beyond it belongs to the client.

| page | steps run of planned | read-through matched | lists that differ from the baseline's counts |
|---|---|---|---|
| 18117 | 920 of 920 | 317 of 317 | `structure.links` (47 equal, 0 changed; baseline 46 and 1), `transcript` (317 equal, 0 changed; baseline 315 and 2) |
| 18135 | 868 of 868 | 203 of 204 | `transcript` (203 equal, 2 missing; baseline 203 equal, 1 missing) |
| 18182 | 866 of 866 | 278 of 278 | `interaction.focusOrder` (131 equal, 2 missing; baseline 133 equal), `transcript` (279 equal; the baseline has 308 rebuilt entries, the client 300) |

- Where the client differs it is **no worse than the baseline, except two entries**: 18135's read-through is one entry short (203 of 204, the baseline 204 of 204), and 18182's focus order has 2 entries missing that the baseline has. 18182 was replayed on box A, and its plan and capture are box B's.
- The other lists (headings, links, landmarks, form fields, graphics, lists, frames) equal the baseline's counts, the unmatched part of them being the baseline's own error (for example 18117's 12 missing headings).
- DEBUG is on in both the client's run and A11-794's, and A11-794 found it moves one transcript entry on 18135 and on 18182. A11-793's gate captures give the normal difference between two passes, and none of the three pages differed there.
- **Page waits:** 69 steps ended on a page wait (Enter, Control+Home, NVDA+F5). All 69 were `complete` and quiet, after 514 to 650 ms. None ran out. These pages were already loaded when the key was pressed: **a page that is still loading when Enter is pressed was not tested.**
- **Time per step**, median: down arrow 285 to 290 ms, letters 283 to 314 ms, `NVDA+tab` 288 to 301 ms, Tab 381 to 418 ms. A11-794's guidepup floor for a spoken step (the 250 ms wait after Control plus the first utterance) is a mean of 312.6 ms, 1,218 ms for a silent one. The two are measured differently (the client's step ends at `idle`, the floor is computed from guidepup's own events), so the nearness of arrows and letters to the floor is a statement of order, not a saving.

## b. Late utterances per key, on pages not used to choose the policy

Pause mode: after each `idle` the client pressed nothing for 750 ms and counted speech in that time as late. Pages 18146, 18148 and 18160 (not among A11-794's eight pages) on box B, the whole Tab walk (each Tab with `NVDA+tab`, as the replay does) then 100 down arrows and 60 letters. 18182 on box A, Tab walk only.

| page | box | steps | Tab steps | Tab steps with a late utterance | late utterances | how late (ms after `idle`): min, median, max |
|---|---|---|---|---|---|---|
| 18146 | B | 460 | 150 | 8 | 8 | 16.8, 75.5, 214.2 |
| 18148 | B | 460 | 150 | 3 | 3 | 38.1, 72.5, 179.3 |
| 18160 | B | 396 | 118 | 10 | 10 | 0.4, 21.0, 103.9 |
| 18182 | A | 266 | 133 | 7 | 10 | 0.4, 115.9, 348.0 |

- **Tab at 250 ms is not settled**: 28 of 551 Tab steps (5.1%) and 31 late utterances. A11-794 left 7 on box B; 18182 on box A leaves 10 on 7 steps, so **it follows the page, not the box**, and the other three pages show it as well. Whether a longer window fixes it was **not tested** (only 250 ms was run). A11-794's own data, from pages at 500 ms, had none on Tab; the largest late utterance here is 348 ms after `idle`.
- **Arrows and letters hold**: 480 steps (300 down arrows, 180 letters), **0** late utterances. `NVDA+tab` steps had none either.
- The guidepup captures keep only a step's first utterance, so a late Tab utterance is not in any list. The replay's lists equal guidepup's (above), which is why this shows in the timing and not in the lists.

## c. Faults, live and counted

Each fault ran on each box the plan's number of times, on a Tab step (page 18117), after three clean runs of the step. **Detected** means the client reported an error; the seconds run from the fault to the error. A trial was also checked against the add-on's own record file (`drive_faults.json`, `checked_*`): a trial the drive called silent is **cut off** when speech of that step arrived more than a second after its `idle`, and **finished before the fault** when the step's `idle` came and nothing of it came after.

| fault | trials | detected | seconds to detect (min, median, max) | found by | not detected | after a fault a new client read a step within |
|---|---|---|---|---|---|---|
| NVDA killed on the step's `gesture` | 6 | 5 | 0.03, 0.04, 0.29 | closed socket | 1: finished before the fault | 4.3 to 8.3 s |
| NVDA restarted on the step's `gesture` | 6 | 1 | 0.73 | closed socket | 5: finished before the fault | 4.6 to 6.5 s |
| socket closed (proxy) | 10 | 10 | 0, 0, 0 | closed socket | 0 | 0.5 to 1.0 s |
| socket quiet, open (proxy) | 10 | 10 | 3.0, 3.03, 3.75 | heartbeat | 0 | 0.4 to 0.6 s |
| main thread suspended before the key | 6 | 6 | 10.32, 10.35, 10.8 | step timeout | 0 | 0.4 to 0.5 s |
| main thread suspended on the `gesture` | 6 | 5 | 3.02, 9.99, 10 | heartbeat 2, step timeout 3 | 0 (1 not counted: Windows gave no answer for the thread) | 0.4 to 0.7 s |
| main thread suspended after the first utterance | 6 | 4 | 3.59, 3.62, 3.66 | heartbeat 4 | **2: cut off, silent** | 0.5 s; 10.9 and 11.0 s in the two silent trials |

- **The silent fault is real and only seen on box B.** In both trials the client received one utterance and an `idle` 259 and 267 ms later, and the step looked complete. The rest of the announcement came 15.6 s later, when the thread was resumed (the add-on's record shows it). On box A the same fault was detected three times in 3.6 s: there the stopped thread held Python's lock and the heartbeat stopped with it. Which of the two happens depends on where the thread stops. Both are "suspended"; one is silent. 3 trials a side cannot say how often.
- **A suspended thread is otherwise detected, but late**: 10.3 to 10.8 s by the step timeout when the heartbeat does not show it (the sender thread keeps running), 3 s when it does.
- **Kill and restart: 6 of 12 landed on the step, 1 of 6 restarts did.** The helper's kill took more than 460 ms to land once, and a restart replaces the running NVDA only after about 3.7 s, long after a 0.4 s step. In these 6 trials the old NVDA finished the step and `idle` came, so the step was whole. **A restart in the middle of a step was therefore not tested in 5 of 6 trials**; the one that landed was detected in 0.73 s. NVDA is gone when the next call is made and that call fails, which is the closed-socket check. A client waiting on a step of several seconds would be in the case that was seen once.
- **Not detected is not the same as wrong.** The 6 trials the drive called silent for kill and restart were whole steps. The drive's rule (content differs from a clean run) is wrong for Tab and is not used for the counts above.
- **Recovery** is the time for a new client to connect and read a step: under a second for the socket faults and the suspensions, 4 to 8 s after NVDA is killed or restarted. A new client always succeeded (0 of 50 trials never recovered). There is no reconnect inside the client; the caller connects again. What a reconnect would need: a new `connect` after `closed`, a fresh `hello` and `seq` (the add-on starts both again after a restart), and the caller deciding whether the step it lost is repeated.

## Restore and read-back

Restore removed the add-on from `extracted\userConfig` and `sessionUserConfig`, put each `nvda.ini` back (`match=True` on both of each box), stopped the drive's processes, deleted its task and folder, removed the stream file and rebooted. Read-back, both boxes: `addon_folders=0`, `stream_file=False`, `drive_folder=False`, `task_left=False`, `drive_procs=0`, `leftover_baks=0`, `io_lines=0`, `names_addon=0` in the new `nvda.log`; both `nvda.ini` files have SHA-256 `6464EE5691A4914571031F8E0E5D232376E72CC577D1662E2C73184265E7E62F`, the hash saved before the install; `/health` is ready on worker code `d27e9c0806f878a2`, the same as before; no A11-799 lease is held.

## Conditions 2 and 3 of the spike report

- **Condition 2, the client drive: met for what was measured, with one limit.** The client alone read three pages with no Control press, its lists equal guidepup's within the script's own error (two entries short of the baseline, above), and an emulated key cancelled in every trial. The limit: the comparison key is an injected one, not a hand on a keyboard, and the order of `cancel` and new speech differs between emulated and injected keys.
- **Condition 3, a settle policy per key: partly met.** Arrows and letters hold at 250 ms (480 steps, 0 late). Page loads were all ready when the key was pressed (69 of 69), which says nothing about a page still loading. Tab does not hold at 250 ms (28 of 551 steps), on four pages and both boxes. A window for Tab, or a rule that keeps the late utterances with their step, is not yet measured.

## Not run, and still untested

- A hand on a real keyboard, and a physical key beside the emulated and the injected ones.
- Form filling and typing; pages that open dialogs; key names outside the replayed pages (for example `NVDA+F5` as the first key of a loading page).
- A page still loading when Enter is pressed; the page wait ran 69 times on loaded pages.
- Long runs over many captures; more than three pages replayed; the replay of 18182 on box B (it ran on box A only); the replay of the pause-mode pages.
- Other NVDA versions, other worker code, other Edge versions: one NVDA (2026.1.1), one worker code.
- A restart of NVDA in the middle of a step (5 of 6 landed after the step); a kill that lands within 460 ms (1 of 6 landed later than that); one suspension on box B that Windows did not confirm and that is not counted.
- A window longer than 250 ms for Tab.
- The cause of the order difference between emulated and injected keys, and of the 1.7 s heartbeat gap A11-794 saw.
- How often the silent suspension happens: 2 of 6 trials, 2 of 3 on one box and 0 of 3 on the other.
- Reconnecting inside the client (not built; costed above).
- Conditions 1, 4 and 5 of the spike report.
- Nothing the minute-30 and minute-45 rules would have cut: nothing was cut.

## Listen-only beside guidepup, and what it would cost

Listen-only is our add-on recording beside guidepup, `commands` off, with the capture loop unchanged: guidepup still starts and stops NVDA and presses every key. Every size below is an **estimate** (the author's, not measured) and none of it is built.

- **Gains.** Every utterance of a step (guidepup keeps the first, and 20 of 1,004 Tab steps had more), the times of each, and the source object (`caret` 79.5%, `event` 18.6%, `focus` 1.9% of 5,943 events in A11-794). **Does not gain** speed, or freedom from guidepup's workarounds: guidepup still presses the keys, still does its Control press and 250 ms wait, and the speech-channel shim and the module-scope import workaround stay.
- **Installing it.** The add-on has to be inside guidepup's `extracted\userConfig\addons\nvdaSpeechStream`, which guidepup copies into `sessionUserConfig` at every start (it did on both boxes here). In provisioning that is a new task after "Install NVDA, and refuse a gutted one" in `control/ansible/roles/worker/tasks/nvda.yml`, beside the tasks that patch every `nvda.ini` (`a11y_speech_viewer`, `a11y_nvda_updates`), with a read-back in `roles/worker/tasks/verify.yml`; the add-on's files would come from a release of this repository, and the settings file would say `commands` off and a record path outside the folder guidepup lays out. Estimate: one new task and one module, about 150 lines of Ansible and Python and a test. **When guidepup lays out its config folder again** (`@guidepup/setup install nvda` run again, or a guidepup or NVDA version that changes the folder name `0.2.1-2026.1.1`) the add-on is gone and nothing says so: the capture still succeeds and the record is empty. The read-back would have to be a check of the stream, not of the files: a `hello` in the record after the first capture, reported through `/health`.
- **Collecting it.** From the record file, not the socket: NVDA is started and stopped by guidepup for every capture (four starts, three stops in A11-794), so a socket client would have to reconnect each time, and the file twin starts a new `hello` and `seq` in the same file at every start (7 `hello` in box A's file here). A capture's own part is cut by wall-clock time: each `hello` carries the wall clock of its `t`, and the capture's start and end are the worker's own times, which is how `measure/report.py` cut A11-794's captures. Estimate: a reader in `screenreader-worker` of about 200 lines and its tests. The file grows (3.7 MB in the 41 minutes of this drive on box A), so something has to cut it after each capture.
- **Storing it.** A new optional field on the capture record, for example the stream's utterances per step. **`captureProtocol` must rise** (it is 38 in `screenreader-worker/src/protocol-version.ts`; the field changes what the capture means). Whether evidence recorded before stays valid under ADR 0021 and ADR 0047 depends on the existing lists not changing. A11-794 measured that with the add-on listening, `commands` off: seven of eight captures differed from the gate in no list beyond the gate's own pass-to-pass noise, and the two transcript differences were DEBUG's, which listen-only does not need (the add-on does not read NVDA's log). So the old evidence is not contradicted by the measurement; **whether a protocol bump leaves the cache and the old evidence in use is the chairman's call**, as the pin is.
- **Its cost in NVDA.** About 5 s a capture for reading source objects (A11-794: mean 8.2 ms an utterance, 48.5 s over 9 captures), and no list changed because of the add-on. The add-on's handlers are caught: a throwing handler is an `error` event and the speech and the key still happen (unit-tested). Not measured with `commands` off over a long run.
- **What fails, and how it shows** (from c). The socket is not in the capture's way when it is read from the file, so the faults that matter are the add-on's and NVDA's. NVDA killed or restarted: the file shows a new `hello`, a gap, and a step without an `idle`. A suspended main thread: the sender thread still runs, so a step can look complete with its first utterance only (2 of 6 here); in listen-only guidepup's own capture is unaffected and the record is shorter than the step, which only a comparison with guidepup's lists would show. An add-on that did not load: no `hello`. **A lost or cut stream must never fail a capture that guidepup finished:** the reader treats a missing, empty or short record as `stream: absent` on that capture and nothing else. Estimate: that rule is a few lines and its tests; the work is in making `/health` and the report show how many captures had no stream.
- **Upkeep, licence.** For each NVDA release, `addon/test_nvda_names.py` and `windows-smoke` run against the new tag and `lastTestedNVDAVersion` is raised (the NVDA pin is the chairman's); a breaking rename stops the add-on loading, which listen-only sees as no `hello`. The licence is as in the spike report (repository GPL-3.0-or-later, worker AGPL-3.0-or-later, an Apache-2.0 package may not import the client; not legal advice).

### Beside a full switch

| | listen-only | full switch |
|---|---|---|
| work | install task and module, reader, new record field, `captureProtocol` bump, `/health` check (estimate: a few days) | all of that, and the capture loop rewritten: `nvda.<call>(` is 106 non-test call sites, 79 of them `press`, `spokenPhraseLog` and `perform`; something to start, stop and restart NVDA; a reconnect in the client (estimate: weeks) |
| evidence captured again | none needed for the existing lists (not contradicted); the new field has no history | a full recapture, because every utterance of a step is kept and 20 of 1,004 Tab steps gain utterances (A11-794) |
| decisions only the chairman can make | the `captureProtocol` bump and whether older evidence stays in use; a pin if NVDA or Edge changes | the same, a pin decision, and a change to evidence under ADR 0021 and ADR 0047 |
| what it leaves unsolved | speed; guidepup's workarounds; the Control press; a cut-off step is only seen by comparison | Tab's late utterances (28 of 551 at 250 ms); a cut-off step looking complete (2 of 6); mid-step restart (1 of 6 tested); the settle window for Tab; who restarts NVDA |

No recommendation follows from the table. The measurements in a, b and c say the client can do what guidepup's capture does on three pages, and where it is unsettled; they do not say it should.
