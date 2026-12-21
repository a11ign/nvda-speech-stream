# guidepup on the NVDA path: a source audit, and what NVDA itself allows

Written 2026-12-21. Read-only: no guidepup code was run, no dependency installed, no script run, nothing posted.

## How to read this

- **Read**: seen in source, with file and line.
- **Measured**: a number from an existing measurement, with its document. No new measurement was made for this audit.
- **Judgement**: opinion, with the reason. Every cost is judgement.
- **Derived**: arithmetic on measured counts. It was not run.

**Sources read**, each cloned into its own new, empty folder under `scratchpad/guidepup-src/` and `scratchpad/nvda-clone/`:

| source | version | commit |
|---|---|---|
| `guidepup/guidepup` | tag `0.31.0` (what we run) | `6e345191` (2026-08-02) |
| `guidepup/guidepup` | tag `0.41.1` (fixed) | `bdaa7583` (2026-12-21) |
| `guidepup/nvda` (the NVDA bundle that guidepup installs) | tag `0.2.1-2026.1.1` | |
| `guidepup/setup` (the downloader) | `main` | `1f6a2334` |
| `nvaccess/nvda` | `release-2026.1.1` (the fleet) and `release-2026.3.2` (what 0.41.1 brings) | shallow clones |
| `a11ign/screenreader-worker` | `main` | `4d25cede` (`src/capture-setup.ts`, `capture-probes.ts`, `speech-channel.ts`, `server.ts`) |

Prior work was read first and is not repeated here: `a11ign/nvda-speech-stream` `docs/architecture-review.md`, `spike-report.md`, `protocol.md` and `client-drive-report.md`. Line numbers for guidepup are in its TypeScript `src/`. The earlier review used the compiled `lib/`, so its numbers differ.

## Summary of new findings

These are not in the prior documents.

1. **0.31.0 drops speech messages that arrive together.** Each TLS `data` chunk is passed whole to `JSON.parse`. If two NVDA messages arrive in one chunk, or one message is split across two, the parse fails and the message is dropped without a trace (`NVDAClient.ts:205-216`). 0.41.1 fixes this with line buffering (`NVDAClient.ts:113-127`). How often it happened is **not measured**. In `"initial"` mode a dropped first `speak` turns a spoken step into a wrong phrase or a silent one. *Judgement:* some of the 138 "silent" steps may be drops. This can be checked offline against A11-794's NVDA logs.
2. **guidepup ignores every relay message except `speak`, `cancel` and `channel_joined`** (`NVDAClient.ts:218-232`). Ignored: `client_left` and `client_joined`, which say NVDA left the channel; `wave` and `tone`, which are the browse/focus mode sounds, since NVDA plays a sound and does not speak by default (`browseMode.py:63-65`); and `ping`. *Judgement:* the "half-open socket" that `speech-channel.ts` works around is at least as likely to be NVDA's follower leaving the channel while guidepup's leader socket stays up. guidepup cannot see that, by construction.
3. **Clearing speech can loop without end.** Before every action, `#stopReading` presses Control and repeats while any speech arrives during the wait (`NVDAClient.ts:411-444` at 0.31.0, `345-378` at 0.41.1). A page whose live region speaks more often than about every 1.25 s keeps it looping. The queue stays blocked and nothing times out inside guidepup. The worker's `withTimeout` rejects the caller, but guidepup's queue stays wedged. `spokenPhraseLog` and `stop` then wait on it.
4. **The page sees a Control key-down and key-up before every action.** `stopSpeech` is a real Control key, injected through NVDA Remote (`keyCodeCommands.ts:22-26`, `NVDAClient.ts:432`). Any page with key handlers sees it. This is evidence pollution that no prior document names.
5. **`nvda --quit` is `spawnSync` with no timeout at 0.31.0** (`quit.ts:13-16`). If it hangs, the whole Node event loop hangs: the worker's `withTimeout` cannot fire, and the HTTP server stops answering. 0.41.1 adds a 30 s timeout, but it still blocks the event loop for up to 30 s (`quit.ts:21-24`).
6. **`nvda.type()` uses a separate path**: one `cscript.exe` process per character, through `WScript.SendKeys`. At 0.31.0 nothing is escaped (`sendKeys.ts:26`). `~` types Enter, `+ ^ % ( ) { } [ ]` act as modifiers or raise errors, and the first error stops the rest of the text. The worker swallows the error (`capture-probes.ts:4144, 4156`), so a form fill such as `a+b@example.com` is typed short **with no fault recorded**. 0.41.1 escapes these characters (`sendKeys.ts:19-32`).
7. **0.41.1 changes process behaviour.**
   - It installs SIGINT, SIGTERM, SIGQUIT, SIGHUP and `beforeExit` handlers that tear NVDA down concurrently with the worker's own (`teardown.ts:15-27`).
   - By default it quits any NVDA it did not start, and on `stop()` it launches the *installed* NVDA again (`NVDA.ts:129-186, 434`). On a fleet box with an installed NVDA, that can leave a second screen reader running between captures unless we pass `restoreUserScreenReader: false`.
   - It always rewrites `nvda.ini` through its own lossy INI parser (`NVDA.ts:452`; `parseIni.ts:37-41` turns an empty value into `0`).
   - It adds `dbus-native` and `debug` (and their dependencies: `xml2js`, `sax`, `ms`) to production installs on Windows.
8. **NVDA's own design forbids pipelining caret keys.** Browse-mode line and character moves return without moving if another script is already queued (`cursorManager.py:150-153`). The same guard exists for refresh, selection and editable text (`virtualBuffers/__init__.py:682`, `browseMode.py:1721`, `editableText.py:94, 166, 241, 487`). Sending the next arrow before NVDA has picked up the previous one does not just cut speech: **the caret does not move.** Any asynchronous driver must respect this. The second half of this report is built on it.

---

## Part 1. Subsystem by subsystem

For each subsystem: what it does, the problem, what our version would do, the rough cost, and what we would lose.

### 1.1 Install: what is downloaded, from where, and how it is checked

**What it does.**

- **Read.** guidepup's `manifest.json` names one NVDA asset: `guidepup/nvda`, version `0.2.1-2026.1.1`, with a sha256 (0.31.0 `manifest.json`). 0.41.1 names `0.2.1-2026.3.2`.
- **Read.** `@guidepup/setup` downloads `https://github.com/<repo>/releases/download/<version>/<asset>` (`download-assets.ts:73`) through undici, retrying with backoff (`download-asset.ts:9-73`). It checks the sha256 (`verify-asset-checksum.ts:40`) and unzips with `unzipper` into `%LOCALAPPDATA%\guidepup\nvda\all\<version>\extracted`.
- **Read.** The bundle is built by a scheduled workflow in `guidepup/nvda` (`update.yml`):
  - It asks the GitHub API for nvaccess's latest release and downloads the `nvda_*.exe` installer **with no hash or signature check** (`update.yml:19-58`).
  - It runs `--create-portable-silent` on a GitHub runner (`:60-72`) and copies `overrides/` over the result (`:76-84`).
  - It commits the whole portable tree, DLLs included, through `peter-evans/create-pull-request@v8`, an action pinned by tag, not by commit (`:93-95`).
  - Publishing zips the tree and uploads it with `--clobber` (`publish.yml:17-33`).

**Problems.**

- **Trust chain (Judgement).** The binary that runs as the desktop user and injects keystrokes reaches us through nvaccess, a GitHub runner, a third-party action, the maintainer's review of a binary pull request, the release zip and then the sha256 in the guidepup package. The sha256 protects only the last hop. Nothing verifies NV Access's Authenticode signature on `nvda.exe`.
- **What the bundle bakes in.** **Read**, `overrides/userConfig/nvda.ini` at `0.2.1-2026.1.1`:

| setting | value | line |
|---|---|---|
| remote relay | `selfHosted = True`, `port = 6837`, `key = guidepup` | 33-49 |
| TLS | publicly known private key (`remoteAccess/localRelay/NvdaRemoteRelay.key`) | |
| `loggingLevel` | `OFF` | 69 |
| `saveConfigurationOnExit` | `False` | 66 |
| speech | the OneCore synthesiser, voice "George" (en-GB), at `rate 100` with `rateBoost` | 72-77 |
| vision | the NVDA focus highlighter, drawn on screen | 80-85 |
| `showSpeechViewerAtStartup` | `True` | 93 |
| update checks and usage stats | off | 54-58 |

  *Judgement:* the speech viewer window and the highlighter are on-screen artefacts. They are worth checking against the worker's foreground watch and any screenshots. Logging `OFF` means there is no NVDA log for diagnosis, and A11-794 found that turning on DEBUG moves evidence.
- **Read.** The extracted folder in `%LOCALAPPDATA%` is never re-verified at start. Anything running as that user can replace `nvda.exe`. This is the same for any design.

**Ours.** Ansible downloads the nvaccess installer, pins its sha256, checks the Authenticode signer, builds the portable copy on the box, and writes our own `nvda.ini` from a file in our repository. That file is hashed into the evidence, and the add-on is installed into it.

**Cost (Judgement).** 1 to 2 days, then one pin bump per NVDA release.

**What we lose.** guidepup's automatic NVDA bumps, and its curated config. That config is small, and we can copy it under MIT with the notice kept.

### 1.2 Start, stop and configuration

**What it does at 0.31.0. Read.**

- `NVDA.start()`:
  1. `createGuidepupConfig()` deletes and recreates `…\<version>\sessionUserConfig` from the bundle's `userConfig` (`createGuidepupConfig.ts:19-45`).
  2. With `settings`, it rewrites `nvda.ini` (`setConfig.ts:9-21`). The worker passes none (`capture-setup.ts:1317`), so at 0.31.0 the file stays byte-identical to the bundle.
  3. It runs `spawn(executablePath, ["--config-path", path], { shell: true })` with neither path quoted (`start.ts:22-29`), up to 2 attempts (`:7`).
  4. Readiness is a plain TCP connect to 127.0.0.1:6837 (`isRunning.ts:6-14`), polled every 1,000 ms (`constants.ts:3`) for up to 30 s (`waitForRunning.ts:5`).
  5. Then the TLS client connects (1.3).
- `stop()`: drains the queue, disconnects, then `quit()` runs `spawnSync('"nvda.exe"', ["--quit"], { shell: true })` with no timeout (`quit.ts:13-16`). The session config is deleted only after a failed start (`NVDA.ts:263-267`).

**Problems.**

- **Read.** With `shell: true` and unquoted paths, a profile path that contains a space (`C:\Users\A B\…`) breaks start. Shell metacharacters in `LOCALAPPDATA` or `GUIDEPUP_SCREEN_READERS_PATH` are interpreted by `cmd.exe`. Fixed in 0.41.1 (`start.ts:29-35`, no shell).
- **Read.** `spawnSync` blocks the event loop. See summary finding 5.
- **Read.** Readiness is "something accepts TCP on 6837". Any process on that port counts as NVDA.
- **Read.** The session folder is one per NVDA version, not one per process. Two guidepup sessions on one box would share it, and `rmSync` it under each other.
- **Read.** If `stop()` throws or hangs while `#stopping = true` (`NVDA.ts:294-302`, no `try/finally`), the object is wedged: `start` says "already running" and `stop` says "not running". In practice `client.stop()` swallows its errors, so the real risk is a hang (1.6).
- **Measured** (the worker's own comment, `capture-setup.ts:156`): a cold NVDA start is about 19 s. Up to 1 s of that can be the readiness poll's granularity (**Derived**, from `constants.ts:3`).

**At 0.41.1. Read.**

- No shell (`start.ts:29`).
- A pid file (`guidepupNVDAPid.ts`). The pid is checked by spawning `powershell.exe` (`:37-51`) and by `nvda.exe --check-running` (`isAnyNVDARunning.ts:22-26`) on **every** start (`NVDA.ts:129-165`).
- Readiness is "NVDA joined our relay", polled every 500 ms (`constants.ts:3`, `waitForRunning.ts:13`).
- Remote config is always written through `setConfig` (`NVDA.ts:447-452`).
- Teardown signal handlers are installed (`teardown.ts`).
- The user's NVDA is quit and later restored (`NVDA.ts:156-186`).
- *Judgement:* PowerShell plus `--check-running` adds seconds to each cold start. That is not measured.

**Ours.** Start NVDA by absolute path with no shell, with a per-session config folder and a config file we own. Readiness is the add-on's `hello` on its socket, which is event-driven and means NVDA is really up, add-on loaded. Stop sends `--quit` asynchronously with a deadline, then kills by pid. The worker already does most of the surrounding work: leftover clearing, recycling, bounds.

**Cost (Judgement).** 2 to 3 days with tests. Most of the logic already lives in the worker.

**What we lose.** guidepup's fixes in this area, for example #170 (a quit that never exits) and #165 (starting without a shell). VoiceOver and Orca lifecycles are not affected: they are separate classes.

### 1.3 The relay: speech channel, protocol and credentials

**0.31.0. Read.**

- **NVDA hosts the relay.** NVDA's own local relay binds IPv4 *and* IPv6 on all interfaces (`_remoteClient/server.py:300-302`, NVDA 2026.1.1). The bundle sets the channel key to `guidepup`.
- **guidepup connects as the controller.** It joins as `master` on channel `guidepup`, protocol 2 (`NVDAClient.ts:41-50`). It pins the bundle's public CA and turns hostname checks off (`:165-171`). The CA path is read from the template folder (`:124-142`).
- **Reconnects are unbounded in time.** On `error` it reconnects at once, with no delay, up to 20 consecutive failures (`:52, 187-203`). It has no `close` handler.
- **It trusts every sender.** It accepts any `speak` from anyone in the channel. Nothing checks who sent it (`:205-249`).
- **Reading.** Framing is per chunk (summary finding 1). `priority` is declared but never read (`:38`). Every non-string item in the sequence is dropped (`:236-239`). Parts are joined with `", "` and phrases with `". "` (`:246, 400`).

**0.41.1. Read.**

- **guidepup is the relay.** It runs a TLS server on 127.0.0.1:6837 only (`NVDARelay.ts:131`). The key is `guidepup-` followed by 24 random bytes (`:48`), and a fresh ECDSA certificate is made per session (`generateRelayCredentials.ts:108-148`). NVDA pins it by fingerprint (`NVDA.ts:65-81`).
- **It is strict about who joins.** Exactly one follower is allowed (`NVDARelay.ts:289-297`). There is a 10 s handshake timeout and a 64 KiB cap before the join (`:24-25, 231, 267`).
- **The client side.** Line framing (`NVDAClient.ts:113-127`). Still no keepalive, still no `close` handler, still only `speak` and `cancel`.
- **Judgement.** The key and the fingerprint are written to the session `nvda.ini` in `%LOCALAPPDATA%`, readable by the same user. Another process can squat 6837 first and make `listen` fail with `EADDRINUSE` (`NVDARelay.ts:94-103`). That denies service but cannot impersonate the relay, because NVDA pins the fingerprint.

**What the protocol offers that guidepup throws away. Read**, NVDA 2026.1.1 `_remoteClient`:

- `speak` carries `sequence` with SynthCommands serialised as `[className, fields]` (`serializer.py:113-136`), plus `priority` (`session.py:436-447`).
- `wave` and `tone` (`session.py:333-341`), `pause_speech`, `index`, `client_joined`, `client_left` and `ping` (`protocol.py:14-44`).
- Speech is taken at `pre_speechQueued` (`session.py:344`), which is queue time.
- Callback and cancellable commands are removed before sending (`session.py:88-92, 425-434`).
- The follower ignores `scan_code` and sends keys through `wx.CallAfter(input.sendKey, vk, None, …)` (`localMachine.py:327-339`), which goes through Windows' input path.
- The protocol has **no timestamp and no object information.**

**Ours.** The nvda-speech-stream add-on already replaces this channel. It listens on loopback and has richer events: `gesture`, `speech` with `trigger` and `source`, `cancel`, `settled`, `idle`, `heartbeat` (protocol v1). What remains is authentication (see Part 4) and a main-thread heartbeat (the prior review's angle 5).

**Cost (Judgement).** Already mostly built. 1 to 2 days to harden: an auth token, a ping answered from the main thread, and a reader for `wave` and `tone`.

**What we lose.** Nothing that guidepup's relay gives us beyond what the stream already records. NVDA Remote is a supported NVDA feature. Our add-on uses NVDA internals: 17 names, checked per release.

### 1.4 Key input: `press`, `perform`, `next`, `act`, `type`

**What it does. Read.**

- `press`, `perform`, `next`, `act` and `click` all go through `enqueueAndTap(() => sendKeyCode(cmd))` (`NVDA.ts:325-607` at 0.31.0).
- `sendKeyCode` writes one JSON `key` message per key-down (modifiers first), then the key-ups in reverse. Each awaits only its socket write callback (`NVDAClient.ts:282-300`).
- `click` fires multiple clicks with `Promise.all`, so their key-down and key-up messages interleave (`NVDA.ts:598-606`).
- `type(text)` makes one queued action per character. Each is `sendKeys({characters})`, which writes a temporary `.vbs` file and runs `cscript` with `WshShell.SendKeys "<char>"` (`NVDA.ts:510-520`; `sendKeys.ts:21-32`; `runVbsScript.ts:9-51`).

**Problems.**

- **Read.** The Control press before each action (1.5) is a real key to the page (summary finding 4).
- **Read.** `type` costs a process spawn, a temp file and a full capture cycle per character. With `TYPED_PROBE_TEXT = "123456"` (`capture-probes.ts:295`) that is 6 cycles, each at least about 265 ms plus the spawn, plus up to 1 s if nothing is said. **Derived**, a floor.
- **Read.** At 0.31.0 SendKeys metacharacters are not escaped, so text is silently cut short (summary finding 6).
- **Read.** At 0.31.0 `"cscript"` is resolved through the PATH, and on Windows that can include the working directory (`runVbsScript.ts:9`). This is the executable-hijack advisory.
- **Read.** `type` input reaches the page through a different Windows path (`SendKeys`) than `press` (NVDA Remote, then `SendInput` on the main thread). The two paths may behave differently with NVDA's typed-character echo and interrupt settings (`keyboardHandler.py:612-618`).

**Ours.** Every key, typed characters included, through the add-on: `KeyboardInputGesture.fromName` and `inputCore.manager.emulateGesture` on NVDA's main thread, with one gesture id per key. Text could go as one batch of character gestures where the evidence does not need per-character speech. NVDA's own `emulateGesture` runs `executeGesture` and falls back to `gesture.send()` (`inputCore.py:705-719`).

**Cost (Judgement).** 1 day. The client and the add-on already do keys (`client-drive-report.md`, Measured: 920, 868 and 866 keys sent with no Control press).

**What we lose.** guidepup's `keyCodeCommands` table (about 1,000 lines mapping NVDA commands to keys). We use about 11 of them and can copy them under MIT.

### 1.5 Speech capture: what is logged, and what metadata is lost

**What it does. Read**, 0.31.0 `NVDAClient.ts:342-444`. One action runs:

1. `#stopReading`: send Control without awaiting it (`:432`). Wait for a `cancel` message or 1,000 ms (`:434`, `CANCEL_NOT_FIRE_TIMEOUT`), then a fixed 250 ms (`:439`, `CANCEL_DEBOUNCE_TIMEOUT`). Repeat while any `speak` arrived meanwhile (`:424`).
2. Attach a `speak` listener (`:387`). Run the action (`:389`).
3. In `"initial"` mode, resolve on the first `speak` (`:372-375`). Otherwise reset a 1,000 ms debounce on each `speak` (`:376-379`). If nothing arrives, resolve after 1,000 ms from the end of the action (`:391`, `SPEAK_DEBOUNCE_TIMEOUT`).
4. Push `spokenPhrases.join(". ")` to the log, even when it is empty (`:400`).

0.41.1 is the same, except that the post-action timer uses `captureOptions.initialTimeout` when nothing has been spoken yet (`NVDAClient.ts:311-319`).

**Lost metadata.** Each item is **Read** in guidepup unless it says otherwise.

| what | guidepup | NVDA has it | where in NVDA |
|---|---|---|---|
| when each phrase was queued | none: no timestamp anywhere | the moment of `pre_speechQueued` | `speech/manager.py:248` |
| which gesture caused it | inferred only by "came after the action started" | the gesture object at `decide_executeGesture` | `inputCore.py:474, 522` |
| speech after the first (`"initial"`) | dropped | | **Measured**: 20 of 1,004 Tab steps had more than one utterance (spike report) |
| speech that comes late | given to the *next* step, or eaten by that step's `#stopReading` loop | | **Measured**: 28 of 551 Tab steps late at 250 ms (client drive report) |
| interruptions (`cancel`) | used only inside `#stopReading`, never logged | `speechCanceled` | `speech/speech.py:200-214` |
| priority (`NORMAL`, `NEXT`, `NOW`) | ignored | yes, and assertive live regions use `NEXT` | `priorities.py`; `NVDAHelper/__init__.py:291-296` |
| SynthCommands: character mode, pitch (capitals), language, break, end of utterance | stripped | serialised on the wire | `serializer.py:113-136` |
| index marks (audio progress) | not on the wire; callback commands are filtered | `synthIndexReached`, `synthDoneSpeaking`, but **not** with the `silence` synthesiser, which never notifies | `manager.py:594-599, 721-726`; `synthDrivers/silence.py` |
| mode-switch sounds | ignored (`wave`) | | `browseMode.py:63-65` |
| which control spoke (role, states, name) | none | the event object, or the caret in the buffer | prior review, angle 2 |
| empty parts | a `", , "` artefact: empty strings are not filtered after `trim()` | | `NVDAClient.ts:241-246` |
| the log | returned by reference (0.31.0 `:102`); every read waits for the whole queue (`:100`) | | |

**Ours.** The add-on's `speech` event already carries `t`, `priority`, `commands`, `trigger` and `source` (protocol.md). Missing: `wave` and `tone`, buffer-loading state, and a "script finished" mark (Part 3).

**Cost (Judgement).** A day for the missing events.

**What we lose.** guidepup's string normalisation, which the worker's evidence is shaped around. Any change is a recapture.

### 1.6 Errors, timeouts and recovery

**Read**, both tags unless noted:

- **No per-action timeout inside guidepup.** One in-flight action blocks the queue (`#inFlight`, `NVDAClient.ts:343-349`). The things that can block it without end:
  - the `#stopReading` loop (summary finding 3);
  - `#send` reconnecting through `connect()`, which at 0.31.0 settles only on `channel_joined` or after 20 errors (`:446-470`);
  - a write callback that never fires.
- **`stop()` and `spokenPhraseLog()` both wait for the whole queue** (`#waitForAllActions`). So one stuck action makes stopping and reading the log hang too. The worker bounds each call (`capture-setup.ts:140-160`), but guidepup's internal state stays stuck until the process restarts. The worker's own notes say it ran 342 s past a 280 s budget before every call was bounded.
- **The Control press is sent without awaiting it** (`NVDAClient.ts:432` at 0.31.0, `:366` at 0.41.1). A write error there becomes an unhandled rejection. The worker had to add a process-level `unhandledRejection` handler that recognises socket codes (`server.ts:1765-1777`).
- **A dead or frozen NVDA looks like silence.** If NVDA stops speaking, every step costs about 1,000 + 250 + 1,000 ms and logs `""`, with no error. Nothing in guidepup checks health. **Measured**, for the stream (client drive report): a main-thread suspension was silent in 2 of 6 trials. guidepup has no signal at all.
- **0.31.0 reconnect loop.** It retries with no backoff (`:195`). After the 20th failure on a connection that had once succeeded, `onError` is not called (`:200`), so the client is dead and nobody is told.

**Ours.** Every step has a deadline inside the driver, and a timed-out step is cancelled, not left in flight. A main-thread ping (prior review, angle 5). A `hello` per connection, with fault codes for "socket closed mid-step", "no gesture event", "no settle", each recorded on the step.

**Cost (Judgement).** 2 days, mostly tests.

**What we lose.** Nothing guidepup does well here.

### 1.7 What makes runs slower or flakier than they need to be

This is a list. The time budget is in Part 2.

- **Read.** A Control press plus a fixed 250 ms before every action, including actions whose speech we do not need. Repeated while speech continues.
- **Read.** A fixed 1,000 ms on every silent step. 0.41.1 makes it configurable as `initialTimeout`, and **the worker does not set it** (`capture-setup.ts:1317`).
- **Read.** A process spawn per typed character.
- **Read.** Start readiness polled at 1 s (0.31.0) or 0.5 s (0.41.1). Pid checks by PowerShell at each start (0.41.1).
- **Read.** `spawnSync` for quit.
- **Read.** Framing drops (0.31.0) and the unbounded stop-reading loop.
- **Read**, in the bundle: the real OneCore synthesiser playing audio, a speech viewer and a highlighter. These do not slow guidepup's own timing (it reads at queue time) but they load the box. *Judgement.*

### 1.8 Telemetry we cannot get through guidepup today

Per step: the time of the key and of each utterance; every utterance, not only the first; cancels; priority; synthesiser commands; mode sounds; the object that spoke; NVDA's event queue state; buffer loading state; NVDA's health; and whether NVDA is still in the channel. Per session: NVDA version, the config hash, and the add-on and NVDA log level.

guidepup exposes `getSettings()`, read back through a lossy parser (`parseIni.ts:28-50`), and a `debug` namespace at 0.41.1 only (`debug.ts`). **Read.**

### 1.9 Platform and dependency side effects

| item | 0.31.0 | 0.41.1 |
|---|---|---|
| Node | no limit | `engines: node >=24` |
| production dependencies | `plist`, `xmlbuilder`, `@xmldom/xmldom` | adds `dbus-native`, `debug`, `ms`, `xml2js`, `sax` (`package-lock.json`) |
| signal handlers | none | installed while NVDA runs (`teardown.ts:21-25`). The worker's own SIGTERM handler (`server.ts:1786-1795`) will race guidepup's teardown. *Judgement:* harmless, but both call `quit()` |
| user NVDA | "already running" error | quit and restore, on by default (`NVDA.ts:434`) |
| `nvda.ini` | untouched without `settings` | always rewritten by guidepup's INI writer |

---

## Part 2. Performance: synchronous versus asynchronous

### 2.1 guidepup's execution model, exactly

**Read**, the same at both tags (`NVDAClient.ts` 0.31.0 `311-409`, 0.41.1 `231-343`):

- **One request in flight at a time.** `enqueueAndTap` pushes to `#queue`, and `#processQueue` runs one item at a time (`#inFlight`). Each item:
  1. clears speech (Control, wait, 250 ms);
  2. sends the key;
  3. waits for the first speech or a timer;
  4. appends to the log;
  5. resolves.

  Then the next item starts.
- **The caller cannot overlap or pipeline.** Calling `press()` several times without awaiting only queues them, and each still pays its own clear-and-wait. `spokenPhraseLog()` and `lastSpokenPhrase()` wait for the whole queue first.
- **Speech is pushed, not polled.** It arrives as socket `data` events, which become `speak` events. Only NVDA's readiness at start is polled.
- **No timing information per phrase.** Phrases are strings.

The waits, fixed or event-driven:

| wait | kind | value | where |
|---|---|---|---|
| for the `cancel` after Control | event, with a timer as fallback | up to 1,000 ms | 0.31.0 `NVDAClient.ts:54, 434`; 0.41.1 `:31, 368` |
| after the cancel | **fixed** | 250 ms | 0.31.0 `:53, 439`; 0.41.1 `:30, 373` |
| repeat the clear while speech continues | event-driven, unbounded | n × (cancel + 250 ms) | 0.31.0 `:424`; 0.41.1 `:358` |
| key write | event (socket write callback) | about 0 | `:282-300` |
| first speech in `"initial"` mode | event | NVDA's latency | `:372-375` |
| no speech | **fixed** | 1,000 ms; 0.41.1 `initialTimeout` | 0.31.0 `:391`; 0.41.1 `:312-319` |
| `capture: true`, after each phrase | **fixed debounce** | 1,000 ms | `:376-379` |
| start readiness | **poll** | 1,000 ms (0.31.0), 500 ms (0.41.1), up to 30 s | `constants.ts:3`; `waitForRunning.ts` |
| relay join (0.41.1) | event, with a timer | 10 s | `NVDAClient.ts:29, 99` |
| quit | synchronous, blocks the event loop | none (0.31.0), 30 s (0.41.1) | `quit.ts` |
| a typed character | process spawn plus the full cycle | | `sendKeys.ts`, `runVbsScript.ts` |

### 2.2 Time budget for one step

The tables below give the guidepup floor at 0.31.0 for the worker's `"initial"` mode. "Measured" means from A11-794's events (`spike-report.md`, "Time per step").

**A spoken step:**

| part | value | label |
|---|---|---|
| Control to `cancel` | about 15 ms (265 ms median gap minus the fixed 250) | Derived |
| fixed wait after the cancel | 250 ms | Read |
| key to first utterance | 33 ms median (90th percentile 107 to 114 ms) | Measured, the stream's clock |
| **floor, mean** | **313 ms (box B), 318 ms (box A)** | Measured |

**A silent step:** the same, plus 1,000 ms. Mean floor **1,218 and 1,248 ms**. Measured.

**A typed character:** the spoken or silent floor, plus a `cscript` spawn and a temporary file. The spawn cost is **not measured**.

At 0.41.1 with `initialTimeout = 250`, a silent step would be about 515 ms (**Derived**: 265 + 250).

### 2.3 Time budget for one typical capture

**Derived** from the spike report's 9 captures, 5,915 key steps. The floor is summed over 5,759 of them (those with a Control press to pair with and a `settled` event, `measure/report.py` `saving_by_page`), with 138 silent steps:

| item | over 9 captures | per capture |
|---|---|---|
| key steps in the floor | 5,759 | about 640 |
| guidepup floor, measured sum | 1,943.4 s | **about 216 s** |
| of which the fixed 250 ms after Control | 5,759 × 0.25 = 1,440 s | **about 160 s** |
| of which the silent 1,000 ms | 138 × 1.0 = 138 s | **about 15 s** |
| the rest: cancel round-trips and key-to-first-speech | about 366 s | about 41 s |
| capture wall clock | | **224 to 467 s** (job manifests, Measured) |
| cold NVDA start, when not reused | | about 19 s (worker comment, Measured) |

**The fixed 250 ms is the largest single cost in a capture**: about 160 s of about 216 s of key-step floor. The capture is 224 to 467 s in all. Removing the 1,000 ms silent wait (the upgrade's `initialTimeout`) is worth about 15 s a capture.

### 2.4 Against an event-driven design

The design: a continuous speech stream timed by NVDA, waits ended by observed events, and keys sent without waiting for speech where the walk does not need the reply.

**What it would save. Derived**, from the spike report's settle table:

- **With one fixed settle window** (what the spike built), the stream's mean is:
  - **306 to 309 ms** for a spoken step at 250 ms, against guidepup's 313 to 318 ms;
  - **278 ms** for a silent step, against 1,218 to 1,248 ms.

  That saves about 20 s a capture (175.3 s over 9), and **132 of the 175 s are silent steps**. At 150 ms it would save about 84 s a capture but lose Tab's landmark context. A single window moves the timer; it does not remove it.
- **With the window chosen per kind of key** (Part 3's contract): for caret and quick-navigation keys, whose speech is queued inside the script, the step can end when NVDA's queue is empty, with no window. *Judgement:* that saves up to about 250 ms on each such step. If, say, 400 of a capture's 640 floor steps are caret or quick-nav keys, that is **on the order of 100 s a capture**. The split by key, and the true no-window lateness for arrows, have **not been computed**. A11-794's recorded `settled` and `speech` events are enough to compute them offline (the next step below).
- **Keys sent without waiting for the reply.** NVDA's source rules this out for caret navigation (summary finding 8; `cursorManager.py:150-153`). It is open only for keys whose effect we do not record: positioning (`Control+Home`), mode switches, and typed text where per-character speech is not evidence. *Judgement:* a few seconds a capture, from typing and positioning.

**What it would risk:**

- **Ordering.** NVDA runs gestures' scripts in arrival order on one FIFO queue (Part 3), so ordering *between scripts* is safe. It is not safe between a script and the browser's own events.
- **Late speech given to the next step.** This is the measured fault: Tab speech late on 28 of 551 steps at 250 ms (client drive report). An event-driven design can label it by its cause (`trigger.kind = event`, the object it came from) instead of by time, but **it cannot know when the browser will stop sending events**. That still needs an event to wait on, or a bounded window. See 3.4.
- **NVDA's own pacing.** Scripts skip when another script is waiting (`isScriptWaiting`), and win-events are capped at 10 per thread per pump (`orderedWinEventLimiter.py:11, 105-109`). So flooding NVDA changes what it says. **Measured** (client drive report): an emulated key cancelled speech in 60 of 60 trials, the same as an injected key. The *order* of `cancel` and new speech differed between the two.

### 2.5 Where the spike's measurements answer this, and where they do not

**They answer:**

- The per-step floors on both sides, from the same events.
- That guidepup's silent wait is the main recoverable cost **at a single 250 ms window**.
- That arrows and letters had 0 late utterances at 250 ms on 480 steps. Tab did not hold: 28 of 551.
- That the client alone, with no Control press, reproduced guidepup's lists on three pages (317 of 317, 203 of 204, 278 of 278).

**They do not answer:**

- **Whether the stream was faster in practice.** No capture was timed end to end with the stream driving the keys against guidepup driving them. The 175 s is offline arithmetic on floors (the spike report says so). The client drive's medians (285 to 418 ms) were measured differently, and the report itself calls that "a statement of order, not a saving".
- Lateness per key below 250 ms.
- The cost of `initialTimeout` in a real capture.
- How often the 0.31.0 framing drop happens.
- What a step-ending signal other than a timer would do (Part 3).

---

## Part 3. What NVDA itself allows: the contract for an asynchronous driver

The source is NVDA `release-2026.1.1`. What changes in 2026.3.2 is given at the end.

### 3.1 The threading model

**Read.**

- **Keys arrive on a separate hook thread.** A real or injected key reaches `winInputHook`'s low-level hook, which runs on its own thread (`winInputHook.py:105-121, 132-138`).
- **The gesture is decided on that thread, and run on the main thread.** `keyboardHandler.internal_keyDownEvent` calls `inputCore.manager.executeGesture(gesture)` on that thread (`keyboardHandler.py:168, 276`). `executeGesture`:
  1. asks `decide_executeGesture` (`inputCore.py:522`);
  2. queues `speech.cancelSpeech` on `queueHandler.eventQueue` if the gesture's speech effect is cancel (`:551-573`);
  3. queues the script with `scriptHandler.queueScript` (`:616`).

  A key with no script raises `NoInputGestureAction` and passes to the application (`:598, 622`; `keyboardHandler.py:277-285`).
- **The queue is FIFO and drained on the main thread.** `eventQueue` is a `SimpleQueue` (`queueHandler.py:18`), drained by `pumpAll` (`:80-102`) inside the core pump on the main thread (`core.py:997-1020`). In each pump cycle, `IAccessibleHandler.pumpAll()` turns pending win-events into queued NVDA events *before* `queueHandler.pumpAll()` runs the queue (`core.py:1007-1009`). Input requests an immediate pump. Other work may wait up to `PUMP_MAX_DELAY = 10` ms (`core.py:55, 995`). `gainFocus` events are immediate (`eventHandler.py:66`).
- **A script runs to completion before the next queued item.** `executeScript` (`scriptHandler.py:271-304`) is synchronous. Any `speech.speak` call inside it runs `SpeechManager.speak`, which calls `pre_speechQueued` **synchronously** (`manager.py:246-248`).

**Therefore (Read):** the speech that gesture N's *script* produces synchronously is queued before gesture N+1's cancel and script run. **NVDA guarantees "gesture N's script's speech before gesture N+1's script."** It does not guarantee anything about speech that comes from events.

- **Emulated keys.** `inputCore.manager.emulateGesture` called on the main thread (the add-on's path) runs `executeGesture`, and so queues the same way (`inputCore.py:705-719`).
- **Remote keys.** NVDA Remote's keys (guidepup's path) go `wx.CallAfter`, then `input.sendKey`, then the hook thread (`localMachine.py:339`).

### 3.2 The speech pipeline

**Read**, `speech/speech.py` and `speech/manager.py`:

1. **`speech.speak(seq, priority)`** (`speech.py:1086`):
   1. filters the sequence;
   2. **hands it to the speech viewer at that moment** (`:1106`);
   3. notifies `pre_speech` (`:1107`);
   4. returns early if speech mode is off or beeps, or for on-demand mode (`:1108-1128`);
   5. drops empty strings and inserts language changes (`:1129-1158`);
   6. calls `_manager.speak` (`:1187`).
2. **`SpeechManager.speak`** notifies `pre_speechQueued` (`manager.py:248`) and queues by priority. `Spri.NOW` interrupts the synthesiser (`:292-294, 264-268`). The synthesiser gets the speech later, in `_pushNextSpeech`.

So the speech viewer and `pre_speechQueued` see text **at queue time**. The synthesiser speaks it **later**.

- **Priorities.** `NORMAL = 0`, `NEXT = 1`, `NOW = 2` (`priorities.py`). Assertive live regions use `NEXT`, polite ones `NORMAL` (`NVDAHelper/__init__.py:291-296`).
- **Index marks.** `IndexCommand` (`commands.py:116`) is reported by the synthesiser through `synthIndexReached`, then queued to the main thread (`manager.py:594-599`). `synthDoneSpeaking` works the same way (`:721-726`). These are **audio-time** signals. The `silence` synthesiser never sends them (`synthDrivers/silence.py`), so they cannot end a step if we ever go silent.
- **Cancel.** `cancelSpeech` notifies `pre_speechCanceled`, calls `_manager.cancel()`, then notifies `speechCanceled` (`speech.py:200-214`).
- **Which keys cancel speech.** By default every gesture's speech effect is cancel (`inputCore.py:161-165`). For keyboard keys (`keyboardHandler.py:602-621`):
  - Shift pauses or resumes instead.
  - Volume keys and vk `0xFF` do nothing.
  - Character keys do not cancel if `keyboard.speechInterruptForCharacters` is off.
  - Enter does not cancel if `keyboard.speechInterruptForEnter` is off.

  Both settings default to on (`config/configSpec.py:188-189`). Modifiers such as Control also cancel: the cancel is queued before the modifier check (`inputCore.py:551-598`). **This is why guidepup's Control press works, and why it is not needed: the action's own key cancels.**

### 3.3 Speech that no gesture caused

**Read:**

- **Browser events.** Focus, caret, value, name and state changes come from in-process win-events and IA2 events. They are limited by `orderedWinEventLimiter` (10 per thread per pump, `:11, 105-109`), queued with `eventHandler.queueEvent` (`eventHandler.py:49-66`) and run in pump order. They arrive **when the browser fires them**, which is after the browser has handled the key in its own process.
- **Tab in browse mode.** It is a script (`browseMode.py:2616`), but it usually just calls `gesture.send()` or `obj.setFocus()` (`:1844-1897`). The speech then comes from the browser's later `gainFocus`. Its delay is set by the browser, not by NVDA. This is the measured Tab lateness.
- **Arrows and quick-nav.** `kb:downArrow` and `kb:upArrow` (`cursorManager.py:553-554`) move the buffer caret and call `speech.speakTextInfo` *inside the script* (`cursorManager.py:139-215`). Their speech is synchronous with the gesture. **Measured** for comparison: arrows had 0 late utterances at 250 ms.
- **Live regions.** Reported from the browser helper (`nvdaHelper/remote/ia2LiveRegions.cpp`) over RPC to `nvdaControllerInternal_reportLiveRegion`. That queues `speech.speakText` with `NEXT` or `NORMAL` priority (`NVDAHelper/__init__.py:268-296`). It arrives at any time and has no gesture.
- **Document load and buffer updates.**
  - `loadBuffer` builds the buffer on a **background thread** and sets `isLoading` (`virtualBuffers/__init__.py:551-558`). It queues `_loadBufferDone` when finished (`:587-606`).
  - "Loading document…" is spoken after 1,000 ms (`:553, 617-619`).
  - `documentLoadComplete` can trigger the first report (`:608-615`).
  - After DOM changes, the in-browser backend renders on a **100 ms timer** (`nvdaHelper/vbufBase/backend.cpp:85-87`).

  So a key pressed within about 100 ms of a page change can read a stale buffer.
- **Mode switches.** Browse and focus mode switches play a sound, not speech, by default (`browseMode.py:63-65`). They reach no speech hook.

### 3.4 The contract this gives a driver

**Exact attribution, without timers. Read, plus Judgement on the method.**

When the add-on emulates gesture N on the main thread, `executeGesture` puts N's cancel and N's script on the FIFO queue. If the add-on then immediately queues a marker function, the marker runs **after N's script has finished**. Every `pre_speechQueued` between the `gesture` event and the marker is N's own script speech.

The one exception is speech queued from other threads between the two queue calls: live regions over RPC, and the hook thread for a real keyboard. Those carry their own triggers.

This replaces "wait for the first speech, or 1 s" with "wait for the marker", and it is the same for silent steps. **A silent caret step ends when its script ends: no 1,000 ms, no 250 ms.**

**Where it must still wait, and on what:**

| key | wait on | fallback |
|---|---|---|
| Arrows, letters, quick-nav (script-spoken) | the marker; nothing else | none needed beyond a deadline |
| Tab, Shift+Tab, Enter, Space or activation, typing into fields | the **browser's event** that the key causes: a `gainFocus`, `caret` or `valueChange` event for an object other than before, executed, then the queue empty (`queueHandler.isPendingItems`, `eventHandler.isPendingEvents`, `eventHandler.py:91`) | a short window bounded per key, recorded on the step |
| Page loads (Enter on a link, `NVDA+F5`, `Control+Home` after a load) | the tree interceptor's `isReady` and `not isLoading` (`virtualBuffers/__init__.py:548-549`), then `documentLoadComplete` or the first report, then the queue empty | none: a page wait, as now |
| A key that follows a DOM change | at least one buffer render (`backend.cpp:87`, 100 ms) | *Judgement:* or a buffer-updated signal, which NVDA does not expose; that needs testing |
| Live regions and other gesture-less speech | never waited on; recorded with `trigger.kind = event` and its priority, and attributed by cause, not by order | |
| Audio | index reached and done speaking only if we care what was *heard*. They are not step ends, and they are missing under the silence synthesiser | |

A Tab focus event can still arrive after the queue is empty, because the browser has not fired it yet. The 28 late Tabs out of 551 are that case.

**What the stream protocol already carries. Read**, `protocol.md`:

- `gesture` with `commandId` (the client's key id).
- `speech.trigger` with `{kind: key, key, commandId}` or `{kind: event, name}`, plus `priority` and `commands`.
- `settled` with `after` (the queue empty).
- `idle` with `after` and `commandId`.

**Missing:**

- the per-script completion marker;
- the event object's identity on `trigger` (`source` has it, but A11-794 found 28.3% of `caret` sources name a different object);
- buffer `isLoading` and `isReady`;
- `wave` and `tone`;
- `pre_speechCanceled` versus `speechCanceled` timing.

### 3.5 What changes in 2026.3.2

**Read**, diffs of the files named above:

- `queueHandler.py`, `eventHandler.py`, `speech/manager.py` and `speech/extensions.py`: **lint and typing only.**
- `executeGesture` keeps the same queue, cancel and script structure (`inputCore.py:542`, `queueScript`).
- `_remoteClient/session.py` `sendSpeech` is unchanged. `server.py` adds message-size limits before and after authentication. Braille extension points moved to `braille.extensions.*`.
- `cursorManager.py` keeps the `isScriptWaiting` guard (`:253`).
- **No change to the contract above.**

### 3.6 Tying this back to Part 2

A design on this contract would:

- remove the Control press and the 250 ms: about 160 s a capture of fixed wait, **Derived**;
- remove every fixed silent wait: about 15 s;
- remove the single settle window for script-spoken keys, which is about 250 ms a step on those keys and **not yet counted by key**;
- keep bounded, event-ended waits only for Tab, activation and page loads.

The 160 s is not all saved: each step still costs NVDA's own script and event time, about 33 ms median from key to first speech (Measured). *Judgement:* a realistic floor per capture is the key-to-marker time plus the Tab and page waits. That may be under half of today's about 216 s, but **it is not measured**.

**The true remaining risks:**

1. **Browser events that come after NVDA's queue is empty.** This is Tab's measured 5.1% at 250 ms. A per-key event wait reduces it but cannot prove an event will never come. Late speech must stay labelled by cause, never folded into the next step by order.
2. **Pipelining is forbidden for caret keys** (`isScriptWaiting`). The driver must send key N+1 only after N's marker, so per-step round-trips stay.
3. **Buffer staleness**: 100 ms after DOM changes.
4. **Emulated keys are not physical keys.** The cancel and speech order differed (client drive report). A hand on a real keyboard was never tested.
5. **Main-thread freezes stay silent** unless there is a main-thread heartbeat. **Measured**: 2 of 6.
6. **Internals upkeep.** The marker uses only public `queueHandler`. Event identity and buffer state use more NVDA names, each checked per release.

---

## Part 4. Security: is 0.31.0 exposed beyond the two advisories?

Both advisories apply to 0.31.0 as stated. These are additional, or specific to how we use it:

1. **Forged evidence. Read**, `NVDAClient.ts:205-249`. Anyone who can join the 0.31.0 relay can also *send* `speak` messages, and guidepup records them as NVDA's speech, because it never checks the sender. The advisory names reading speech and injecting keys. It does not name **falsifying the captures**, which for us is an evidence-integrity problem.
2. **The window is the box's uptime.** *Judgement*, from `capture-setup.ts`: the worker reuses NVDA across captures, so the relay (bound to all IPv4 and IPv6 interfaces, `server.py:301-302`) is open whenever the worker is. The advisory's "requires an active session" is always true for us.
3. **The firewall alone is not enough.** *Judgement.* Loopback is shared by every session and user on a Windows box. Any local process can join with the key `guidepup`, whatever the firewall says. The IPv6 listener needs its own rule check.
4. **Authenticated captures** (ADR 0038, per `capture-setup.ts:335`). Signed-in page content is spoken over that relay. *Judgement:* that is a disclosure risk specific to us.
5. **`spawn(..., { shell: true })` with unquoted, environment-derived paths** (`start.ts:22-29`, `quit.ts:13-16`). Exploiting it needs control of the same user's environment, so it is low. It is fixed in 0.41.1. **Read.**
6. **The NVDA binary's trust chain** (1.1): no signature check of nvaccess's installer, and a third-party action pinned by tag. This applies to both versions. *Judgement:* medium-low, and fixable on our side.
7. **Not an exposure for us, by our reading.** `nvda.type()` at 0.31.0 builds a separate VBScript for each *single character* (`NVDA.ts:515-519`, `sendKeys.ts:26`). A single character cannot close the string and add code, so the advisory's `nvda.type` injection does not apply to our calls as far as the source shows. The advisory text is not specific about which versions are affected. The worker's `windowsActivate` and `windowsQuit` arguments come from its own browser table (`capture-setup.ts:625, 1883`), not from requests. *Judgement:* not checked beyond that.

**Not checked:** whether the fleet installs NVDA through `@guidepup/setup` or through Ansible; which firewall rules the boxes have; and whether any box is reachable.

---

## Part 5. Owning each piece: the strongest reasons for and against

### Reasons to own (ranked)

1. **Per-step control: keys and speech through the add-on.**
   - It removes the largest fixed cost, about 160 s a capture of 250 ms waits (Derived), and the 15 s of silent waits.
   - It stops sending Control to the page.
   - It gives exact attribution of script speech by a queue marker (Read, NVDA's FIFO), and keeps late speech labelled by cause.
   - It is mostly built already.
2. **Fault visibility.** guidepup cannot see NVDA leave the channel, a frozen main thread, or a wedged queue. A deadline per step, a main-thread ping and `hello`/`client_left`-style events turn silent faults into recorded ones.
3. **Evidence integrity.** No forged `speak` from a shared channel. A config file we own and hash. No lossy INI round-trip.
4. **Provenance of NVDA.** Signature-checked from nvaccess, pinned by us, on our schedule.
5. **Lifecycle.** Asynchronous, bounded quit; per-session folders; no surprise restoring of the user's NVDA. This is cheap, but the gain is small after the upgrade.

### Reasons not to (ranked)

1. **The upgrade fixes the urgent things for almost nothing.** Both advisories, the framing bug, unescaped typing, shell spawning, and the silent wait through `initialTimeout`. It costs an NVDA pin move (to 2026.3.2) and a recapture, which owning would cost as well.
2. **We lose the other screen readers and upstream work.** VoiceOver and Orca, the maintainer's fixes (the two advisories came from upstream), and the curated bundle and command table.
3. **The savings are derived, not measured.** No end-to-end capture has been timed with the stream driving. Tab's late events remain whatever we do.
4. **Upkeep on NVDA internals, and one maintainer.** The add-on already uses 17 NVDA names. Event identity and buffer state add more, some of them private.
5. **Any change to how keys are sent or speech is cut is a recapture** and a change to evidence, which is the owner's decision.

---

## Part 6. Recommendation

1. **Upgrade to 0.41.1 now**, as its own change. Pass `restoreUserScreenReader: false` and set `captureOptions.initialTimeout`. Check that `speech-channel.ts` is now inert (it has nothing to wrap) and that the worker's SIGTERM path still exits cleanly. If the upgrade waits: block inbound traffic to the bundled `nvda.exe` on IPv4 *and* IPv6 through Ansible. Accept that this does not stop local processes from joining.
2. **Keep guidepup for lifecycle and as the fallback backend**, behind the `ScreenReaderSession` seam the prior review proposed. Lifecycle is the piece least worth owning.
3. **Own the per-step channel through the add-on, gated on one offline and one live measurement:**
   - **Offline:** from A11-794's recorded `gesture`, `speech` and `settled` events, count by key how many steps would end at "queue empty" with no window, and how many speak late. That answers the per-key saving without a box.
   - **Then build:** add the queue marker after each emulated gesture, and event waits for Tab, activation and page loads.
   - **Live:** time one capture end to end against guidepup on the same pages and box, with the lists compared as in the client drive.
   - **Stop if:** the end-to-end saving is under 15% of capture time, or any list differs beyond the gate's noise.
4. **Do not pipeline caret keys.** NVDA skips them by design.
5. **Separately:** build the NVDA bundle from nvaccess with a signature check, and own `nvda.ini`. Do this whether or not we keep guidepup, because the config is evidence.

**What would make this wrong:**

- The offline count shows few script-spoken steps.
- The marker does not hold for real keyboard keys, because they come through the hook thread.
- 0.41.1 with `initialTimeout` already brings captures within budget, and the owner values VoiceOver and Orca over the per-step record.
