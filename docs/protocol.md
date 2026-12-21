# The stream's protocol (version 1)

The add-on listens on `127.0.0.1` only, port 6850 by default (`port` in its settings; guidepup holds 6837). Every message is
one JSON object on one line, ending in `\n`. A client is registered when it has its `hello`: events before that are not its own.
`test/fixtures/session.jsonl` holds one hand-written line of every type; the Python tests and the Node tests both read it.

## Fields every event has

| field | meaning |
|---|---|
| `v` | The protocol version, `1`. A client refuses any other. |
| `seq` | Counts up by one for every event the add-on builds. A gap means events were lost: a `dropped` event says how many. |
| `t` | The add-on's `time.perf_counter()` in milliseconds. Only differences within one session mean anything; `hello.wallClock` pairs one `t` with the wall clock. |
| `type` | One of the types below. |

## Events

| type | fields | when |
|---|---|---|
| `hello` | `nvda`, `wallClock`, `commands`, `settleMs` | First line of every connection and of the record file. |
| `gesture` | `key`, `isModifier`, `commandId` | NVDA is about to run a key (`inputCore.decide_executeGesture`). `commandId` is the client's id, or `null` for a key pressed by hand. |
| `speech` | `raw`, `text`, `commands`, `priority`, `trigger`, `source` | A sequence was queued for the synthesiser (`pre_speechQueued`). |
| `cancel` | none | NVDA cancelled speech (`speechCanceled`). |
| `settled` | `after` | NVDA's event queue is empty and no events are pending. `after` is the `seq` of the last `gesture`. |
| `idle` | `after`, `commandId`, `settleMs` | `settled`, then `settleMs` milliseconds with no new gesture, speech or cancel. Sent once per step, silent steps included. |
| `audioDone` | none | The synthesiser finished playing (`synthDoneSpeaking`). Often long after `idle`. |
| `dropped` | `count`, `fromSeq`, `toSeq` | The sender's buffer was full and the oldest events were lost. Its own `seq` is `toSeq`, a number the lost events no longer use. |
| `heartbeat` | none | Nothing else was sent for `heartbeatMs`. The client treats a longer silence as a half-open socket. |
| `error` | `where`, `message`, `commandId` | A handler in the add-on failed (speech is never affected), or a command was refused. |

### `speech`

- `raw` is the `repr` of the sequence NVDA passed to `speech.speak`, taken at `pre_speech`. NVDA's `Speaking [...]` log line holds
  the sequence a few lines later, **after NVDA has added or moved language-change commands and dropped empty strings**, so the two are
  not byte-for-byte equal (0 of 5,932 were in the A11-794 hold). They are equal once both lose their language-change commands and their
  empty strings: compare the non-empty strings and the other commands, in order (`measure/compare.py`, `canonical`); then 5,932 of 5,932 were.
  A `pre_speech` that never reaches `pre_speechQueued` (speech off, beeps, on-demand) was never spoken and is not sent.
- `text` joins the strings of the sequence with one space.
- `commands` lists every item that is not a string, as `{ "command": "<class name>", <public fields> }`.
- `trigger` is what NVDA was doing: `{"kind":"event","name":"gainFocus"}` (also `focusEntered`, `liveRegionChange`, `alert`,
  `nameChange`, `stateChange`), `{"kind":"key","key":"tab","commandId":7}`, or `{"kind":"unknown"}`.
- `source` is the NVDA object it came from: `role`, `states`, `name`, `ms` (milliseconds spent reading them) and `how`. `how` says how the
  add-on found the object, so a guess never looks like a fact: `event` (the object of the event being handled), `caret` (browse mode: the
  object at the caret of the tree interceptor) or `focus` (the focus object, used for a key outside browse mode and for `unknown`).

## What `idle` means

`idle` means NVDA has nothing left to say, **not** that the audio has ended: the boxes use a synthesiser that plays real audio, and
`audioDone` comes when it stops. NVDA's browser sends its focus event after Tab has returned, so `settled` alone is too early; `idle` waits
`settleMs` (150 by default) after the last activity. Every event it rests on is recorded with its `t`, so another window can be tried offline.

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

## Messages from the client

Only when `commands` is on. One line each:

```json
{"type":"key","key":"NVDA+downArrow","id":7}
{"type":"key","key":"tab","id":8,"settleMs":250}
```

`settleMs` is optional. When present it is the quiet window of this key's step only, and the `idle` that ends the step reports it in its own `settleMs`; without it the setting applies, as before. A value that is not a whole number from 0 to 5000 (a string, a decimal, a boolean, a negative number) is an `error` event carrying the key's `id`, and the key is not pressed. It adds an optional field to a message the add-on reads, so the protocol stays at version 1: a client that never sends it behaves as before, and an add-on that predates it ignores it.

`key` is a name `KeyboardInputGesture.fromName` accepts. The add-on queues the key on NVDA's main thread and emulates it with
`inputCore.manager.emulateGesture`; the `gesture` event that follows carries `commandId: 7`, and so does the `idle` that ends the step.
No Control press comes first: NVDA cancels speech on a key by itself. A line that is not JSON, or a command of another type, is an `error` event.

## The client's side

A key's trigger (`{"kind":"key"}`) lasts from its `gesture` to the `idle` that ends the step, because NVDA runs a key's script after the gesture's decider has returned.

`SpeechStreamClient` (`client/`): `connect`, `press(key, { settleMs })`, `perform(chords)`, `phraseLog(step)`, `waitUntilIdle()` and `close()`. Two lower calls exist for tests that must act while a step is running: `sendKey(key, { settleMs })` sends at once and returns the command id (no queue, no step), and `onEvent(listener)` hears every event, heartbeats included.
`press` calls run one at a time. A step ends at the first `idle` whose `after` is at or past the step's own `gesture`, so a key pressed by hand meanwhile does not leave it waiting; a `dropped` event rejects the step in progress, because its record is no longer whole. It splits the stream on newlines, so two messages in one chunk or one over two chunks are both read. A closed socket, a half-open one
(nothing for `heartbeatTimeoutMs`), a malformed line and a step that never reaches `idle` are all errors, never a hang.
