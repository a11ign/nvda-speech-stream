"""NVDA global plugin: streams every speech sequence as JSON lines. A spike (A11-794); see docs/protocol.md.

This is the only file that imports NVDA. It feeds `stream.py`, and every handler catches its own errors: the add-on must
never break speech. Tested against NVDA 2026.1.1; the names it uses from NVDA are listed in NVDA_NAMES and checked
against NVDA's source by `addon/test_nvda_names.py`.
"""

import os
import threading
import time

import globalPluginHandler

from . import stream

# Every NVDA module attribute this file reads. A test checks each against NVDA's source at the tag below.
NVDA_TAG = "release-2026.1.1"
NVDA_NAMES = {
    "speech/extensions.py": ["pre_speech", "pre_speechQueued", "speechCanceled"],
    "inputCore.py": ["decide_executeGesture", "manager", "emulateGesture"],
    "synthDriverHandler.py": ["synthDoneSpeaking"],
    "eventHandler.py": ["isPendingEvents"],
    "queueHandler.py": ["eventQueue", "isPendingItems", "queueFunction"],
    "api.py": ["getFocusObject", "getCaretObject"],
    "keyboardHandler.py": ["KeyboardInputGesture", "fromName"],
    "globalPluginHandler.py": ["GlobalPlugin"],
    "versionInfo.py": ["version"],
}
EVENTS = ("gainFocus", "focusEntered", "liveRegionChange", "alert", "nameChange", "stateChange")
POLL_SECONDS = 0.01


def describe(obj, how):
    """The role, states and name of an NVDA object, how it was found, and the milliseconds reading them took."""
    started = time.perf_counter()
    info = {"how": how, "role": None, "states": [], "name": None}
    try:
        info["role"] = getattr(obj.role, "name", str(obj.role))
        info["states"] = sorted(getattr(state, "name", str(state)) for state in obj.states)
        info["name"] = obj.name
    except Exception as error:  # an object that dies mid-read must not break speech
        info["error"] = repr(error)
    info["ms"] = round((time.perf_counter() - started) * 1000.0, 3)
    return info


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        import versionInfo

        folder = os.path.dirname(os.path.abspath(__file__))
        settings = stream.load_settings(os.path.join(folder, "settings.json"))
        self._streamer = stream.Streamer(settings, nvda_version=getattr(versionInfo, "version", ""), record_path=os.path.join(folder, settings["recordPath"]))
        self._streamer.on_command = self._queue_command
        self._tracker = stream.IdleTracker(self._streamer, self._busy, on_idle=self._end_key)
        self._pending_raw = None
        self._contexts = []
        self._key = None
        self._command_id = None
        self._command_settle = None
        self._stopped = threading.Event()
        self._hooks = []
        self._streamer.start()
        self._register()  # last: nothing is hooked into NVDA unless everything before it worked
        threading.Thread(target=self._poll, name="nvdaSpeechStreamIdle", daemon=True).start()

    # --- wiring -------------------------------------------------------------------------------------------------

    def _register(self):
        import inputCore
        import synthDriverHandler
        from speech import extensions

        for point, handler in (
            (extensions.pre_speech, self._on_pre_speech),
            (extensions.pre_speechQueued, self._on_queued),
            (extensions.speechCanceled, self._on_canceled),
            (inputCore.decide_executeGesture, self._on_gesture),
            (synthDriverHandler.synthDoneSpeaking, self._on_audio_done),
        ):
            point.register(handler)
            self._hooks.append((point, handler))

    def terminate(self):
        self._stopped.set()
        for point, handler in self._hooks:
            try:
                point.unregister(handler)
            except Exception:
                pass
        self._streamer.stop()
        super().terminate()

    def _guard(self, where, func, *args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as error:
            try:
                self._streamer.emit("error", where=where, message=repr(error), commandId=self._command_id)
            except Exception:
                pass
            return None

    def _busy(self):
        import eventHandler
        import queueHandler

        return bool(eventHandler.isPendingEvents()) or bool(queueHandler.isPendingItems(queueHandler.eventQueue))

    def _poll(self):
        while not self._stopped.wait(POLL_SECONDS):
            self._guard("idle", self._tracker.poll)

    # --- what NVDA tells us -------------------------------------------------------------------------------------

    def _on_pre_speech(self, speechSequence=None, **_):
        self._guard("pre_speech", self._store_raw, speechSequence)

    def _store_raw(self, sequence):
        self._pending_raw = stream.serialise_sequence(sequence)[0]

    def _on_queued(self, speechSequence=None, priority=None, **_):
        self._guard("pre_speechQueued", self._send_speech, speechSequence, priority)

    def _send_speech(self, sequence, priority):
        raw, self._pending_raw = self._pending_raw, None
        _, text, commands = stream.serialise_sequence(sequence)
        trigger, source = self._resolve()
        self._tracker.note("speech")  # first: a poll between the two must not send an idle that this speech then re-arms
        event = self._streamer.emit("speech", raw=raw, text=text, commands=commands, priority=getattr(priority, "name", str(priority)), trigger=trigger, source=source)

    def _on_canceled(self, **_):
        self._guard("speechCanceled", self._send_cancel)

    def _send_cancel(self):
        self._tracker.note("cancel")
        self._streamer.emit("cancel")

    def _on_audio_done(self, **_):
        self._guard("synthDoneSpeaking", self._streamer.emit, "audioDone")

    def _on_gesture(self, gesture=None, **_):
        self._guard("decide_executeGesture", self._send_gesture, gesture)
        return True  # a Decider: True lets the gesture run, and this one never blocks

    def _send_gesture(self, gesture):
        command_id, self._command_id = self._command_id, None
        settle_ms, self._command_settle = self._command_settle, None
        identifiers = list(getattr(gesture, "identifiers", []) or [])
        key = identifiers[-1].split(":", 1)[-1] if identifiers else getattr(gesture, "displayName", "")
        event = self._streamer.emit("gesture", key=key, isModifier=bool(getattr(gesture, "isModifier", False)), commandId=command_id)
        self._key = {"kind": "key", "key": key, "commandId": command_id}
        self._tracker.note("gesture", event["seq"], command_id, settle_ms)

    def _end_key(self):
        """The key's context lasts until the step is idle: NVDA queues the key's script after the decider, so ending it sooner would miss the script's speech."""
        self._key = None

    # --- trigger and source -------------------------------------------------------------------------------------

    def _resolve(self):
        """What caused this speech, and which object it came from, labelled with how that object was found."""
        import api

        if self._contexts:
            name, obj = self._contexts[-1]
            return {"kind": "event", "name": name}, describe(obj, "event")
        if self._key is not None:
            caret = api.getCaretObject()
            how = "caret" if caret is not api.getFocusObject() else "focus"
            return dict(self._key), describe(getattr(caret, "currentNVDAObject", caret), how)
        return {"kind": "unknown"}, describe(api.getFocusObject(), "focus")

    def _run_event(self, name, obj, nextHandler):
        self._contexts.append((name, obj))
        try:
            nextHandler()
        finally:
            self._contexts.pop()

    # --- keys from a client (only when settings.json turns `commands` on) ----------------------------------------

    def _queue_command(self, message):
        import queueHandler

        queueHandler.queueFunction(queueHandler.eventQueue, self._guard, "command", self._press, message)

    def _press(self, message):
        import inputCore
        import keyboardHandler

        self._command_id = message.get("id")  # the gesture's decider takes it, and so its window
        self._command_settle = message.get("settleMs")
        try:
            if message.get("type") != "key" or not isinstance(message.get("key"), str):
                raise ValueError("unknown command " + repr(message))
            inputCore.manager.emulateGesture(keyboardHandler.KeyboardInputGesture.fromName(message["key"]))
        except Exception as error:
            self._streamer.emit("error", where="command", message=repr(error), commandId=message.get("id"))
        finally:
            self._command_id = None  # a key that never ran must not mark the next, hand-pressed one
            self._command_settle = None


def _event_handler(name):
    def handler(self, obj, nextHandler, *args, **kwargs):
        self._run_event(name, obj, nextHandler)

    handler.__name__ = "event_" + name
    return handler


for _name in EVENTS:
    setattr(GlobalPlugin, "event_" + _name, _event_handler(_name))
