"""The NVDA glue, against stand-in NVDA modules: triggers, sources, cancel, silent steps, a handler that throws, commands."""

import importlib
import sys
import tempfile
import time
import unittest
from pathlib import Path

from nvda_stubs import Nvda, Obj

sys.path.insert(0, str(Path(__file__).resolve().parent / "globalPlugins"))


class PluginCase(unittest.TestCase):
    settings = "{}"

    def setUp(self):
        self.nvda = Nvda()
        self.nvda.install()
        self.addCleanup(self.nvda.uninstall)
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.module = importlib.import_module("nvdaSpeechStream")
        self.module.__dict__["__file__"] = str(Path(self.folder.name) / "__init__.py")
        Path(self.folder.name, "settings.json").write_text(self.settings.replace("PORT", "0"), encoding="utf-8")
        self.plugin = self.module.GlobalPlugin()
        self.addCleanup(self.plugin.terminate)
        self.seen = []
        emit = self.plugin._streamer.emit  # the sender thread drains the queue, so the tests record what was emitted
        self.plugin._streamer.emit = lambda *args, **kwargs: self.seen.append(emit(*args, **kwargs)) or self.seen[-1]
        self.extensions = self.nvda.modules["speech.extensions"]
        self.input_core = self.nvda.modules["inputCore"]

    def queued(self, kind=None):
        events = list(self.seen)
        return [e for e in events if kind is None or e["type"] == kind]

    def say(self, *sequence, priority=None):
        self.extensions.pre_speech.notify(speechSequence=list(sequence), symbolLevel=None, priority=priority)
        self.extensions.pre_speechQueued.notify(speechSequence=list(sequence), priority=priority)


class Speech(PluginCase):
    def test_speech_inside_a_focus_event_names_the_event_and_its_object(self):
        link = Obj("Home", "LINK", ("FOCUSABLE", "FOCUSED"))
        self.plugin.event_gainFocus(link, lambda: self.say("navigation landmark", "Home"))
        (event,) = self.queued("speech")
        self.assertEqual(event["trigger"], {"kind": "event", "name": "gainFocus"})
        self.assertEqual({k: event["source"][k] for k in ("how", "role", "states", "name")}, {"how": "event", "role": "LINK", "states": ["FOCUSABLE", "FOCUSED"], "name": "Home"})
        self.assertIsInstance(event["source"]["ms"], float)
        self.assertEqual((event["raw"], event["text"]), (repr(["navigation landmark", "Home"]), "navigation landmark Home"))

    def test_speech_inside_a_key_names_the_key_and_the_caret_object_in_browse_mode(self):
        browse = type("Browse", (), {"currentNVDAObject": Obj("Heading one", "HEADING")})()
        self.nvda.caret = browse
        self.input_core.decide_executeGesture.decide(gesture=type("G", (), {"identifiers": ["kb:h"], "isModifier": False})())
        self.say("Heading one", "heading level 1")
        (event,) = self.queued("speech")
        self.assertEqual((event["trigger"]["kind"], event["trigger"]["key"]), ("key", "h"))
        self.assertEqual((event["source"]["how"], event["source"]["name"]), ("caret", "Heading one"))

    def test_speech_inside_a_key_outside_browse_mode_has_the_focus_as_source(self):
        self.input_core.decide_executeGesture.decide(gesture=type("G", (), {"identifiers": ["kb:tab"], "isModifier": False})())
        self.say("Home")
        self.assertEqual(self.queued("speech")[0]["source"]["how"], "focus")

    def test_speech_with_no_trigger_is_unknown_and_never_looks_like_a_fact(self):
        self.say("Clock")
        (event,) = self.queued("speech")
        self.assertEqual(event["trigger"], {"kind": "unknown"})
        self.assertEqual(event["source"]["how"], "focus")

    def test_a_script_queued_after_the_key_still_speaks_under_that_key_and_the_context_ends_at_idle(self):
        self.input_core.decide_executeGesture.decide(gesture=type("G", (), {"identifiers": ["kb:tab"], "isModifier": False})())
        self.nvda.run_queue()  # NVDA's own queue runs before the script it queued after the decider: the key must still be the trigger
        self.say("from the script")
        deadline = time.time() + 3
        while time.time() < deadline and not self.queued("idle"):
            time.sleep(0.01)
        self.say("Later")
        first, later = self.queued("speech")
        self.assertEqual(first["trigger"]["key"], "tab")
        self.assertEqual(later["trigger"], {"kind": "unknown"})

    def test_a_pre_speech_that_never_queued_is_not_sent_and_does_not_leak_into_the_next(self):
        self.extensions.pre_speech.notify(speechSequence=["muted"], symbolLevel=None, priority=None)
        self.say("spoken")
        events = self.queued("speech")
        self.assertEqual([e["raw"] for e in events], [repr(["spoken"])])

    def test_a_cancel_is_an_event(self):
        self.extensions.speechCanceled.notify()
        self.assertEqual(len(self.queued("cancel")), 1)

    def test_audio_done_is_its_own_event(self):
        self.nvda.modules["synthDriverHandler"].synthDoneSpeaking.notify()
        self.assertEqual(len(self.queued("audioDone")), 1)


class Gestures(PluginCase):
    def test_a_gesture_is_an_event_and_its_decider_always_lets_the_key_through(self):
        gesture = type("G", (), {"identifiers": ["kb(desktop):NVDA+downArrow"], "isModifier": False})()
        self.assertTrue(self.input_core.decide_executeGesture.decide(gesture=gesture))
        (event,) = self.queued("gesture")
        self.assertEqual((event["key"], event["isModifier"], event["commandId"]), ("NVDA+downArrow", False, None))

    def test_a_modifier_is_marked_as_one(self):
        self.input_core.decide_executeGesture.decide(gesture=type("G", (), {"identifiers": ["kb:control"], "isModifier": True})())
        self.assertTrue(self.queued("gesture")[0]["isModifier"])


class Errors(PluginCase):
    def test_a_handler_that_throws_is_an_error_event_and_the_key_still_runs(self):
        broken = type("G", (), {"isModifier": False, "identifiers": property(lambda self: 1 / 0)})()
        self.assertTrue(self.input_core.decide_executeGesture.decide(gesture=broken))
        (error,) = self.queued("error")
        self.assertEqual(error["where"], "decide_executeGesture")
        self.assertIn("ZeroDivisionError", error["message"])

    def test_an_object_that_dies_while_read_still_sends_the_speech(self):
        class Dying:
            role = property(lambda self: 1 / 0)

        self.plugin.event_gainFocus(Dying(), lambda: self.say("still spoken"))
        (event,) = self.queued("speech")
        self.assertIn("ZeroDivisionError", event["source"]["error"])

    def test_the_next_handler_runs_even_when_the_context_cannot_be_read(self):
        ran = []
        self.plugin.event_alert(None, lambda: ran.append(True))
        self.assertEqual(ran, [True])
        self.assertEqual(self.plugin._contexts, [])

    def test_an_exception_from_nvdas_own_handler_is_not_swallowed(self):
        def boom():
            raise RuntimeError("NVDA's own")

        with self.assertRaises(RuntimeError):
            self.plugin.event_gainFocus(Obj("x"), boom)
        self.assertEqual(self.plugin._contexts, [])


class Registration(PluginCase):
    def test_every_event_the_plan_lists_has_a_handler(self):
        for name in ("gainFocus", "focusEntered", "liveRegionChange", "alert", "nameChange", "stateChange"):
            self.assertTrue(callable(getattr(self.plugin, "event_" + name)), name)

    def test_terminate_takes_every_hook_out_of_nvda(self):
        self.plugin.terminate()
        self.assertEqual(self.extensions.pre_speech.handlers, [])
        self.assertEqual(self.extensions.pre_speechQueued.handlers, [])
        self.assertEqual(self.input_core.decide_executeGesture.handlers, [])


class Idle(PluginCase):
    def test_a_silent_key_ends_in_settled_then_idle_after_the_window(self):
        self.input_core.decide_executeGesture.decide(gesture=type("G", (), {"identifiers": ["kb:f13"], "isModifier": False})())
        self.nvda.run_queue()  # NVDA's main loop pumps the queue the add-on used to end the key's context
        deadline = time.time() + 3
        while time.time() < deadline and not self.queued("idle"):
            time.sleep(0.01)
        self.assertEqual([e["type"] for e in self.queued() if e["type"] in ("gesture", "settled", "idle")][:3], ["gesture", "settled", "idle"])

    def test_nothing_is_idle_while_nvda_still_has_events_queued(self):
        self.nvda.pending_events = True
        self.input_core.decide_executeGesture.decide(gesture=type("G", (), {"identifiers": ["kb:f13"], "isModifier": False})())
        time.sleep(0.4)
        self.assertEqual(self.queued("idle"), [])


class Commands(PluginCase):
    settings = '{"commands": true}'

    def test_a_key_command_is_queued_on_nvdas_thread_and_emulated_with_its_id(self):
        self.plugin._streamer.on_command({"type": "key", "key": "tab", "id": 41})
        self.assertEqual(self.nvda.emulated, [])  # not run on the socket's thread
        self.nvda.run_queue()
        self.assertEqual([g.displayName for g in self.nvda.emulated], ["tab"])
        (event,) = self.queued("gesture")
        self.assertEqual(event["commandId"], 41)

    def test_a_key_command_carries_its_window_to_the_idle_of_its_step_only(self):
        self.plugin._streamer.on_command({"type": "key", "key": "tab", "id": 5, "settleMs": 40})
        self.nvda.run_queue()
        deadline = time.time() + 3
        while time.time() < deadline and not self.queued("idle"):
            time.sleep(0.01)
        self.assertEqual([e["settleMs"] for e in self.queued("idle")], [40])
        self.plugin._streamer.on_command({"type": "key", "key": "tab", "id": 6})
        self.nvda.run_queue()
        deadline = time.time() + 3
        while time.time() < deadline and len(self.queued("idle")) < 2:
            time.sleep(0.01)
        self.assertEqual([e["settleMs"] for e in self.queued("idle")], [40, 150])

    def test_a_command_that_fails_names_its_id_and_does_not_mark_the_next_key(self):
        self.plugin._streamer.on_command({"type": "launch", "id": 2})
        self.nvda.run_queue()
        (error,) = self.queued("error")
        self.assertEqual(error["commandId"], 2)
        self.input_core.decide_executeGesture.decide(gesture=type("G", (), {"identifiers": ["kb:a"], "isModifier": False})())
        self.assertIsNone(self.queued("gesture")[0]["commandId"])

    def test_a_malformed_command_is_an_error_carrying_nothing_pressed(self):
        self.plugin._streamer.on_command({"type": "launch", "id": 2})
        self.nvda.run_queue()
        self.assertEqual(self.nvda.emulated, [])
        self.assertEqual(self.queued("error")[0]["where"], "command")


if __name__ == "__main__":
    unittest.main()
