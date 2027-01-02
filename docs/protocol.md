# The stream's protocol (version 2)

The add-on listens on `127.0.0.1` only, port 6850 by default (`port` in its settings; guidepup holds 6837). Every message is
one JSON object on one line, ending in `\n`. `test/fixtures/session.jsonl` holds one hand-written line of every event type; the
Python tests and the Node tests both read it, and a client written elsewhere tests against a copy of it.

## Access

A client's **first line** is the session's token, the one in the add-on's `settings.json`:

```json
{"type":"auth","token":"5f0c..."}
```

The add-on answers with `hello`, and the client is registered then: events before that are not its own. Anything else (a wrong
token, another message first, a line over 4096 bytes, silence for 5 seconds, or no token in the settings at all) is answered
with one `error` event whose `where` is `auth` and whose `seq` is `0`, and the connection is closed. No message of such a
connection is run.

## Fields every event has

| field | meaning |
|---|---|
| `v` | The protocol version, `2`. A client refuses any other. |
| `seq` | Counts up by one for every event the add-on builds. A gap means events were lost: a `dropped` event says how many. |
| `t` | The add-on's `time.perf_counter()` in milliseconds. Only differences within one session mean anything; `hello.wallClock` pairs one `t` with the wall clock. |
| `type` | One of the types below. |

## Events

| type | fields | when |
|---|---|---|
| `hello` | `nvda`, `wallClock`, `commands`, `settleMs`, `bufferChanges`, `focusCommand`, `documentApi`, `scriptSpeech`, `nearLine`, `eventOrder` | First line of every accepted connection and of the record file. `bufferChanges: true` says every update of a buffer is sent as `bufferChange`. An older build lacks it, as does one that could not hook NVDA's updates: its silence says nothing about the page. `focusCommand: true` says the `focus` message below is taken; an older build lacks it. `documentApi: true` says `buffer` and `pong` carry `api`; an older build lacks both. `scriptSpeech: true` says `speech` carries `inScript`; an older build lacks both. `nearLine: true` says the `near` message below is taken; an older build lacks it. `eventOrder: true` says every key and read is sent ([The order of events](#the-order-of-events)); it needs `treeRecording`, and an older build lacks it. `inScript` means said while a key's script was running: it answers a title or current-line report, which NVDA speaks there. Speech NVDA puts off until after the script (say all, Find and Elements List results) is `false`, and what a script that runs NVDA's queue lets through is `true`. |
| `gesture` | `key`, `isModifier`, `commandId` | NVDA is about to run a key (`inputCore.decide_executeGesture`). `commandId` is the client's id, or `null` for a key pressed by hand. |
| `speech` | `raw`, `strings`, `text`, `commands`, `priority`, `trigger`, `source`, `inScript` | A sequence was queued for the synthesiser (`pre_speechQueued`). |
| `scriptDone` | `commandId`, `after`, `mode` | The marker: the key's script has finished. `after` is the `seq` of its `gesture`. A client's key NVDA has no script for is passed to Windows and gets one too. A key pressed by hand gets one only when NVDA has a script for it. |
| `cancel` | none | NVDA cancelled speech (`speechCanceled`). |
| `event` | `name`, `source` | NVDA has **run** one of its events on an object: `gainFocus`, `focusEntered`, `valueChange`, `documentLoadComplete`, `typedCharacter`, `liveRegionChange`, `alert`, `nameChange` or `stateChange`. The speech it caused comes before it. |
| `buffer` | `state`, `document`, `mode`, `api` | The focused document's buffer changed: `loading`, `ready` (`isReady` and not `isLoading`) or `none`. A dead document (`isAlive` false: it is gone and NVDA holds it until the focus moves) is `none` too, with `mode`, `api` and `document` `null`; the add-on does not take the focus again for it by itself, so a client asks (`focus` below). `document` numbers each document seen, and is `null` for `none`. A document that is not a virtual buffer is `ready` at once. `api` is what NVDA reads it through: `virtualBuffer` (IAccessible2), `uia`, or `null` for no document or neither. |
| `bufferChange` | `document`, `count`, `ms` | NVDA updated a ready virtual buffer (`VirtualBuffer._handleUpdate`, which the add-on wraps), whether or not the text changed: a state such as "clickable" is not text. `document` is the number `buffer` uses, and `count` is how many updates that document's buffer has had. Updates less than 20 ms apart are sent as one event with the newest count. Sent whatever the settings are. With `bufferRecording`, `ms` is what reading the newest update took on NVDA's main thread; without it, `ms` is `null` and neither the text nor its length is read. It does not earn a `settled` or delay an `idle`. |
| `rawKey` | `vkCode`, `scanCode`, `extended`, `injected`, `pressed`, `mode` | Only with `treeRecording`: a key going down (`pressed: true`) or up, as NVDA's keyboard hook sees it (`inputCore.decide_handleRawKey`). See [The order of events](#the-order-of-events). |
| `read` | `kind`, `document`, `changes`, `start`, `end`, `ms`, `count`, `mode` | Only with `treeRecording`: NVDA read a virtual buffer. See [The order of events](#the-order-of-events). |
| `sound` | `file` | NVDA played a wave file. `focusMode.wav` and `browseMode.wav` are played for mode changes, which it does not speak. They are not a sign of the mode: see `mode` below. |
| `synthSpeak` | `indexes` | The synthesiser was handed an utterance that ends at these indexes (`pre_synthSpeak`). |
| `index` | `index` | The synthesiser reached this index (`synthIndexReached`): the audio has got that far. A cancelled index is never reached, and the `silence` synthesiser reports none. |
| `settled` | `after` | NVDA's event queue is empty and no events are pending, **checked on NVDA's main thread**, so never in the middle of a script or a handler. Sent after each burst of activity. `after` is the `seq` of the last `gesture`. |
| `idle` | `after`, `commandId`, `settleMs` | `settleMs` milliseconds with no new gesture, speech or cancel, the queue empty and no buffer loading. A quiet window: see below. |
| `audioDone` | none | The synthesiser finished playing (`synthDoneSpeaking`). Often long after `idle`. |
| `pong` | `id`, `mode`, `api` | The answer to a `ping`, from NVDA's main thread. `api` as on `buffer`, read now. |
| `dropped` | `count`, `fromSeq`, `toSeq` | The sender's buffer was full and the oldest events were lost. Its own `seq` is `toSeq`, a number the lost events no longer use. |
| `heartbeat` | none | Nothing else was sent for `heartbeatMs`. The client treats a longer silence as a half-open socket. It comes from a thread of its own, so it does **not** show that NVDA is alive: `ping` does. |
| `focusRetaken` | `reason`, `id`, `source`, `inDocument` | The add-on asked Windows where the focus is and queued that as a `gainFocus`. By itself (`id` `null`): NVDA's watchdog cancelled a COM call while NVDA was taking the focus, after a freeze the foreground window had no focus object (`the foreground window has no focus object after a freeze`), after a freeze the focus Windows has is in a web document NVDA has no buffer for, though its own rule gives it one (`the document was lost in a freeze`), or after a freeze a document holds the focus Windows has, while NVDA's own focus object is held by none (`the focus was cut off from its document in a freeze`). One such repair waits at a time, and there are at most 5 for one foreground window since a focus was last taken; a focus that is taken, or another foreground window, starts the count again, and the sixth is refused with one line in NVDA's log. A check after a freeze waits while a `gainFocus` is still queued. A hung app is answered for with a plain window, its own or Windows' stand-in (class `Ghost`, titled `... (Not Responding)`), and no recovery follows when it answers. So where the foreground window is hung or is the stand-in as the add-on looks at the focus or takes it (a client's question included), it watches whichever window is in front, and once that one answers it makes the same check once more; an app that lost nothing gets no repair. Or because a client asked (`focus` below), with the question's `id` and `reason` `a client asked`, as often as it asks. In either case, where the document is lost in that sense, NVDA's focus is first put on the desktop, as at its start, so that every ancestor is walked again. `source` is the object found (as on `speech`, `how` is `focus`), `null` when there is none, and then nothing is queued. `inDocument` says whether that object is a web document or inside one (it or an ancestor has the role `DOCUMENT`); `false` also when there is no object or it could not be walked, which an `error` event then says. An older build sends `reason` alone, and nothing when there is no object. |
| `near` | `id`, `document`, `rect`, `text`, `focus`, `ms`, `reason`, `wholeDocument` | The answer to `near` below, read on NVDA's main thread; see [What is near](#what-is-near). |
| `error` | `where`, `message`, `commandId` | A handler in the add-on failed (speech is never affected), or a command or a connection was refused. |

### `mode`

`"browse"`, `"focus"`, or `null` where the focused object has no ready document that has these modes (no document, one still loading, a dead one, or one with no browse mode). It is read on
NVDA's main thread from the focused object's tree interceptor (`passThrough`), as the event is built. On `scriptDone` it is the mode
the key left NVDA in; on `buffer` the mode when the buffer changed (a later change of mode sends no `buffer`); on `pong` the mode now.

**Do not take the mode from the sound.** NVDA plays `focusMode.wav` or `browseMode.wav` only when the mode differs from the last one it
*reported* (`reportPassThrough.last` in `browseMode.py`), not from the mode the document was in. A document refreshed or replaced while
NVDA is in focus mode, whose focus is an editor, is in focus mode again with no sound (A11-903). A new document is not always in browse
mode either. An answer is only as late as NVDA's queue: browser events still on their way can change the mode after a `pong`.

### `speech`

- `raw` is the `repr` of the sequence NVDA passed to `speech.speak`, taken at `pre_speech`. NVDA's `Speaking [...]` log line holds
  the sequence a few lines later, **after NVDA has added or moved language-change commands and dropped empty strings**, so the two are
  not byte-for-byte equal (0 of 5,932 were in the A11-794 hold). They are equal once both lose their language-change commands and their
  empty strings: compare the non-empty strings and the other commands, in order (`measure/compare.py`, `canonical`); then 5,932 of 5,932 were.
  A `pre_speech` that never reaches `pre_speechQueued` (speech off, beeps, on-demand) was never spoken and is not sent.
- `strings` is the sequence's non-empty strings **as queued**, at `pre_speechQueued`. Between `pre_speech` and there NVDA rewrites each
  one for its symbol level and speech dictionaries (`U.S.` is queued as `U dot S.`), so `strings` is what is heard and what NVDA Remote,
  and so guidepup, is sent. `raw` is what NVDA was asked to say. A client that compares with guidepup reads `strings`.
- `text` joins `strings` with one space.
- `commands` lists every item that is not a string, as `{ "command": "<class name>", <public fields> }`.
- `trigger` is **the cause**. Inside one of the events listed for `event` above: `{"kind":"event","name":"gainFocus"}`. Otherwise,
  from a client's key's `gesture` to its `scriptDone` (for a key pressed by hand, only while its script runs):
  `{"kind":"key","key":"tab","commandId":7}`. Otherwise `{"kind":"unknown"}`. Late
  speech is therefore never given to a key whose script has finished.
- `source` is the NVDA object it came from: `role`, `states`, `name`, `ms` (milliseconds spent reading them) and `how`. `how` says how the
  add-on found the object, so a guess never looks like a fact: `event` (the object of the event being handled), `caret` (browse mode: the
  object at the caret of the tree interceptor) or `focus` (the focus object, used for a key outside browse mode and for `unknown`).

### The buffer on `speech`

With the setting `bufferRecording`, and when the focus has a ready virtual buffer, `source` also holds `buffer`. Its times are on the clock of `t` and its offsets are NVDA's buffer offsets.

| field | meaning |
|---|---|
| `document` | The number `buffer` and `bufferChange` use. |
| `t` | When the add-on read this. |
| `changes` | Changes of this document's buffer so far. |
| `since`, `omitted` | `[t, text length]` of each change since the last speech event of this document, and how many older ones did not fit (200 are kept). |
| `offset` | The cursor. A key's speech is made where the key before it left the cursor, so this is the cursor after the previous key. |
| `around` | The different changes of the text since the last speech event of this document, after its first snapshot (below). |
| `aroundCounts` | Since the same: `repeated`, a change already kept; `unchanged`, an update that left the text the same; `omitted`, a different change past the 60 kept of one document; `unread`, the text could not be read, so the next change is compared with the text before both. |
| `changeMs` | `max` and `sum` of what the changes since the same cost on NVDA's main thread, reading the text and the surroundings included. |
| `ms` | Milliseconds spent reading this. |

With the same setting, the first speech of a client's first `downArrow` after a `control+home` also holds `source.snapshot`:
the buffer as that key found it, before it ran. `text` (`textTruncated` when over 100,000 characters), `controls` (each control field's
`role`, `name`, `level`, `landmark`, `states`; `docHandle` and `node`, which are NVDA's identifier of the node; its `tag`, `id` and `class`
where NVDA has them; and the offsets it starts `at` and `end`s at; 5,000 are kept and `controlsDropped` counts the
rest), `changes`, `offset`, `t` and `ms`. When the buffer could not be read it holds `error` and `ms` alone. When only the text to compare later changes with could not be
read, it holds `aroundError` beside the rest, and the read has no `around` records. **It holds the page's text.**

From that snapshot on, the add-on holds the document's whole text and compares it at each update: what the same start and the same end
leave is the change. Each record of `source.buffer.around` holds `t`, the `offset` where the text differs, the text `removed` and
`inserted` (cut at 2,000 characters, with `removedLength` and `insertedLength`), and the `text` and `controls` of the buffer now, from 200
characters before the change to 200 after what was put in, starting at offset `at`. The enclosing fields are among them, their offsets
clipped to that range. When the surroundings could not be read the record holds `error` in place of the last four. A change with the
same offset, old text and new text as one already kept is only counted. Two changes in one update are one record, from the first
difference to the last.

## When a step has ended

NVDA runs scripts in key order on one main-thread queue. The add-on queues a marker behind each key's script, so everything
between `gesture` and `scriptDone` is that script's doing, and a silent key ends there with no timer. **Never send a caret key
before the last one's `scriptDone`**: NVDA skips a caret move while another script waits (`cursorManager.py`).

Tab, activation, page loads and live regions speak later, from browser events. A client waits for the `event` it expects (or
`buffer` `ready` for a page), then for a `settled` with a higher `seq`. NVDA cannot say that no event will come, so a client
bounds these waits itself.

A `buffer` can read `ready` while the document is still empty: NVDA then loads it again on `documentLoadComplete`.

`idle` is the older, timed end of a step: `settleMs` (150 by default) with nothing spoken, pressed or cancelled. It does not mean the audio has
ended (`audioDone` and `index` do). The measurement harness in `measure/drive/` ends its steps on it; nothing that waits on
events needs it.

## What is near

NVDA speaks a line first and scrolls to it after (`cursorManager.py` `_caretMovementScriptHelper`, `browseMode.py` `_set_selection`),
and a change reaches its buffer later than the step that caused it ends (A11-1091). So a client that must not read a page mid-change
asks the page what changed, and asks here where its next key reads. `near` moves nothing and says nothing: it copies the caret's
`TextInfo` and never sets a selection. It reads the line the caret is on and the one after it, as NVDA's line moves find them.

| Field | Meaning |
|---|---|
| `id` | The question's. |
| `document` | The number `buffer` uses; `null` with no ready virtual buffer. |
| `rect` | `{left, top, width, height}` around the elements at both ends of the two lines, so that what stands between the lines is inside. An element with no width or no height is left out. In the physical pixels of the client area of the document's window (NVDA's `rootDocHandle`). On the last line it is that line's alone. `null`, with `reason`, when it could not be read. |
| `text` | The next line's text; `null` on the last line, and when the lines could not be read. It is given when only their place could not be. |
| `focus` | The focus object's `states` and `rect`, asked of the browser at the time of the question, so neither waits for the buffer. `rect` is relative to the same window (the focus object's own with no document), `null` when it has no place; `error` says why it could not be read. |
| `ms` | What answering took on NVDA's main thread. |
| `reason` | Only with `rect: null`. |
| `wholeDocument` | Only when `true`: `rect` is the whole document's. |

The lines' places are those of the elements NVDA's buffer holds at those offsets, so an element that holds more than the line
(a paragraph of several lines, a `main`) gives its whole box. Text that stands directly in the page's body is held by the
document itself: `rect` is then the whole document's, and the answer says `wholeDocument: true`. A client that waits on it waits
for a change anywhere on the page, which errs to the safe side.

## Settings

A JSON file, `settings.json`, in the add-on's folder. A missing file or a value of the wrong type means the default.

| key | default | meaning |
|---|---|---|
| `port` | `6850` | The loopback port. |
| `commands` | `false` | The socket accepts keys. Off when guidepup is also pressing keys. A key sent while this is off is answered with an `error` event. |
| `record` | `false` | Also write every line to `recordPath`, appending, with the `hello` first. |
| `recordPath` | `stream.jsonl` | Relative to the add-on's folder. |
| `settleMs` | `150` | The quiet window of `idle`. |
| `bufferLimit` | `5000` | Events held for the sender; beyond it the oldest are dropped and counted. |
| `heartbeatMs` | `1000` | The longest the sender stays silent. |
| `treeRecording` | `false` | Record the tree NVDA had: `source.tree` and `source.focus` (above). Off, none of it runs. |
| `bufferRecording` | `false` | Record the buffer: `source.buffer` with its changes, `source.snapshot` (above), and the `ms` of `bufferChange`. Off, none of it runs, and `bufferChange` is still sent. A snapshot of 400 fields took 62 to 77 ms of NVDA's main thread on one large page; with 5,000 and the text held for comparison it costs more, and `ms` says how much. |
| `token` | empty | The session's secret, the client's first line. While it is empty no client is let in. |

## The tree NVDA had

With the setting `treeRecording` (A11-1139), and only then, `source` also holds `tree`, and on some speech `focus`. Both **hold the
page's text**. Every read and every packing runs on NVDA's main thread, and `ms` says what each cost.

`tree` is the focused virtual buffer twice: `before`, as the last key's script found it, and `now`, as this speech found it.

| field of `before` and `now` | meaning |
|---|---|
| `buffer` | The number of the markup, sent in `buffers` once. `null` when a bound left it out. |
| `cut` | Only with `buffer: null`: the bound that left it out, `documentFull` or `sessionFull`. |
| `document`, `changes` | The document's number, as on `buffer`, and the changes its buffer has had. |
| `t`, `offset` | When it was read, and the cursor's offset. |
| `docHandle`, `rootID` | NVDA's identifier of the document's root. |
| `key` | On `before`: the `seq` of the key's `gesture`. |
| `ms`, `error` | What reading it took; `error` in place of the rest when it could not be read. |

`before` is `null` with no ready buffer, and after a key NVDA runs no script for. `now` is `null` with no ready buffer.

The markup is read again only when the document's count of changes, the buffer's handle or its length differ from the last read's,
or when a client has joined since. NVDA counts a change after its buffer has it, so a change that leaves the length the same can
be read under the number of the text before it, until NVDA has counted it. A markup lost with a `dropped` event is not sent again.
With the setting on, a client has 5 s to take an event before it is dropped, rather than 0.5 s.
`buffers` holds each markup read since the last speech event, so a silent key's travels with the next speech: `number`, `document`,
`packed` (the markup `VBuf_getTextInRange` gives for the whole buffer, as UTF-8, zlib then base64), `bytes` before packing,
`readMs` and `packMs`. 512 buffers of one document and 24 MB of packed text a session are kept; `cut` counts what that left out
since the last speech event (`documentFull`, `sessionFull`), and a state whose `buffer` is `null` for that reason says which in
its own `cut`. `readsCut` counts the reads left out of the `read` events since then.

`focus` comes with the speech of a focus event (`gainFocus`, `focusEntered`) and of NVDA+Tab. `objects` is the focus object, then
each ancestor up to the outermost document (a frame's document is inside it), with what the browser answers now, raw: `msaaRole`,
`msaaStates`, `ia2Role`, `ia2States`, `name`, `value`, `description`, `shortcut`, `attributes`, `uniqueID`, `location` (on the
screen), `relations` (every relation the object has, such as `labelledBy`, with the unique ID of its first 10 targets) and `text`
(its first 10,000 characters, `length`, `caret`, `selections`). A question the browser cannot answer is said under `errors`. No
object is started past 300 ms, and `omitted` counts the rest.

## The order of events

With the setting `treeRecording`, and only then, the stream holds what is needed to put keys, reads, changes and words in the order
they happened. Every event has its number (`seq`) on one clock (`t`), and `gesture`, `rawKey`, `event`, `bufferChange`, `read` and
`speech` carry `mode` (above). `hello.eventOrder` says all of it is on: without it a missing event says nothing.

- **Keys.** `rawKey` is each key down and up that NVDA's keyboard hook sees, with `injected: true` for one software made, NVDA's
  own included. **A key a client sends runs through `emulateGesture` and may never reach that hook:** its down is then the
  `gesture`, and it has no up. Nothing is made up. The hook runs on a thread of its own, so its `mode` is the one last read on NVDA's
  main thread, as is that of a `gesture` pressed by hand and of a `read`. The keys a page got are the page's to say; `hello.wallClock`
  pairs the clocks.
- **Reads.** `read` is NVDA's reading of a virtual buffer: `kind` `text` or `fields` for a range, `search` for one step of a search
  for an element. `document` is the number `buffer` uses (`null` for one the focus has never been in) and `changes` its count of
  changes. `start` and `end` are NVDA's buffer offsets. A search's cover where it began and what it found, in either direction,
  with `start: null` from the top and `end: null` where it found nothing. Reads of one kind, document, count of changes and mode
  with no other event between them are one: `t` is when the first began, the offsets cover them all, `ms` is their sum and
  `count` says how many. A run of them ends too once the stream has had nothing to send for `heartbeatMs`. A read is numbered
  when it has ended, so an event of another thread during it (a `rawKey`) has a lower `seq` and a later `t`. A read NVDA makes
  inside another (a table cell's headers) is part of that one, and the add-on's own reads are not here. 20,000 of these events a
  session are kept; `source.tree.readsCut` counts the reads left out.
- **Changes.** With `treeRecording` each update of a buffer is its own `bufferChange`, sent at once, not held for 20 ms.
- **Words and focus.** `speech` is when NVDA queued the words. An `event` is sent after NVDA has run it, so the speech it caused,
  and the reads made for it, come before it.

## Messages from the client

After `auth`, one line each. `{"type":"ping","id":1}` is always taken and answered with `pong` from NVDA's main thread; keys, `focus` and
`near` are taken only when `commands` is on:

```json
{"type":"key","key":"NVDA+downArrow","id":7}
{"type":"key","key":"tab","id":8,"settleMs":250}
{"type":"focus","id":9}
{"type":"near","id":10}
```

`focus` asks the add-on to take the focus again, as NVDA does at its own start. Its `id` is a whole number; without one it is an
`error` event. No key is pressed and the page is not touched. It is
answered with a `focusRetaken` carrying the question's `id`, whether or not an object was found. The events the `gainFocus` causes
follow that answer. An older build (no `focusCommand` in `hello`) answers with an `error` event, `unknown command`.

`near` asks what is near the next line. Its `id` is a whole number; without one it is an `error` event. It is answered with a
`near` event carrying that `id` (see [What is near](#what-is-near)). An older build (no `nearLine` in `hello`) answers with an
`error` event.

`settleMs` is optional. When present it is the quiet window of this key's step only, and the `idle` that ends the step reports it in its own `settleMs`; without it the setting applies. A value that is not a whole number from 0 to 5000 (a string, a decimal, a boolean, a negative number) is an `error` event carrying the key's `id`, and the key is not pressed.

`key` is a name `KeyboardInputGesture.fromName` accepts. The add-on queues the key on NVDA's main thread and emulates it with
`inputCore.manager.emulateGesture`; the `gesture` event that follows carries `commandId: 7`, and so do the `scriptDone` and the `idle` of that step.
No Control press comes first: NVDA cancels speech on a key by itself. A line that is not JSON, or a message of another type, is an `error` event.

A key that reaches the page carries its physical key, as a keyboard's does (A11-1130). NVDA makes a key named by text with scan code 0,
and the page then reads an empty `KeyboardEvent.code`. The add-on gives the key, and each modifier `send` presses with it, the scan code
Windows has for it in the layout in use (`MapVirtualKeyEx`); the extended flag is the one NVDA's key name gives. This holds too when a
script passes the key on. Limit: NVDA's names for the Windows and Applications keys carry no extended flag, so those keys may still give
the page another `code` than a keyboard's. PrintScreen and Pause are unchecked.

## The client's side

`SpeechStreamClient` (`client/`): `connect({ token })`, `pressScript(key)` (ends at `scriptDone`), `waitForNvdaEvent(names, { afterSeq })`,
`waitForBuffer`, `waitForSettled`, `waitForIndex`, `waitFor(match, { afterSeq })`, `askForFocus()`, `askNear()`, `ping()` and `close()`. A wait looks back over
the events already received, so one that arrived before the wait began is not missed, and only events past `afterSeq` count.
The timed calls remain: `press(key, { settleMs })`, `perform(chords)`, `phraseLog(step)` and `waitUntilIdle()`. Two lower calls
exist for tests that must act while a step is running: `sendKey(key, { settleMs })` sends at once and returns the command id (no
queue, no step), and `onEvent(listener)` hears every event, heartbeats included.

`press` and `pressScript` calls run one at a time. A `press` ends at the first `idle` whose `after` is at or past the step's own
`gesture`, so a key pressed by hand meanwhile does not leave it waiting; a `dropped` event rejects the step or wait in progress,
because its record is no longer whole. It splits the stream on newlines, so two messages in one chunk or one over two chunks are
both read. A closed socket, a half-open one (nothing for `heartbeatTimeoutMs`), a malformed line, a refused token and a step that
never ends are all errors, never a hang.
