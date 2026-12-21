"""A throwaway NVDA global plugin for A11-800 (angles 2 and 3). NOT the speech stream add-on.

A driver (`drive.mjs`) writes `cmd-<n>.json` into `%TEMP%\\bufferprobe`; this plugin answers each with `out-<n>.json`:

  buffer      read the focused document's browse-mode buffer in one call, and the speech NVDA WOULD produce for each line
              (`speech.getTextInfoSpeech` with its own `SpeakTextInfoState`, so NVDA's memory of what it last said is untouched)
  walk-start  begin recording what NVDA says (`speech.extensions.pre_speech`), for the key-by-key walk the driver then makes
  walk-stop   stop, and return what was recorded
  state       the focus object, the mode and the caret, nothing else

Every read runs on NVDA's main thread (`queueHandler.queueFunction`), and its time is measured there. Nothing is sent over a network.
"""

import json
import os
import tempfile
import threading
import time
import traceback

import globalPluginHandler

from . import probe_core

FOLDER = os.path.join(tempfile.gettempdir(), "bufferprobe")
POLL_SECONDS = 0.05
MAX_LINES = 5000


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        os.makedirs(FOLDER, exist_ok=True)
        self._stopped = threading.Event()
        self._walk = None
        self._hooked = False
        threading.Thread(target=self._poll, name="bufferProbePoll", daemon=True).start()

    def terminate(self):
        self._stopped.set()
        self._unhook()
        super().terminate()

    # --- the driver's commands ----------------------------------------------------------------------------------

    def _poll(self):
        while not self._stopped.wait(POLL_SECONDS):
            for name in sorted(os.listdir(FOLDER)):
                if not (name.startswith("cmd-") and name.endswith(".json")):
                    continue
                path = os.path.join(FOLDER, name)
                try:
                    with open(path, encoding="utf-8") as handle:
                        command = json.load(handle)
                    os.remove(path)
                except (OSError, ValueError):
                    continue
                number = name[len("cmd-"):-len(".json")]
                self._queue(number, command, time.perf_counter())

    def _queue(self, number, command, queued_at):
        import queueHandler

        queueHandler.queueFunction(queueHandler.eventQueue, self._run, number, command, queued_at)

    def _run(self, number, command, queued_at):
        started = time.perf_counter()
        try:
            handler = {"buffer": self._read_buffer, "walk-start": self._walk_start, "walk-stop": self._walk_stop, "state": self._state}[command.get("cmd")]
            result = handler()
            result["ok"] = True
        except Exception:
            result = {"ok": False, "error": traceback.format_exc()[-1500:]}
        result["mainThreadQueueMs"] = round((started - queued_at) * 1000.0, 2)
        result["mainThreadRunMs"] = round((time.perf_counter() - started) * 1000.0, 2)
        temporary = os.path.join(FOLDER, "out-%s.tmp" % number)
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(result, handle)
        os.replace(temporary, os.path.join(FOLDER, "out-%s.json" % number))

    # --- what it reads --------------------------------------------------------------------------------------------

    def _document(self):
        import api

        focus = api.getFocusObject()
        return focus, getattr(focus, "treeInterceptor", None)

    def _state(self):
        import textInfos

        focus, tree = self._document()
        state = {"focusRole": str(getattr(focus.role, "name", focus.role)), "focusName": focus.name, "hasBrowseDocument": tree is not None}
        if tree is not None:
            state["passThrough"] = bool(getattr(tree, "passThrough", False))
            caret = tree.makeTextInfo(textInfos.POSITION_CARET)
            state["caretOffset"] = getattr(caret, "_startOffset", None)
        return state

    def _read_buffer(self):
        import controlTypes
        import speech
        import textInfos

        state = self._state()
        focus, tree = self._document()
        if tree is None:
            state["lines"] = []
            return state
        timings = {}

        began = time.perf_counter()
        whole = tree.makeTextInfo(textInfos.POSITION_ALL)
        items = whole.getTextWithFields()
        timings["wholeBufferFieldsMs"] = round((time.perf_counter() - began) * 1000.0, 2)
        state["fields"] = probe_core.summarise_fields(items)
        state["bufferChars"] = sum(len(item) for item in items if isinstance(item, str))

        began = time.perf_counter()
        speech_state = speech.SpeakTextInfoState(tree.rootNVDAObject)
        walker = tree.makeTextInfo(textInfos.POSITION_FIRST)
        lines = []
        while len(lines) < MAX_LINES:
            line = walker.copy()
            line.expand(textInfos.UNIT_LINE)
            sequences = list(speech.getTextInfoSpeech(line, unit=textInfos.UNIT_LINE, reason=controlTypes.OutputReason.CARET, useCache=speech_state))
            lines.append([probe_core.sequence_repr(sequence) for sequence in sequences])
            walker.collapse()
            if not walker.move(textInfos.UNIT_LINE, 1):
                break
        timings["speechForAllLinesMs"] = round((time.perf_counter() - began) * 1000.0, 2)
        state["lines"] = lines
        state["timings"] = timings
        return state

    # --- the walk -------------------------------------------------------------------------------------------------

    def _hook(self):
        from speech import extensions

        extensions.pre_speech.register(self._on_speech)
        self._hooked = True

    def _unhook(self):
        if not self._hooked:
            return
        from speech import extensions

        try:
            extensions.pre_speech.unregister(self._on_speech)
        except Exception:
            pass
        self._hooked = False

    def _on_speech(self, speechSequence=None, **_):
        walk = self._walk
        if walk is not None and speechSequence is not None and len(walk) < MAX_LINES:
            try:
                walk.append(probe_core.sequence_repr(speechSequence))
            except Exception:
                pass

    def _walk_start(self):
        self._walk = []
        if not self._hooked:
            self._hook()
        return {}

    def _walk_stop(self):
        walk, self._walk = self._walk or [], None
        return {"utterances": walk}
