# Architecture review: what owning the screen-reader layer would give us (A11-800)

Written 2026-12-21. A11-794 measured match, speed and faults. This review asks the other questions. It is paper plus small offline prototypes: no fleet box, no pin change, no worker change, nothing published.

## Recommendation

**Option 2, as an ordered sequence: our own interface over guidepup, then a listen-only record of what NVDA holds, with the guidepup upgrade decided on its own track.** The first step is one day in `screenreader-worker`: put the worker's 13 guidepup operations behind a `ScreenReaderSession` with a guidepup adapter, and show with a gate run that no capture list moves beyond its pass-to-pass noise. **Stop** if that run shows any difference, if the buffer snapshots (step 3) explain fewer than 4 of the 8 misses marked in angle 4, or if reading the buffer takes NVDA's main thread over 500 ms on a real page.

The case for it is narrow and specific. The prototype keeps the worker's calls in order (6 scenarios). A richer NVDA record would have explained 8 of 20 recorded misses directly, where the stream as it is explains none, and where A11-790 found that guidepup explains 0 of 48. The case against it is real: the upgrade alone gives security fixes and most of the speed for almost no upkeep, and the 8 of 20 is judgement, not a count. Both are set out below.

## How to read this

Every claim that supports the recommendation carries one label.

- **Measured**: a number from a run or a count, with its file.
- **Read**: from source code or a specification, with its version.
- **Judgement**: our opinion, with its reason. **Costs are always judgement**, given as ranges.

Files named `measure/…` are in this repository. The worker was read at `screenreader-worker` commit `8f8daa5e422bf74077bbf296cc660a7a6669710d`. guidepup 0.31.0 and 0.41.1 were unpacked with `npm pack` into separate empty folders and read. 0.41.1 was published at 09:35 UTC today.

## The starting facts, checked

| fact from the ticket | result |
|---|---|
| 36 non-test files in `screenreader-worker/src` name guidepup | **Read, true but misleading.** 36 files name it, 3 of them not TypeScript. Of 65 non-test `.ts` files, 33 name it and **1 imports it** (`src/capture-setup.ts`, by a lazy `await import`). The rest are comments. (`measure/results/architecture_calls.json`) |
| most `nvda.*` calls are in `capture-probes.ts` and `capture-setup.ts` | **Measured, all of them are.** 93 calls in code lines (comments left out): 70 in `capture-probes.ts`, 23 in `capture-setup.ts`. A11-794's 106 counted comment lines and strings. |
| we pin 0.31.0, upstream is 0.41.1 | **Read, true.** Ten minors apart and 18 releases in 141 days. |
| one maintainer wrote most of it | **Read.** 283 commits by one person; the next human has 19 (`gh api repos/guidepup/guidepup/contributors`). |
| #183, #141, #125, #123 are open | **Read, all four open with 0 comments**, last updated 2026-10-16 or earlier (`gh api repos/guidepup/guidepup/issues/<n>`). |

Two things planning found change the review, and neither was in the ticket:

1. **guidepup 0.41.1 fixes two high-severity advisories. 0.31.0 is inside both ranges.** `GHSA-pgj9-93hp-rgjq` (the NVDA relay is exposed to the network with publicly known credentials; vulnerable `>= 0.17.0, <= 0.41.0`) and `GHSA-39p5-r5x9-2v8x` (command injection and executable hijacking on Windows and macOS; vulnerable `>= 0.1.0, <= 0.41.0`). **Read** from the advisories. **Whether any fleet box can be reached is not part of this review**; a separate ticket was requested for it.
2. **An upgrade moves NVDA.** 0.31.0's manifest installs NVDA `2026.1.1`; 0.41.1's installs `2026.3.2`. The fleet's NVDA arrives with guidepup (the pins file says the two move together), so an upgrade is also an NVDA pin change. **Read.**

---

## Angle 1: the boundary

*Our own interface (session, step, events), with guidepup as one backend.*

**What we have today.** One file imports guidepup: `src/capture-setup.ts`, which re-exports the `nvda` object after `await import("@guidepup/guidepup")`. `capture-probes.ts` calls it directly. The worker wraps every call in its own timeout (`withTimeout`, `NAV_TIMEOUT_MS`). **Measured**, by operation, in the 93 calls: `spokenPhraseLog` 25, `press` 24, `perform` 21, `lastSpokenPhrase` 8, `type` 3, `act` 2, `clearSpokenPhraseLog` 2, `start` 2, `stop` 2, and one each of `clearItemTextLog`, `getSettings`, `itemText`, `next`. The `keyboardCommands` it passes to `perform` name at least 11 NVDA commands.

**What owning it would allow.** A seam where a second backend, a fake, or a recorder can sit. Tests of the capture loop that need neither NVDA nor guidepup's module-scope singleton (the reason for the lazy import). A way to run two backends against one page and compare. Nothing else: the seam changes no evidence by itself.

**The evidence.**
- **Measured.** `measure/architecture/boundary.ts` is a session (`start`, `stop`, `reset`, `step`, `phraseLog`, `lastPhrase`, `on`) with a guidepup adapter. `boundary.test.ts` runs 6 scenarios (a read-through, a letter sweep, Tab, typing, a silent step, a restart) once straight on a fake guidepup that records its calls and once through the adapter. **All 6 make the same calls with the same arguments in the same order and return the same phrase log.** Three deliberately faulty adapters each fail the comparison: one that drops empty phrases, one that reads the log after every step (a call the worker does not make), and one that clears the two logs in the other order.
- **Read.** guidepup logs one entry per action even when nothing is said: `NVDAClient.js` pushes `spokenPhrases.join(". ")` whatever it holds, in 0.31.0 (line 258) and in 0.41.1. The worker compares log lengths (`waitForAnnouncement`, `readAfter`), so **an interface that tidied away empty phrases would change what the worker sees**. This is why `step()` does not read the log for the caller.
- **Sketch, not built: how the others fit.**
  - *Our stream* (`client/`): `press` fits `step`. It does **not** fit `phraseLog` as it is. The stream gives every utterance of a step and a time; guidepup's `"initial"` mode keeps the first. A stream backend has to say which it is (`first` or `all`), and in `first` mode must push an empty entry for a silent step. In `all` mode the evidence changes: on Tab, 20 of 1,004 steps gain 29 utterances (spike report). That is a recapture and the chairman's pin decision, by A11-794's own list.
  - *Orca and VoiceOver* are guidepup classes with the same `IScreenReader` surface (`press`, `type`, `perform`, `act`, `lastSpokenPhrase`, `spokenPhraseLog`, `start`, `stop`; **Read** in `IScreenReader.d.ts`). They fit the same adapter. What does not fit: **`perform(command)` is screen-reader specific** (NVDA's `keyboardCommands`, VoiceOver's `keyCodeCommands`, Orca's own), so a command must stay opaque, or the interface needs its own names for the 11 the worker uses. `getSettings` and `itemText` have no equivalent in the stream.
- **Not proved.** The prototype shows the interface *can* keep behaviour. It cannot show a real capture is unchanged. That proof is `evidence:check` and a gate run, and the worker's code hash changes in any case.

**The cost.** *Judgement:* 0.5 to 1 day for the interface, the adapter and the move of `capture-setup.ts`'s exports, if the 93 call sites keep the names they have. 2 to 4 days if the sites are rewritten to the interface's vocabulary. Churn in two files that other tickets also touch.

**What would prove it wrong.** A gate run after the move that differs from the pass-to-pass noise in any list. Or the step needing a change to a call's timing or order that the fake does not model (the worker's timeouts and the real socket are not in the prototype).

---

## Angle 2: meaning, not only speech

*What NVDA knows that it never says, or that we never record.*

**What we have today.** The worker records the words (`spokenPhraseLog`, first utterance only in `"initial"` mode). Our stream, from A11-794, records every utterance, its time, what triggered it (`key` 4,774, `event` 1,103, `unknown` 66 over both boxes), and a `source` object (role, states, name, and how it was found: `caret` 79.5%, `event` 18.6%, `focus` 1.9% of 5,943 events). **Measured**, spike report.

**What owning it would allow.** NVDA's side of the facts, beside the words. The table says which are available, from the probe in `measure/architecture/buffer_probe/` and the NVDA source at `release-2026.1.1` and `release-2026.3.3`.

| kind of information | worker today | stream now | an add-on can read it | not available |
|---|---|---|---|---|
| the words spoken | first utterance (`initial`) | every utterance, 5,932 of 5,932 equal to NVDA's log | `speech.extensions.pre_speech` | |
| when, and the key or event that triggered it | no | yes | yes | |
| role, states, name of an object | no | yes, as `source` (see below) | yes | |
| the focus object, and browse or focus mode | no | partly (`how: focus`) | yes: `api.getFocusObject()`, `treeInterceptor.passThrough` | |
| the caret's place in the browse-mode buffer | no | no | yes, as `_startOffset` on the text info: a **private** name | |
| the whole browse-mode buffer, with each control's role, states, name, level, landmark | no | no | yes: `getTextWithFields()` on the whole range (`textInfos/__init__.py:449` at 2026.3.3) | |
| what NVDA would say for a line, without saying it | no | no | yes: `speech.getTextInfoSpeech(info, useCache=SpeakTextInfoState(…))` (`speech/speech.py:1558`) | |
| why NVDA spoke (the reason passed to `speakTextInfo`) | no | no | **no**: the `pre_speech` point carries only the sequence and its priority | the reason |
| what a person hears, or the braille | no | no | | audio and braille are outside the add-on |

**The evidence.**
- **Measured: the stream's `source` often names a different object than the words do.** Over 3,400 utterances that name exactly one role word (`button`, `link`, `edit`, `heading` and so on), **961 (28.3%) have a source whose role does not make that word**; 930 of those are `caret` sources. Where a source has a name, that name is found in the spoken words in 1,820 of 4,758 cases (38%). A graphic inside a link is announced as the link; the caret is on the graphic. Example from the saved streams: a heading line that says `visited` has `VISITED` on a link that is not the one spoken. The check is rough and says so (`measure/architecture/source_check.py`, `measure/results/architecture_buffer.json`). **The source object is not a benefit to claim as it is.** A per-line field list from the buffer would hold the right object.
- **Measured: where NVDA says `off screen`, the source carries `OFFSCREEN` in 26 of 27 utterances.** The states are real when the object is the right one.
- **The buffer and the would-be speech: see angle 3.** The prototype read both on a Windows runner.

**The cost.** *Judgement:* reading fields is cheap to write (a day for a `buffer` command in the add-on, listen-only) and is where NVDA upkeep grows: the add-on today uses 17 NVDA names; the buffer adds about 6 (`getTextWithFields`, `getTextInfoSpeech`, `SpeakTextInfoState`, `makeTextInfo`, `_startOffset`, the browse-mode tree interceptor). All but `_startOffset` are public names; **Read:** all five checked are present at both tags.

**What would prove it wrong.** A snapshot taken on real fleet pages that holds none of the facts the misses need (angle 4). Or a read that costs main-thread time a capture cannot spare (angle 3).

---

## Angle 3: speed by a different method

*Can the add-on read the buffer in one go, instead of arrowing line by line?*

**What we have today.** The worker walks the page: one real key per line. **Measured** (spike report): over 5,915 key steps, guidepup's floor sums to 1,943.4 s, mean 313 to 318 ms for a spoken step and 1,218 to 1,248 ms for a silent one (138 of 5,775 measured steps were silent). Our stream's idle settle (250 ms) saves **175.3 s over 9 captures, about 20 s a capture, 4 to 9% of a capture**, and **about 132 s of it comes from silent steps**.

**What owning it would allow.** Two different things, which should not be mixed:
1. *A faster honest walk.* The same real keys, without the Control press and the silent wait. That is the stream's claim, already measured.
2. *A one-go read:* the buffer's lines and the speech NVDA would produce for them, with no key. That is a different kind of record, labelled as a cross-check, and **it can never fill an evidence field** (ADR 0021 and ADR 0047: a prediction never fills an evidence field).

**The evidence.**
- **Read: the upgrade gets most of the silent-step saving without the stream.** guidepup 0.41.1 adds `captureOptions.initialTimeout`, a limit on the wait for the first phrase (`NVDAClient.js`, `#processQueue`; `NVDA.d.ts`). The 138 silent steps wait 1,000 ms today. At an `initialTimeout` of 250 ms they would wait 250 ms: 138 × 0.75 s ≈ **103 s of the 132 s**. *Judgement/derived*, not run: it is arithmetic on A11-794's counts. The 250 ms wait after every Control press is **still in 0.41.1** (`CANCEL_DEBOUNCE_TIMEOUT = 250`), so the per-key cost on spoken steps does not move.
- **Measured: the one-go read, on a real NVDA** ([run 50860423247](https://github.com/a11ign/nvda-speech-stream/actions/runs/50860423247), second attempt; the first failed before measuring because Edge was not on the path). `measure/architecture/buffer_probe/` is a throwaway add-on (not the speech stream add-on, which A11-799 changed) that reads the focused page's buffer in one call and, with real keys driven by guidepup 0.31.0, records what a walk says. Three hand-written pages, three runs each, 0 errors; compared as `compare.canonical` does (`buffer_compare.py`, `measure/results/architecture_buffer.json`).

| page | lines | equal / changed / missing / extra (same in all 3 runs) | one-go read on NVDA's main thread | the walk, wall clock |
|---|---|---|---|---|
| plain text and headings | 10 | 10 / 0 / 0 / 0 | 9 ms median (max 19) | about 3.0 s |
| landmarks, lists, table, form | 23 | 22 / 1 / 0 / 0 | 30 ms median (max 38) | about 7.7 s |
| loads on scroll, changes on focus | 6 | 5 / 1 / 0 / 0 | 8 ms median (max 8) | about 1.8 s |

  - **Every read was far under NVDA's 0.5 s limit** (`watchdog.py:47`, **Read**): the largest was 38 ms for 23 lines. Reading the whole buffer's fields took 1 to 5 ms; the would-be speech for every line took 4 to 32 ms. Small pages only: a real page has hundreds of lines, and the time has not been measured at that size.
  - **The one changed line is line 1, on both pages that have a landmark**: the one-go read says `banner landmark, heading, level 1` and the walk says `heading, level 1`. The walk's first line is spoken after Control+Home with NVDA's own memory of what it last said; the probe's fresh `SpeakTextInfoState` has none. **The one-go read cannot reproduce NVDA's memory unless it is carried through the same sequence**, which is the point of keeping real keys for evidence.
  - **Page 3 shows the case the plan built it for.** The buffer had 6 lines before the walk and **7 after it**: moving the caret scrolled the page and loaded a paragraph that the one-go read never saw. On the other two pages the buffer was the same after the walk (10, 23).
  - **What this does not show:** nothing about real fleet pages, long pages, or Edge's behaviour with a busy page; no run was taken twice with a different NVDA.
- **What must stay a real key press.** Judgement, argued from what each kind of evidence claims:

| the worker's evidence | must it be a real key? | why |
|---|---|---|
| Tab, activation, typing, Escape, focus changes | **yes** | the page reacts to them; a read changes nothing |
| a quick-nav sweep (`h`, `k`, `d`, …) | **yes**, where the claim is that a user can reach it | reachability is the claim |
| the read-through (arrow down line by line) | **open** | one read gives the lines but not the page's reaction to the caret scrolling. Page 3 of the prototype loads content on scroll to show the difference |
| a would-be line from `getTextInfoSpeech` | **never evidence** | NVDA did not say it. It can be a labelled cross-check: a walk that stalls or skips can be told from a one-go read |

**The cost.** *Judgement:* the one-go read is a day in the add-on and an NVDA-internals risk (angle 7). The speed it buys is bounded by the table above: it replaces only the part of the read-through that is *not* evidence.

**What would prove it wrong.** A runner result in which the one-go read differs from the walk on the plain page, or takes over 500 ms on the main thread for a page of that size; or a real page where walking loads content that the read never sees (page 3 is built to show this).

---

## Angle 4: Foresay, twenty recorded misses

*Which would an NVDA-side trace have explained directly?*

**What we have today.** A11-791 wrote three whys for the remaining misses (`middleware/results/dev-loop/a11-791/whys.md` on `announcement-emulator` main). Several end with the same sentence: *the fleet's tree for this page is not kept.* A11-790 found that guidepup explains **0 of 48** misses on its pages.

**What owning it would allow.** A record of NVDA's own tree, line by line, with the caret, at the time each step ran.

**The evidence.** Twenty rows, fixed in the plan before the count so they could not be picked to suit an answer: `measure/results/architecture_misses.json`. Rows 1 to 11 are on pages where A11-794 saved a real NVDA stream, and each row's utterances were looked up in it (**observed**). Rows 12 to 20 have no stream and are read from the whys (**reasoned**; none is presented as observed). For each row, one answer for the stream as it is and one for a stream that also holds the buffer and the caret. The answers are *explained directly* (the trace holds the fact that is the cause), *narrowed* (it rules out a side) and *not explained*.

| | explained directly | narrowed | not explained |
|---|---|---|---|
| the stream as it is | **0** | 14 | 6 |
| plus the buffer and the caret | **8** | 12 | 0 |

The 8 are rows 2, 4, 6, 9, 15, 16, 17 and 20: a landmark sweep that began from a caret left mid-page (2); a node that a script shows only some of the time, which only a buffer read at that moment shows (4, 20); `visited` on the right line (6); lines at the end of the buffer that the tree has no node for (9, 15); an image map that Chromium may or may not have given NVDA as a graphic (16); and a region nested in another container (17). **Four of the eight (4, 16, 17, 20) are rows where A11-791 stopped, or had to infer, because the fleet's own tree at that moment is not kept.** Row 2's cause is also in the worker's own `prevStop: deadline` mark, so there the trace adds the same fact from NVDA's side, not a new one.

The 12 narrowed rows are mostly Foresay's own model: a tree chosen after the typing (rows 5 and 12), `off screen` computed from a second tree (1, 3, 18, 19), the Tab model (14). For those an NVDA trace rules out NVDA and says nothing more, which is worth less than it sounds: it is what the stream already does.

**This is judgement, not a count.** No buffer was ever recorded on a real fleet page, so "would have explained" is a counterfactual. The line of 5 explained directly was set in the plan before any row was rated, so that the result could not move it; the result is 8. Exam 5's scored misses were not on `announcement-emulator` main when this was written (`main` at `7416853` holds exam 5's selection and rule only), so there is no exam-5 table.

**The cost.** *Judgement:* recording a buffer snapshot per capture, listen-only, on the 8 pages: one hold on two boxes, the shape of A11-794's, 1 to 2 days with the add-on's `buffer` command built.

**What would prove it wrong.** Take buffer snapshots on those 8 pages and look: **if fewer than 4 of the 8 show the fact the row needs, the counterfactual was wrong and the richer trace is not worth building.**

---

## Angle 5: determinism and lifecycle

*Start, stop, reset between captures, settings as code, a silent synthesiser, hang detection.*

**What we have today.**
- **Start and stop.** guidepup starts a portable NVDA with `--config-path` set to a *session* copy of `extracted\userConfig`, copied afresh at every start (**Read**, `start.js`, `createGuidepupConfig.js`), up to 2 attempts. In 0.31.0 NVDA hosts the relay and guidepup connects to it on 6837. In 0.41.1 **guidepup hosts the relay** (`NVDARelay.js`: `tls.createServer`, loopback only, a random key per session) and NVDA connects to it. The worker adds the rest: bounded starts and stops, a leftover clear, a recycle by capture count, a liveness probe before a capture, and the speech-channel shim (`src/speech-channel.ts`, which wraps `tls.connect` to port 6837 to add keepalive and detect a half-open socket).
- **Reset between captures.** The worker clears the phrase log and the item log (`clearSpokenPhraseLog`, `clearItemTextLog`). That resets what we *recorded*, not what NVDA *remembers* (caret, mode, the last-spoken state that decides whether a landmark is repeated).
- **Settings as code.** `nvda.start({settings})` writes them into the session config (`setConfig`, `buildIni`); `getSettings` reads them; the worker records them once. A11-794 found a setting changing evidence: `loggingLevel = DEBUG` moved two transcript entries that A11-790 had reported as unmoved (spike report, "Found on the path").
- **A silent synthesiser.** **Not found in `control/ansible` or the worker's source**: no `synth` setting is written. Whether the fleet's NVDA speaks through a real voice is unchecked here.
- **Hang detection.** The stream's heartbeat comes from the add-on's own sender thread, so it does not show a stuck main thread (spike report). A hung NVDA was never seen or simulated.

**What owning it would allow.**
- *Reset:* an add-on `reset` that clears NVDA's `SpeakTextInfoState` and puts the caret and mode at a known place, instead of relying on a new page.
- *Settings:* one file that declares the NVDA settings, hashed into the evidence, so a setting that changes evidence shows as a hash change.
- *Silent synthesiser:* NVDA's built-in `silence` driver would remove audio from the loop. `pre_speech` fires before any synthesiser, so words are recorded either way. **Judgement:** it would also remove the `synthDoneSpeaking` signal (the stream's `audioDone`), which A11-794 did not rely on; it needs a measured run before it is trusted.
- *Hang detection from outside the main thread*, three ways. **Read** (`watchdog.py` at `release-2026.1.1`): NVDA's watchdog thread waits for `core.alive()` and treats the main thread as possibly frozen after 0.5 s, waits up to 10 s, then cancels the blocked call every 50 ms and logs the frozen stack every 15 s. Our options:

| method | sees a stuck main thread? | cost |
|---|---|---|
| the stream's heartbeat today | **no** (own thread) | already built |
| a main-thread heartbeat: the add-on queues a function on NVDA's event queue and stamps its time | **yes** | small; measured in the probe as `mainThreadQueueMs` and `mainThreadRunMs` |
| NVDA's own watchdog state | yes, with NVDA's thresholds (0.5 s, 10 s) | reading its internals: judgement, names unverified |
| a ping from the worker's process, answered from the main thread | **yes, and from outside** | a new protocol message |

**The evidence.** **Measured** in the hold (spike report): 58,509 events, 0 dropped, 0 errors, longest silence 1,661 ms against a 1 s heartbeat. **Read:** in 0.41.1 the worker's shim has nothing to wrap, because guidepup is now the TLS *server*; and `NVDARelay.js` sets no keepalive. So **an upgrade silently retires the half-open fix without removing the fault it was written for**. The shim's own test would still pass.

**The cost.** *Judgement:* main-thread heartbeat and ping, 1 day. Reset and settings-as-code, 1 to 3 days each, mostly in the worker and Ansible.

**What would prove it wrong.** A real hung NVDA that the main-thread heartbeat does not catch, or a reset that does not make the second page's first utterances equal to a cold start's. Neither has been tried; the first is easy to simulate offline with a sleep on the event queue.

---

## Angle 6: other screen readers, and AT Driver

*VoiceOver, Orca, JAWS, Narrator; and the W3C AT Driver draft.*

**What we have today.** The worker drives NVDA through guidepup. guidepup 0.41.1 also drives **VoiceOver** (`lib/macOS/VoiceOver`) and **Orca** (`lib/linux/Orca`; the README: "NVDA on Windows, Orca on Linux, and VoiceOver on macOS with a single API"), through the same `IScreenReader` surface. **JAWS (#125) and Narrator (#123) are open issues with no comments**; guidepup does not drive them. This project already looks at macOS (`announcement-emulator`'s macOS live-gap exam).

**What owning it would allow, and what we would lose.** Leaving guidepup for our own NVDA layer **loses the VoiceOver and Orca drivers** and the maintainer's work on them; it gains nothing for them. The interface of angle 1 keeps them open **only if guidepup stays underneath** for those readers: its adapter already fits (angle 1, sketch). JAWS and Narrator are not available through guidepup, and nobody has written either for us. **Judgement:** a JAWS or Narrator backend would be new work whatever we choose; the interface is where it would go.

**The evidence on AT Driver. Read, the editor's draft of 26 November 2026 (https://w3c.github.io/at-driver/) and the NVDA implementation's source.**
- *The specification.* WebSocket only, modelled on WebDriver BiDi. Commands: `session.new`, `settings.setSettings`/`getSettings`/`getSupportedSettings`, and `interaction.userIntent` with one standard intent, `pressKeys`. **One event, `interaction.capturedOutput`, with one defined field, `data`: "a string, without speech-specific markup or annotations".** There is no role, state, caret, time or idle field. It is a work in progress with open inline issues.
- *The NVDA implementation* (`Prime-Access-Consulting/nvda-at-automation`, HEAD `f0caacb`, last pushed 2025-12-15). **GPL-2.0** (`LICENSE.md`; no SPDX identifier in any file), **0 releases, 0 tags**. A Go WebSocket server on 3031 and an add-on with an HTTP command endpoint on **8765, which is also our worker's default port**. It implements `session.new`, the three settings commands and `pressKeys`, and emits `capturedOutput`. It captures speech by **subclassing the eSpeak synth driver** and forwarding each *string*; the user must select the "Capture Speech" synthesiser. **It sees only strings: no commands, no cancel, no index.** Other implementations: VoiceOver (`bocoup/macos-at-driver-server`, MIT, 2 releases), an archived Windows driver (`w3c/aria-at-automation-driver`, MIT, last pushed 2024-06). None found for JAWS, Narrator or Orca.
- *guidepup's #141, "at-driver protocol support"*: open, 0 comments.

**Adopt, extend or ignore.** **Judgement: ignore as our transport, keep it open as a backend, watch it.** It carries text only, which is what our stream already exceeds (angle 2). The only NVDA implementation replaces the synthesiser, so it would change what NVDA is doing, takes GPL-2.0-only code into a GPL-3.0 and AGPL-3.0 chain (angle 8), and has no release. The spec's `Extensible` events leave room for role, state and caret as extensions; **proposing that to the W3C group is outward contact, which this review does not do** and the chairman decides.

**The cost.** *Judgement:* an AT Driver backend behind the angle-1 interface is 2 to 4 days for `pressKeys` and `capturedOutput` and loses everything beyond the words.

**What would prove it wrong.** The draft gaining a role, state or caret field, or JAWS or Narrator ships an AT Driver server (neither has one now).

---

## Angle 7: dependency risk, both ways

*guidepup's maintainer and pace and our 10-minor gap; against our upkeep on NVDA internals.*

**What we have today.** **Read, npm:** guidepup went from 0.31.0 (2026-08-02) to 0.41.1 (2026-12-21) in **18 releases in 141 days**, pre-1.0, one maintainer for 283 of the commits. Every minor can break. Our pin is exact. Our own side: the add-on uses 17 NVDA names, checked by `addon/test_nvda_names.py` and a Windows smoke test.

**What owning it would allow.** Releasing on NVDA's schedule instead of guidepup's: no wait for a maintainer to follow a new NVDA, and no forced NVDA move with a guidepup upgrade. In exchange we carry every NVDA release ourselves. Contributing upstream or forking sit between: someone else's pace, or our own copy of it.

**The evidence.** Comparing the two packages (each unpacked in its own empty folder), sorted by what it does to us. **Read** for all of it:

| group | what 0.41.1 changes |
|---|---|
| **fixes something we work around** | `captureOptions.initialTimeout` (the silent 1 s wait); the relay is now guidepup's, on loopback, with a random key, so the connect-retry loop and the NVDA-hosted relay are gone; `start()` now quits a user's running NVDA and `stop()` restarts it (`restoreUserScreenReader`, `NVDA.d.ts`), where 0.31.0 threw "already running" (the worker's own note) and the worker matches the message text |
| **breaks something we rely on** | the speech-channel shim has nothing to wrap, and the relay sets no keepalive (angle 5); **`engines: node >=24`** (the fleet's pinned Node is v24.20.0, so it holds, but 0.31.0 had no such limit); `getNVDAInstallationPath` and `isRunning` are gone, replaced by `getGuidepupNVDAInstallationPath`, `getUserNVDAInstallationPath`, `isAnyNVDARunning`; **NVDA moves to 2026.3.2** with the setup package. The add-on's install path (`…\nvda\all\<version>\extracted\userConfig`) is the same shape, but it contains the version, so the add-on's install step has to find the new one |
| **security** | both advisories above |

**Answers to the plan's four questions.** (1) *Advisories:* yes, 0.31.0 is in both ranges. (2) *`initialTimeout`:* about 103 of the 132 s, derived (angle 3). (3) *The half-open shim:* silently inert after an upgrade. (4) *Does an upgrade force an NVDA change?* **Yes**: guidepup's manifest names 2026.3.2.

**Our upkeep on NVDA internals, the other side.** **Measured** (`addon/test_nvda_names.py`'s logic, run by a side check against shallow clones of `release-2026.1.1` and `release-2026.3.3`, the newest stable): the add-on uses **17 NVDA names; 0 are missing at 2026.3.3, 16 are unchanged, 1 changed in annotation syntax only** (`inputCore.manager`). **Judgement:** that is small, so far: one check per NVDA release, hours not days. Two cautions. The names test only proves a name appears in a file, not that its signature held; the check above compared definitions as well. And the buffer probe's names (`getTextInfoSpeech`, `SpeakTextInfoState`, `getTextWithFields`, the private `_startOffset`) were found at 2026.3.3 at lines 1558, 1482, 449 and 346; a private name is the likeliest to go.

**Contributing upstream or forking.** *Judgement:* contributing fits where our need is guidepup's own: an `initialTimeout` already exists; #183 ("capture all spoken output") is the same want as our stream's `all` mode and has 0 comments. A pull request is outward contact and needs the chairman. A fork is a standing cost of one maintainer's pace (18 releases in 141 days) and moves us onto the same fault: a single owner. **Our own add-on has one maintainer too.**

**The cost.** *Judgement:* staying costs an upgrade every few weeks if we want to follow; a fork costs about that in merges plus the capability we do not use; owning only the NVDA side costs one name check per NVDA release (hours).

**What would prove it wrong.** A real NVDA release that renames two or more of the 17 names; or a guidepup release that breaks the adapter's call-order test.

---

## Angle 8: licence and product

*Not legal advice.* What the texts say, and the questions they leave for counsel.

**What we have today. Read.**
- guidepup: **MIT** ("Permission is hereby granted, free of charge, to any person obtaining a copy of this software … to deal in the Software without restriction, including … modify, merge, publish, distribute, sublicense, and/or sell copies", provided the copyright and permission notice are included).
- Our add-on and this repository: **GPL-3.0-or-later** (`LICENSE`, `package.json`).
- The worker: **AGPL-3.0-or-later**.
- NVDA: "the GNU General Public License version 2 or later, with two special exceptions". Its plugins "are considered derivative works of NVDA and must therefore be licensed under the terms of the GNU General Public License version 2 or later" (`copying.txt`).
- The one NVDA AT Driver implementation: GPL-2.0.

**What owning it would allow, by way of offering it.**

| what is offered | what the texts say | a question for counsel |
|---|---|---|
| **the add-on alone** | NVDA requires a plugin to be GPL-2.0-or-later; ours is GPL-3.0-or-later, which the "or later" allows. | Is "taken under version 3" the right reading for an add-on that runs inside NVDA? |
| **the client** (Node, in this repository) | GPL-3.0-or-later. Anyone who receives it may use it under those terms; code that is combined with it and distributed must be GPL-compatible. | Is a *consumer* of the stream's socket protocol a combined work, or two programs talking over a socket? |
| **the worker using either** | GPL-3.0 section 13 and AGPL-3.0 section 13 each allow a combined work of the two: "you have permission to link or combine any covered work with a work licensed under version 3 of the GNU Affero General Public License … the special requirements of the GNU Affero General Public License, section 13, concerning interaction through a network will apply to the combination as such". | None from the texts. |
| **a hosted service** | AGPL-3.0 section 13: "if you modify the Program, your modified version must prominently offer all users interacting with it remotely through a computer network … an opportunity to receive the Corresponding Source of your version". | Does running the worker as a service for others trigger it, and what counts as "modify" for a worker whose captures are data? |
| **an Apache-2.0 or MIT package that imports the client** | Cannot take GPL-3.0 code into itself without becoming GPL-3.0 in the result. (Spike report.) | Is a socket client a derivative? Would a separate-process boundary be enough? |
| **taking guidepup's code into a fork or replacement** | MIT allows it, with the notice kept. | None. |
| **using the AT Driver NVDA add-on's code** | GPL-2.0, not "or later" (no SPDX identifier in the files; `LICENSE.md` is the GPL-2.0 text). GPL-2.0-only code cannot be combined into a GPL-3.0 work. | Is it "or later" in the file headers? We did not find that it is. |

**The evidence.** **Read:** the licence texts quoted above, in `LICENSE` here, the worker's `LICENSE`, guidepup 0.41.1's `LICENSE`, NVDA's `copying.txt` at `release-2026.3.3`, and the AT Driver NVDA implementation's `LICENSE.md`. The right-hand column is a list of questions, not findings.

**The cost.** *Judgement:* counsel's time on the questions above, one sitting. Owning more of the layer adds no licence cost for the add-on, and adds the AGPL question for any new service we host.

**Product, judgement.** The valuable thing to offer others is the **record**, not the transport: an NVDA-side trace with the buffer, which no other tool gives. **The add-on alone is the easiest to offer** (GPL, a file to install). The client and worker are bound together by the AGPL's network clause, which is the question for counsel above. Nothing here is a decision about what to offer; that is the chairman's.

**What would prove it wrong.** Counsel reading the socket boundary as a combined work (the client could not be offered under anything but GPL-3.0), or reading "modify" to include the worker's captures (a hosted service would have to publish source).

---

## The four options, on the eight angles

1. **Stay and upgrade guidepup.**
2. **Our interface with guidepup underneath, plus a listen-only add-on** (the starting guess).
3. **Full replacement** (our own NVDA launcher, relay-less, and our own drivers).
4. **Contribute upstream or fork.**

No total score. A reason in each cell.

| angle | 1 stay and upgrade | 2 interface + listen-only | 3 full replacement | 4 contribute or fork |
|---|---|---|---|---|
| **1 boundary** | no seam; 93 calls on guidepup's own surface; a change to it is a change at every site | **the seam, built**: 6 scenarios keep call order; the cost is in the move | the seam is the whole thing, with nothing to fall back on | no seam; a fork changes the surface under the 93 calls |
| **2 meaning** | none: words only, guidepup's own #183 is the nearest ask | **yes, additive and labelled**: the buffer, caret, focus; not in the evidence fields | yes, and it could also shape what counts as evidence | only if upstream accepts a record that is not its model |
| **3 speed** | **most of the silent-step saving**: `initialTimeout`, about 103 of 132 s, derived; spoken steps unchanged | as 1 for the walk; the one-go read took 9 to 38 ms on small pages and equals the walk except line 1; a cross-check, never evidence | the stream's 175 s; drops the Control press; needs our own idle rule | as 1 if merged; as 3 if forked |
| **4 Foresay** | no help: 0 of 48 explained | **8 of 20 directly** (judgement), 0 today | same 8, no more than 2 | no help unless upstream takes the buffer |
| **5 lifecycle** | the shim is silently retired and the fault it covers remains (no keepalive) | we write reset, settings-as-code and the main-thread ping on the NVDA side, and keep guidepup's start and stop | we own start, stop and reset, and must restart NVDA when it exits (it did once in A11-794's hold) | upstream owns start and stop; our fixes wait on its pace |
| **6 other readers** | VoiceOver and Orca stay; JAWS, Narrator absent | VoiceOver and Orca stay under the adapter; others are new work | **lost**: VoiceOver and Orca drivers | stay, and #123 and #125 could be worked on |
| **7 dependency** | one maintainer, 18 releases in 141 days; **an NVDA pin move to 2026.3.2**; Node ≥ 24 | guidepup's pace plus our own NVDA names (17, 0 missing at 2026.3.3) | no guidepup; every NVDA release is ours, including starting it | a fork pays guidepup's pace; contributing pays someone else's decision |
| **8 licence** | MIT; unchanged | MIT underneath; our GPL add-on and AGPL worker as now | unchanged for ours; MIT code could be taken with notice | contributions are MIT; a fork's code is MIT, ours stays ours |

---

## The recommendation, and the case against it

**Option 2, as an ordered sequence.**
1. **The interface in the worker, with guidepup 0.31.0 unchanged.** Proof that nothing in the evidence moved.
2. **Then the guidepup upgrade, behind the interface**, if and when the chairman decides it (the advisories, and the NVDA move). The call-order test is what makes the upgrade cheap to check.
3. **Then a listen-only buffer snapshot in the add-on**, recorded beside, never in, the evidence fields, and read only after the 8 rows' pages have been recorded once.

The upgrade is **not blocked by this review**. If a fleet box can be reached, the advisories are reason enough to upgrade whatever is decided here; the separate ticket answers that.

**The first step (under a day).** In `screenreader-worker`: add `ScreenReaderSession` and its guidepup adapter (the prototype's shape), and route `capture-setup.ts`'s exported `nvda` through it, keeping the 93 call sites' names. **Done** when: the worker's tests pass; the adapter's call-order test (from `boundary.test.ts`) is in the worker; and a gate run on one page shows no list beyond the pass-to-pass noise, as A11-794 did (the worker's code hash changes in any case). Needs no pin change and no fleet change beyond the gate run.

**The stop point.** Stop and do not go on if **any** of these holds, in this order:
- the step-1 gate run differs from the noise in any list (the interface changed the evidence);
- the buffer snapshots of step 3, on the 8 rows' pages, show the needed fact in fewer than **4 of the 8** (the line was set before the rating, as the plan says; this is a stop, not a target);
- reading the buffer takes NVDA's main thread over **500 ms** on a real page (NVDA's own watchdog line);
- two or more of the add-on's 17 NVDA names disappear in one NVDA release.

**Evidence and judgement.** *Evidence:* the 6 call-order scenarios and the 3 faulty adapters (`boundary.test.ts`); the 93-call inventory; the 28.3% source disagreement; the 17 names at two NVDA tags; the guidepup package differences; the advisories. *Judgement:* the 8 of 20; every cost; whether `initialTimeout` really gives 103 s; the idea that a record beside the evidence is worth its upkeep; the licence readings.

### The case against, as strongly as the case for

- **The 8 of 20 is a counterfactual and may be wrong.** No real buffer has been read on a fleet page. A11-791's whys stopped at "the fleet's tree is not kept" on rows 4, 16, 17 and 20, but a buffer read in NVDA is *NVDA's* view and may not be the same as the page's tree that Foresay compares against. The rating assumes it is.
- **Most misses are Foresay's own.** 12 of 20 are narrowed only. The richer trace tells us NVDA is not at fault, which the stream already does. Foresay's model would still need fixing, and a trace is not a fix.
- **One importer is not a seam.** One file imports guidepup. The 93 calls already go through one object. An interface on top is a second name for the same 13 methods and a place for the two to drift. The only thing it protects us from is a change we have no plan to make.
- **We would pay for the record in every NVDA release forever**, including a private name (`_startOffset`). The add-on has one maintainer, like guidepup, and ours is the less tested.
- **The upgrade alone buys the two things most likely to matter this month**: the security fixes and about 103 of the 132 s a silent step costs. It costs a pin move (guidepup and NVDA) and a recapture, which is exactly what step 2 would cost too, later.
- **The temptation.** A record that holds what NVDA "would have said" invites a prediction into an evidence field (ADR 0021 and ADR 0047). The rule is in the document; the discipline is a person's.

### The strongest argument for the runner-up (option 1: stay and upgrade)

It is the smallest change that fixes the problem we know we have. If a fleet box can be reached, the advisories make the upgrade due now, with or without an interface. It gets most of the speed for free. It adds no code we maintain. What it costs is not hidden: the NVDA pin moves to 2026.3.2 (a recapture and the chairman's decision), the half-open shim becomes inert without the fault going away, and Node 24 becomes a hard floor. **Those costs are the same ones option 2's step 2 pays**, so the choice between the two is mostly whether to build the seam first. The seam is what lets the upgrade be proved safe against a fake of 0.41.1's surface instead of by a gate run alone, and it is the only route to the richer record. If the chairman values only speed and the fixes, **option 1 is the right answer**, and the interface can wait until a second backend is wanted.

### What needs the chairman

- **Any guidepup or NVDA pin change** (0.41.1 means NVDA 2026.3.2) and the recapture that follows.
- **The licence questions** in angle 8, to counsel.
- **Upstream contact:** a comment on guidepup #183 or #141, or a pull request with an `initialTimeout`-style change, or anything to the W3C group. This review contacted no one.
- **A hold on the fleet** for the buffer snapshots of step 3 (through Ansible, one box first).
- **Glossary entries** in `a11ign`'s `docs/glossary.md` for "session", "step" and "event", if the interface goes ahead.

## What was not checked

- **The Windows runner** measured three small hand-written pages only (angle 3). Nothing about page size, or a real fleet page.
- **No fleet box was used.** No buffer was read from a real fleet page. Every richer-trace answer in angle 4 is a counterfactual.
- **A11-799's live test of the client** was not used. Its step 1 (the drive harness and an offline baseline from A11-794's evidence, `measure/drive/`, `measure/results/drive_baseline.json`) is on `main`; **no live result is**, so the questions stay open: whether an emulated key cancels speech like a physical one, and the client's own keys on a real box.
- **Whether any fleet box can be reached** for the advisories: not checked, by the plan's instruction.
- **The licence section** is a reading of texts, not advice.
- **Angle 5's silent synthesiser** and **NVDA's watchdog state as a hang signal** were not run.
