"""The NVDA glue, against stand-in NVDA modules: triggers, sources, cancel, silent steps, a handler that throws, commands."""

import importlib
import sys
import tempfile
import time
import unittest
from pathlib import Path

from nvda_stubs import Gesture, Named, Node, Nvda, Obj, Rect, VirtualBuffer, WebObject

sys.path.insert(0, str(Path(__file__).resolve().parent / "globalPlugins"))

ORIGINAL_UPDATE = VirtualBuffer._handleUpdate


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

    def pump_until(self, kind, count=1):
        """Run NVDA's main loop, as its core pump does, until `count` events of `kind` were sent."""
        deadline = time.time() + 3
        while time.time() < deadline and len(self.queued(kind)) < count:
            self.nvda.run_queue()
            time.sleep(0.01)
        self.assertGreaterEqual(len(self.queued(kind)), count, kind)

    def press(self, name, command_id):
        self.plugin._streamer.on_command({"type": "key", "key": name, "id": command_id})

    def press_by_hand(self, name):
        """A physical key: the decider runs first, and NVDA queues the script only after it has returned."""
        gesture = Gesture(name)
        self.input_core.decide_executeGesture.decide(gesture=gesture)
        return gesture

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

    def test_strings_are_the_ones_queued_after_nvda_processed_symbols_and_raw_is_what_was_asked_to_be_said(self):
        # `speech.speak` rewrites the strings in place (symbols, speech dictionaries) between the two extension points.
        self.extensions.pre_speech.notify(speechSequence=["U.S.", "C+"], symbolLevel=None, priority=None)
        self.extensions.pre_speechQueued.notify(speechSequence=["U dot S.", "", "C plus"], priority=None)
        (event,) = self.queued("speech")
        self.assertEqual((event["strings"], event["raw"]), (["U dot S.", "C plus"], repr(["U.S.", "C+"])))

    def test_speech_inside_a_key_names_the_key_and_the_caret_object_in_browse_mode(self):
        browse = type("Browse", (), {"currentNVDAObject": Obj("Heading one", "HEADING")})()
        self.nvda.caret = browse
        self.press_by_hand("h").executeScript(lambda: self.say("Heading one", "heading level 1"))
        (event,) = self.queued("speech")
        self.assertEqual((event["trigger"]["kind"], event["trigger"]["key"]), ("key", "h"))
        self.assertEqual((event["source"]["how"], event["source"]["name"]), ("caret", "Heading one"))

    def test_speech_says_whether_a_keys_script_made_it_even_under_that_keys_trigger(self):
        self.nvda.scripts["t"] = lambda: self.say("Page title")
        self.press("t", 4)
        emulate, args, kwargs = self.nvda.queue.pop(0)  # NVDA presses the key, and queues its script behind what waits
        emulate(*args, **kwargs)
        self.say("A browser notice")  # from an event handler, after the key and before its script
        self.pump_until("scriptDone")
        self.say("Later")
        said = self.queued("speech")
        self.assertEqual([(e["text"], e["inScript"]) for e in said],
                         [("A browser notice", False), ("Page title", True), ("Later", False)])
        self.assertEqual(said[0]["trigger"]["commandId"], 4)  # the trigger alone would take the notice for the answer

    def test_a_hand_pressed_keys_script_marks_its_speech_and_stops_when_it_raises(self):
        def boom():
            self.say("said then raised")
            raise RuntimeError("script")

        gesture = self.press_by_hand("h")
        self.say("before the script")
        with self.assertRaises(RuntimeError):
            gesture.executeScript(boom)
        self.say("after")
        self.assertEqual([e["inScript"] for e in self.queued("speech")], [False, True, False])

    def test_speech_inside_a_key_outside_browse_mode_has_the_focus_as_source(self):
        self.press_by_hand("tab").executeScript(lambda: self.say("Home"))
        self.assertEqual(self.queued("speech")[0]["source"]["how"], "focus")

    def test_speech_with_no_trigger_is_unknown_and_never_looks_like_a_fact(self):
        self.say("Clock")
        (event,) = self.queued("speech")
        self.assertEqual(event["trigger"], {"kind": "unknown"})
        self.assertEqual(event["source"]["how"], "focus")

    def test_a_script_queued_after_the_key_still_speaks_under_that_key_and_the_context_ends_with_the_script(self):
        def script():
            self.say("from the script")

        self.nvda.scripts["tab"] = script
        self.press("tab", 3)
        self.pump_until("scriptDone")
        self.say("Later")  # no quiet window has passed: the marker alone ended the key
        first, later = self.queued("speech")
        self.assertEqual(first["trigger"], {"kind": "key", "key": "tab", "commandId": 3})
        self.assertEqual(later["trigger"], {"kind": "unknown"})
        (done,) = self.queued("scriptDone")
        (gesture,) = self.queued("gesture")
        self.assertEqual((done["commandId"], done["after"]), (3, gesture["seq"]))
        self.assertLess(first["seq"], done["seq"])
        self.assertLess(done["seq"], later["seq"])

    def test_a_key_emulated_before_the_last_one_ran_does_not_take_its_speech(self):
        self.nvda.scripts = {"a": lambda: self.say("said by a"), "b": lambda: self.say("said by b")}
        self.press("a", 1)
        self.press("b", 2)
        self.pump_until("scriptDone", 2)
        self.assertEqual([(e["text"], e["trigger"]["commandId"]) for e in self.queued("speech")], [("said by a", 1), ("said by b", 2)])
        self.assertEqual([e["commandId"] for e in self.queued("scriptDone")], [1, 2])

    def test_a_key_pressed_by_hand_ends_after_its_script_even_when_nvda_pumps_before_queueing_it(self):
        gesture = self.press_by_hand("h")
        self.nvda.run_queue()  # the main thread runs before the hook thread has queued the script
        self.assertEqual(self.queued("scriptDone"), [])
        gesture.executeScript(lambda: self.say("heading"))
        (speech,), (done,) = self.queued("speech"), self.queued("scriptDone")
        self.assertEqual(speech["trigger"], {"kind": "key", "key": "h", "commandId": None})
        self.assertLess(speech["seq"], done["seq"])

    def test_keys_held_down_each_keep_their_own_speech(self):
        first, second = self.press_by_hand("downArrow"), self.press_by_hand("upArrow")
        first.executeScript(lambda: self.say("one"))
        second.executeScript(lambda: self.say("two"))
        self.assertEqual([e["trigger"]["key"] for e in self.queued("speech")], ["downArrow", "upArrow"])
        self.say("later")
        self.assertEqual(self.queued("speech")[-1]["trigger"], {"kind": "unknown"})

    def test_a_script_that_raises_still_ends_its_key(self):
        def boom():
            raise RuntimeError("script")

        with self.assertRaises(RuntimeError):
            self.press_by_hand("h").executeScript(boom)
        self.assertEqual(len(self.queued("scriptDone")), 1)
        self.say("later")
        self.assertEqual(self.queued("speech")[0]["trigger"], {"kind": "unknown"})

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
        gesture = Gesture("NVDA+downArrow")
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
        self.assertEqual(self.nvda.modules["nvwave"].decide_playWaveFile.handlers, [])
        self.assertEqual(self.nvda.modules["synthDriverHandler"].synthIndexReached.handlers, [])


class Idle(PluginCase):
    def test_a_hand_pressed_key_with_no_script_ends_in_settled_then_idle(self):
        self.input_core.decide_executeGesture.decide(gesture=Gesture("f13"))
        self.pump_until("idle")
        self.assertEqual([e["type"] for e in self.queued()], ["gesture", "settled", "idle"])  # no script, so no scriptDone

    def test_nothing_is_settled_while_nvda_still_has_events_queued(self):
        self.nvda.pending_events = True
        self.input_core.decide_executeGesture.decide(gesture=Gesture("f13"))
        for _ in range(30):
            self.nvda.run_queue()
            time.sleep(0.01)
        self.assertEqual(self.queued("settled") + self.queued("idle"), [])


class Events(PluginCase):
    def test_an_event_is_reported_with_its_object_after_nvda_ran_it_and_then_the_queue_is_settled(self):
        field = Obj("Name", "EDITABLETEXT", ("FOCUSED",))
        self.plugin.event_valueChange(field, lambda: self.say("abc"))
        self.pump_until("settled")
        speech, event, settled = [e for e in self.queued() if e["type"] in ("speech", "event", "settled")]
        self.assertEqual((speech["type"], event["type"], settled["type"]), ("speech", "event", "settled"))
        self.assertEqual((event["name"], event["source"]["role"], event["source"]["name"]), ("valueChange", "EDITABLETEXT", "Name"))

    def test_the_focus_load_and_typing_events_are_tagged(self):
        for name in ("gainFocus", "valueChange", "documentLoadComplete", "typedCharacter"):
            getattr(self.plugin, "event_" + name)(Obj("x"), lambda: self.say(name))
        self.assertEqual([e["trigger"]["name"] for e in self.queued("speech")], ["gainFocus", "valueChange", "documentLoadComplete", "typedCharacter"])

    def test_a_document_is_reported_loading_then_ready_and_the_next_document_has_its_own_number(self):
        class Buffer:
            isLoading, isReady = True, False

        first = self.nvda.focus.treeInterceptor = Buffer()
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer")
        first.isLoading, first.isReady = False, True  # nothing else happens in NVDA: the watch has to see it by itself
        self.pump_until("buffer", 2)
        self.nvda.focus.treeInterceptor = second = Buffer()
        second.isLoading, second.isReady = False, True
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer", 3)
        self.assertEqual([(e["state"], e["document"]) for e in self.queued("buffer")], [("loading", 1), ("ready", 1), ("ready", 2)])

    def test_a_document_that_is_not_a_virtual_buffer_is_ready_at_once_and_leaving_it_is_none(self):
        self.nvda.focus.treeInterceptor = type("Uia", (), {"isReady": True})()
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer")
        del self.nvda.focus.treeInterceptor
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer", 2)
        self.assertEqual([(e["state"], e["document"]) for e in self.queued("buffer")], [("ready", 1), ("none", None)])


class DocumentApi(PluginCase):
    """A11-1046: what NVDA reads the focused document through, on `buffer` and on `pong`."""

    def pinged(self):
        self.plugin._queue_ping(1)
        self.nvda.run_queue()
        return self.queued("pong")[-1]["api"]

    def focus_document(self, interceptor):
        self.nvda.focus.treeInterceptor = interceptor
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)

    def test_a_virtual_buffer_and_a_uia_document_are_told_apart(self):
        self.focus_document(self.nvda.modules["virtualBuffers"].VirtualBuffer())
        self.pump_until("buffer")
        self.assertEqual((self.queued("buffer")[-1]["api"], self.pinged()), ("virtualBuffer", "virtualBuffer"))
        self.focus_document(self.nvda.modules["UIAHandler.browseMode"].UIABrowseModeDocument())
        self.pump_until("buffer", 2)
        self.assertEqual((self.queued("buffer")[-1]["api"], self.pinged()), ("uia", "uia"))

    def test_no_document_and_a_document_that_is_neither_say_none(self):
        self.assertIsNone(self.pinged())
        self.focus_document(type("Other", (), {"isReady": True})())
        self.assertIsNone(self.pinged())


class Telemetry(PluginCase):
    def test_a_mode_sound_is_an_event_and_still_plays(self):
        decider = self.nvda.modules["nvwave"].decide_playWaveFile
        self.assertTrue(decider.decide(fileName="C:\\nvda\\waves\\focusMode.wav", asynchronous=True, isSpeechWaveFileCommand=False))
        self.assertEqual([e["file"] for e in self.queued("sound")], ["focusMode.wav"])

    def test_the_synth_indexes_of_an_utterance_and_the_index_it_reached(self):
        class IndexCommand:
            def __init__(self, index):
                self.index = index

        synth = self.nvda.modules["synthDriverHandler"]
        synth.pre_synthSpeak.notify(speechSequence=["Home", IndexCommand(41)])
        synth.synthIndexReached.notify(synth=None, index=41)
        self.assertEqual([e["indexes"] for e in self.queued("synthSpeak")], [[41]])
        self.assertEqual([e["index"] for e in self.queued("index")], [41])

    def test_the_priority_of_speech_is_kept(self):
        self.say("alert", priority=type("P", (), {"name": "NOW"})())
        self.assertEqual(self.queued("speech")[0]["priority"], "NOW")


def frame_commands():
    """The field commands NVDA puts around a frame's text."""
    field = {"role": Named("FRAME"), "name": "Search", "states": [Named("CLICKABLE")]}
    start = type("Command", (), {"command": "controlStart", "field": field})()
    return start, type("Command", (), {"command": "controlEnd", "field": None})()


class TheBuffer(PluginCase):
    settings = '{"commands": true, "bufferRecording": true}'

    def load(self, *items, caret=0):
        buffer = self.nvda.modules["virtualBuffers"].VirtualBuffer(items or ("Search", "Trending"), caret)
        self.nvda.focus.treeInterceptor = self.nvda.caret = buffer
        return buffer

    def said(self):
        self.say("x")
        return self.queued("speech")[-1]["source"]

    def test_a_change_runs_nvdas_method_first_and_is_counted_timed_and_measured_per_document(self):
        first = self.load("Search")
        first._handleUpdate()
        first.items = ["Search", "", "Trending"]
        first._handleUpdate()
        self.assertEqual(first.updates, 2)
        read = self.said()["buffer"]
        self.assertEqual((read["changes"], [length for _, length in read["since"]], read["omitted"]), (2, [6, 14], 0))
        self.assertLessEqual(read["since"][0][0], read["since"][1][0])
        self.assertLessEqual(read["since"][1][0], read["t"])
        second = self.load("Other")
        second._handleUpdate()
        read_second = self.said()["buffer"]
        self.assertEqual((read_second["changes"], read_second["document"] != read["document"]), (1, True))
        self.nvda.focus.treeInterceptor = self.nvda.caret = first
        again = self.said()["buffer"]
        self.assertEqual((again["changes"], again["since"]), (2, []))

    def test_a_buffer_change_names_the_document_the_buffer_event_names(self):
        buffer = self.load()
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer")
        buffer._handleUpdate()
        self.pump_until("bufferChange")
        (change,) = self.queued("bufferChange")
        self.assertEqual((change["document"], change["count"]), (self.queued("buffer")[0]["document"], 1))

    def test_a_change_before_the_focus_is_ever_in_a_document_is_counted_and_takes_no_number(self):
        buffer = self.nvda.modules["virtualBuffers"].VirtualBuffer()
        buffer._handleUpdate()
        self.assertEqual(self.queued("bufferChange"), [])
        self.nvda.focus.treeInterceptor = buffer
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer")
        self.assertEqual(self.queued("buffer")[0]["document"], 1)
        self.assertEqual(self.said()["buffer"]["changes"], 1)

    def test_a_document_the_focus_comes_back_to_has_one_number_in_speech_and_in_buffer(self):
        first = self.load()
        self.said()
        self.load("Other")
        self.said()
        self.nvda.focus.treeInterceptor = self.nvda.caret = first
        number = self.said()["buffer"]["document"]
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer")
        self.assertEqual((number, self.queued("buffer")[-1]["document"]), (3, 3))

    def test_an_unloaded_buffer_is_not_counted(self):
        buffer = self.load()
        buffer.VBufHandle = None
        buffer._handleUpdate()
        self.assertEqual((buffer.updates, self.queued("bufferChange")), (1, []))

    def test_speech_says_where_the_cursor_is_and_only_in_a_ready_buffer(self):
        buffer = self.load(caret=7)
        self.assertEqual(self.said()["buffer"]["offset"], 7)
        buffer.isLoading, buffer.isReady = True, False
        self.assertNotIn("buffer", self.said())
        del self.nvda.focus.treeInterceptor
        self.assertNotIn("buffer", self.said())

    def test_a_buffer_that_cannot_be_read_leaves_speech_whole_and_says_so(self):
        buffer = self.load()
        buffer.makeTextInfo = lambda position: 1 / 0
        buffer._handleUpdate()
        source = self.said()
        self.assertEqual((source["role"], "buffer" in source, buffer.updates), ("LINK", False, 1))
        self.assertEqual({e["where"] for e in self.queued("error")}, {"_handleUpdate", "buffer"})

    def read(self, *keys, buffer=None):
        """Client keys in order, each saying one utterance, and the `source` of each utterance."""
        buffer = buffer or self.load()
        for number, key in enumerate(keys, start=len(self.queued("scriptDone")) + 1):

            def script(key=key):
                buffer.items = ["changed by " + key]
                self.say(key)
                self.say(key + " again")

            self.nvda.scripts = {key: script}
            self.press(key, number)
            self.pump_until("scriptDone", number)
        return [e["source"] for e in self.queued("speech")]

    def test_the_buffer_is_snapshotted_once_per_read_before_its_first_down_arrow_runs(self):
        start, end = frame_commands()
        buffer = self.load("Top", start, "\U0001F600", end, "Trending", caret=3)
        sources = self.read("downArrow", "control+home", "h", "downArrow", "downArrow", buffer=buffer)
        holding = [index for index, source in enumerate(sources) if "snapshot" in source]
        self.assertEqual(holding, [6])  # the first utterance of the first downArrow after control+home, and only that one
        snapshot = sources[6]["snapshot"]
        self.assertEqual(snapshot["text"], "changed by h")  # as `h` left it: before this downArrow's script ran
        self.assertEqual((snapshot["offset"], snapshot["textTruncated"], snapshot["controlsDropped"]), (3, False, 0))
        self.assertIsInstance(snapshot["ms"], float)
        self.assertEqual(len([s for s in self.read("control+home", "downArrow", buffer=buffer) if "snapshot" in s]), 2)  # once per read

    def test_a_snapshot_holds_the_text_and_each_control_with_its_offsets(self):
        start, end = frame_commands()
        buffer = self.load("Top", start, "\U0001F600", end, "Trending")
        self.press("control+home", 1)
        self.pump_until("scriptDone")
        self.nvda.scripts = {"downArrow": lambda: self.say("line")}
        self.press("downArrow", 2)
        self.pump_until("scriptDone", 2)
        snapshot = self.queued("speech")[-1]["source"]["snapshot"]
        self.assertEqual(snapshot["text"], "Top\U0001F600Trending")
        (frame,) = snapshot["controls"]
        self.assertEqual((frame["role"], frame["name"], frame["states"], frame["at"], frame["end"]), ("FRAME", "Search", ["CLICKABLE"], 3, 5))

    def test_a_failing_snapshot_leaves_the_key_and_its_speech_intact_and_says_why(self):
        buffer = self.load()
        buffer.makeTextInfo = lambda position: 1 / 0
        sources = self.read("control+home", "downArrow", buffer=buffer)
        (snapshot,) = [s["snapshot"] for s in sources if "snapshot" in s]
        self.assertEqual(len(sources), 4)
        self.assertIn("ZeroDivisionError", snapshot["error"])

    def test_a_down_arrow_pressed_by_hand_is_not_snapshotted(self):
        self.load()
        for name in ("control+home", "downArrow"):
            self.press_by_hand(name).executeScript(lambda: self.say(name))
        self.assertNotIn("snapshot", self.queued("speech")[-1]["source"])

    def control(self, node, **attributes):
        """The field commands NVDA puts around a node's text."""
        field = {
            "role": Named("PARAGRAPH"), "controlIdentifier_docHandle": "7", "controlIdentifier_ID": str(node),
            **{"IAccessible2::attribute_" + name: value for name, value in attributes.items()},
        }
        start = type("Command", (), {"command": "controlStart", "field": field})()
        return start, type("Command", (), {"command": "controlEnd", "field": None})()

    def page(self, *, before="x" * 300, frame="frame", end="end", after="y" * 300):
        """A page's items: each part in a control of its own."""
        items = []
        for node, text in enumerate((before, frame, end, after), start=1):
            start, stop = self.control(node, tag="p", id="part%d" % node, **{"class": "part"})
            items += [start, text, stop]
        return items

    def reading(self, **parts):
        """A buffer whose read has started, so that its snapshot was taken."""
        buffer = self.load(*self.page(**parts))
        self.press("control+home", 1)
        self.pump_until("scriptDone", 1)
        self.nvda.scripts = {"downArrow": lambda: self.say("line")}
        self.press("downArrow", 2)
        self.pump_until("scriptDone", 2)
        return buffer

    def change(self, buffer, **parts):
        buffer.items = self.page(**parts)
        buffer._handleUpdate()

    def test_the_snapshot_holds_each_nodes_identifier_and_attributes(self):
        self.reading()
        controls = self.queued("speech")[-1]["source"]["snapshot"]["controls"]
        self.assertEqual({name: controls[1][name] for name in ("docHandle", "node", "tag", "id", "class")}, {"docHandle": 7, "node": 2, "tag": "p", "id": "part2", "class": "part"})

    def test_a_snapshot_holds_far_more_than_400_fields(self):
        items = []
        for node in range(600):
            start, end = self.control(node)
            items += [start, "a", end]
        self.load(*items)
        self.press("control+home", 1)
        self.press("downArrow", 2)
        self.nvda.scripts = {"downArrow": lambda: self.say("line")}
        self.pump_until("scriptDone", 2)
        snapshot = self.queued("speech")[-1]["source"]["snapshot"]
        self.assertEqual((len(snapshot["controls"]), snapshot["controlsDropped"]), (600, 0))

    def test_a_change_after_the_snapshot_is_kept_with_its_offset_both_texts_and_what_surrounds_it(self):
        buffer = self.reading()
        self.change(buffer, frame="frXme")
        (record,) = self.said()["buffer"]["around"]
        self.assertEqual((record["offset"], record["removed"], record["inserted"]), (302, "a", "X"))
        self.assertEqual((record["at"], record["text"]), (102, "x" * 198 + "frXme" + "end" + "y" * 195))
        self.assertEqual([(c["id"], c["node"], c["at"], c["end"]) for c in record["controls"]], [
            ("part1", 1, 102, 300), ("part2", 2, 300, 305), ("part3", 3, 305, 308), ("part4", 4, 308, 503),
        ])
        self.assertIsInstance(record["t"], float)
        self.assertEqual(self.said()["buffer"]["around"], [])  # handed out once

    def test_controls_out_of_reach_of_the_change_are_not_in_its_record(self):
        buffer = self.reading(after="y" * 900)
        self.change(buffer, before="X" + "x" * 299, after="y" * 900)
        (record,) = self.said()["buffer"]["around"]
        self.assertEqual([c["id"] for c in record["controls"]], ["part1"])

    def test_the_same_change_again_is_only_counted_and_a_late_different_one_is_still_kept(self):
        buffer = self.reading()
        for _ in range(150):
            self.change(buffer, end="end again")
            self.change(buffer)
        self.change(buffer, frame="fram")
        read = self.said()["buffer"]
        self.assertEqual([(r["removed"], r["inserted"]) for r in read["around"]], [("", " again"), (" again", ""), ("e", "")])
        self.assertEqual(read["aroundCounts"], {"repeated": 298, "unchanged": 0, "omitted": 0, "unread": 0})

    def test_a_change_of_the_same_length_is_kept(self):
        buffer = self.reading()
        self.change(buffer, end="and")
        (record,) = self.said()["buffer"]["around"]
        self.assertEqual((record["removed"], record["inserted"], record["removedLength"], record["insertedLength"]), ("e", "a", 1, 1))

    def test_an_update_that_leaves_the_text_the_same_is_only_counted(self):
        buffer = self.reading()
        buffer._handleUpdate()
        read = self.said()["buffer"]
        self.assertEqual((read["around"], read["aroundCounts"]["unchanged"], read["changes"]), ([], 1, 1))

    def test_offsets_are_nvdas_after_a_character_outside_the_basic_plane(self):
        buffer = self.reading(before="\U0001F600" * 2)
        self.change(buffer, before="\U0001F600" * 2, frame="frame\U0001F601")
        (record,) = self.said()["buffer"]["around"]
        self.assertEqual((record["offset"], record["inserted"], record["insertedLength"]), (9, "\U0001F601", 2))
        self.assertEqual([(c["id"], c["at"], c["end"]) for c in record["controls"]][1], ("part2", 4, 11))

    def test_the_caps_count_what_they_leave_out_and_cut_long_text(self):
        buffer = self.reading()
        for number in range(62):
            self.change(buffer, frame="f" * (number + 1))
        read = self.said()["buffer"]
        self.assertEqual((len(read["around"]), read["aroundCounts"]["omitted"]), (60, 2))

    def test_a_long_text_put_in_is_cut_and_says_how_long_it_was(self):
        buffer = self.reading()
        self.change(buffer, frame="z" * 2500)
        (record,) = self.said()["buffer"]["around"]
        self.assertEqual((len(record["inserted"]), record["insertedLength"]), (2000, 2500))

    def test_a_text_that_cannot_be_read_at_the_snapshot_keeps_the_snapshot_and_says_why(self):
        text_info = type(self.load().makeTextInfo("all"))
        self.addCleanup(setattr, text_info, "text", text_info.text)
        text_info.text = property(lambda self: 1 / 0)
        buffer = self.reading()
        snapshot = self.queued("speech")[-1]["source"]["snapshot"]
        self.assertEqual((snapshot["controlsDropped"], len(snapshot["controls"]), "error" in snapshot), (0, 4, False))
        self.assertIn("ZeroDivisionError", snapshot["aroundError"])
        self.change(buffer, end="and")
        self.assertEqual(self.said()["buffer"]["around"], [])

    def test_surroundings_that_cannot_be_read_are_said_in_the_record(self):
        buffer = self.reading()
        make = buffer.makeTextInfo
        offsets = self.nvda.modules["textInfos.offsets"].Offsets
        buffer.makeTextInfo = lambda position: 1 / 0 if isinstance(position, offsets) else make(position)
        self.change(buffer, end="and")
        (record,) = self.said()["buffer"]["around"]
        self.assertEqual((record["offset"], record["inserted"]), (305, "a"))
        self.assertIn("ZeroDivisionError", record["error"])

    def test_a_text_that_cannot_be_read_leaves_the_speech_whole_and_is_counted(self):
        buffer = self.reading()
        text_info = type(buffer.makeTextInfo("all"))
        original = text_info.text
        self.addCleanup(setattr, text_info, "text", original)
        text_info.text = property(lambda self: 1 / 0)
        self.change(buffer, end="and")
        source = self.said()
        self.assertEqual((source["role"], source["buffer"]["aroundCounts"]["unread"], source["buffer"]["changes"]), ("LINK", 1, 1))
        self.assertEqual([e["where"] for e in self.queued("error")], ["around"])
        text_info.text = original
        buffer._handleUpdate()
        self.assertEqual(self.said()["buffer"]["around"][0]["inserted"], "a")  # compared with the text before both

    def test_speech_says_what_the_changes_since_the_last_one_cost(self):
        buffer = self.reading()
        self.change(buffer, end="and")
        self.change(buffer)
        cost = self.said()["buffer"]["changeMs"]
        self.assertGreater(cost["sum"], cost["max"])
        self.assertEqual(self.said()["buffer"]["changeMs"], {"max": 0.0, "sum": 0.0})

    def test_a_change_before_the_first_snapshot_is_only_counted(self):
        buffer = self.load(*self.page())
        buffer.makeTextInfo("all")
        self.change(buffer, end="and")
        read = self.said()["buffer"]
        self.assertEqual((read["changes"], read["around"], read["aroundCounts"]["unchanged"]), (1, [], 0))

    def test_terminate_puts_nvdas_method_back(self):
        buffers = self.nvda.modules["virtualBuffers"].VirtualBuffer
        self.assertIsNot(buffers._handleUpdate, ORIGINAL_UPDATE)
        self.plugin.terminate()
        self.assertIs(buffers._handleUpdate, ORIGINAL_UPDATE)


class RecordingOff(PluginCase):
    settings = '{"commands": true}'

    def load(self):
        """A focused, numbered buffer, and the list of every read made of its text or its length."""
        buffer = self.nvda.modules["virtualBuffers"].VirtualBuffer()
        reads = []
        buffer.makeTextInfo = reads.append
        self.nvda.focus.treeInterceptor = self.nvda.caret = buffer
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer")
        return buffer, reads

    def test_off_by_default_no_buffer_is_read_as_keys_are_read(self):
        _, reads = self.load()
        self.nvda.scripts = {"downArrow": lambda: self.say("line")}
        self.press("control+home", 1)
        self.press("downArrow", 2)
        self.pump_until("scriptDone", 2)
        (event,) = self.queued("speech")
        self.assertEqual(("buffer" in event["source"], "snapshot" in event["source"], reads), (False, False, []))
        self.assertEqual(self.queued("error"), [])

    def test_a_change_is_sent_with_its_document_and_count_and_nothing_is_read(self):
        buffer, reads = self.load()
        buffer._handleUpdate()
        self.pump_until("bufferChange")
        (change,) = self.queued("bufferChange")
        number = self.queued("buffer")[0]["document"]
        self.assertEqual((change["document"], change["count"], change["ms"]), (number, 1, None))
        self.assertEqual((buffer.updates, reads, self.queued("error")), (1, [], []))

    def test_an_update_that_leaves_the_text_the_same_is_sent_too(self):
        buffer, _ = self.load()
        for count in (1, 2):
            buffer._handleUpdate()  # nothing of the buffer's items changes between the two
            self.pump_until("bufferChange", count)
        self.assertEqual([change["count"] for change in self.queued("bufferChange")], [1, 2])

    def test_terminate_puts_nvdas_method_back(self):
        self.plugin.terminate()
        self.assertIs(self.nvda.modules["virtualBuffers"].VirtualBuffer._handleUpdate, ORIGINAL_UPDATE)


class SaysItSendsChanges(PluginCase):
    def test_hello_says_every_change_is_sent(self):
        self.assertIs(self.plugin._streamer.hello["bufferChanges"], True)

    def test_hello_says_nothing_when_nvdas_updates_could_not_be_hooked(self):
        self.plugin.terminate()
        del self.nvda.modules["virtualBuffers"].VirtualBuffer
        plugin = self.module.GlobalPlugin()
        self.addCleanup(plugin.terminate)
        self.assertNotIn("bufferChanges", plugin._streamer.hello)


    def test_a_plugin_that_fails_to_start_leaves_nvdas_update_method_its_own(self):
        self.plugin.terminate()
        del self.nvda.modules["speech.extensions"].pre_speech
        with self.assertRaises(AttributeError):
            self.module.GlobalPlugin()
        self.assertIs(self.nvda.modules["virtualBuffers"].VirtualBuffer._handleUpdate, ORIGINAL_UPDATE)


class AskedForTheFocus(PluginCase):
    settings = '{"commands": true, "port": 0}'

    def ask(self, command_id, count=1):
        self.plugin._streamer._command(b'{"type":"focus","id":%d}' % command_id)
        self.pump_until("focusRetaken", count)
        return self.queued("focusRetaken")[-1]

    def test_a_question_queues_the_real_focus_and_is_answered_with_what_was_found(self):
        page = Obj("Page", "DOCUMENT")
        self.nvda.real_focus = Obj("Home", "LINK", ("FOCUSED",), parent=Obj("list", "LIST", parent=page))
        answer = self.ask(4)
        self.assertEqual((answer["id"], answer["inDocument"]), (4, True))
        self.assertEqual({k: answer["source"][k] for k in ("role", "states", "name")}, {"role": "LINK", "states": ["FOCUSED"], "name": "Home"})
        self.assertEqual(self.nvda.queued_events, [("gainFocus", self.nvda.real_focus)])
        self.assertEqual((self.nvda.emulated, self.queued("error")), ([], []))

    def test_a_web_document_itself_is_in_a_document_and_a_part_of_the_window_is_not(self):
        self.nvda.real_focus = Obj("Page", "DOCUMENT")
        self.assertIs(self.ask(1)["inDocument"], True)
        self.nvda.real_focus = Obj("", "REGION", parent=Obj("Edge", "WINDOW"))
        self.assertIs(self.ask(2, 2)["inDocument"], False)

    def test_no_focus_object_still_gives_an_answer_and_queues_nothing(self):
        self.nvda.real_focus = None
        answer = self.ask(5)
        self.assertEqual((answer["id"], answer["source"], answer["inDocument"]), (5, None, False))
        self.assertEqual(self.nvda.queued_events, [])

    def test_a_focus_that_cannot_be_asked_for_is_still_answered_and_says_why(self):
        self.nvda.modules["api"].getDesktopObject = lambda: 1 / 0
        answer = self.ask(6)
        self.assertEqual((answer["id"], answer["source"]), (6, None))
        self.assertIn("ZeroDivisionError", self.queued("error")[0]["message"])

    def test_the_focus_is_queued_before_the_object_is_read(self):
        queued = []

        class Read:
            role = property(lambda self: queued.append(len(nvda.queued_events)) or Named("DOCUMENT"))
            states, name, parent = [], "Page", None

        nvda = self.nvda
        nvda.real_focus = Read()
        self.ask(1)
        self.assertEqual(queued[0], 1)

    def test_a_question_with_no_whole_number_as_its_id_is_refused_so_no_answer_looks_like_the_add_ons_own(self):
        for line in (b'{"type":"focus"}', b'{"type":"focus","id":null}', b'{"type":"focus","id":"4"}'):
            self.plugin._streamer._command(line)
        self.nvda.run_queue()
        self.assertEqual([e["message"].split(",")[0] for e in self.queued("error")], ["a focus question's id is a whole number"] * 3)
        self.assertEqual((self.queued("focusRetaken"), self.nvda.queued_events), ([], []))

    def test_two_questions_both_get_an_answer(self):
        self.ask(1)
        self.ask(2, 2)
        self.assertEqual([e["id"] for e in self.queued("focusRetaken")], [1, 2])
        self.assertEqual(len(self.nvda.queued_events), 2)

    def test_hello_says_the_question_is_taken(self):
        self.assertIs(self.plugin._streamer.hello["focusCommand"], True)
        self.assertIs(self.plugin._streamer.hello["documentApi"], True)
        self.assertIs(self.plugin._streamer.hello["scriptSpeech"], True)


# Four lines of one page: a link ends at offset 10, a heading starts there, and a picture stands between them on screen.
NEAR_ITEMS = ("First\n", "Last\n", "Looking after\n", "End")
NEAR_PLACES = (
    (0, 6, Rect(110, 60, 200, 20)),  # "First"
    (6, 11, Rect(130, 90, 40, 20)),  # the link "Last"
    (11, 25, Rect(110, 220, 300, 30)),  # the heading
    (25, 28, Rect(110, 260, 50, 20)),  # "End"
)


class AskedWhatIsNear(PluginCase):
    settings = '{"commands": true}'

    def setUp(self):
        super().setUp()
        self.buffer = VirtualBuffer(NEAR_ITEMS, caret=6, places=NEAR_PLACES)
        self.nvda.focus = Obj("Page", "DOCUMENT", ("FOCUSED", "FOCUSABLE"), location=Rect(100, 50, 800, 600))
        self.nvda.focus.treeInterceptor = self.buffer

    def ask(self, question_id=5):
        answered = len(self.queued("near"))
        self.plugin._streamer.on_command({"type": "near", "id": question_id})
        self.pump_until("near", answered + 1)
        return self.queued("near")[-1]

    def test_the_rectangle_holds_the_carets_line_and_the_next_in_the_windows_own_pixels(self):
        answer = self.ask()
        # from the link's top left (30, 40) to the heading's bottom right (310, 200): what appears between them is inside
        self.assertEqual(answer["rect"], {"left": 10, "top": 40, "width": 300, "height": 160})
        self.assertEqual((answer["id"], answer["text"], answer["document"]), (5, "Looking after\n", 1))
        self.assertNotIn("reason", answer)
        self.assertIsInstance(answer["ms"], float)

    def test_the_rectangle_is_relative_to_the_window_that_holds_the_document(self):
        self.buffer.rootDocHandle = 2
        answer = self.ask()
        self.assertEqual(answer["rect"], {"left": -190, "top": -110, "width": 300, "height": 160})
        self.assertEqual(answer["focus"]["rect"], {"left": -200, "top": -150, "width": 800, "height": 600})

    def test_a_line_of_several_elements_holds_both_its_ends(self):
        # "Looking " and "after\n" are two elements, the second further down than the first
        self.buffer.places = [(11, 19, Rect(110, 220, 100, 30)), (19, 25, Rect(250, 300, 100, 30))] + list(NEAR_PLACES[:2])
        self.assertEqual(self.ask()["rect"], {"left": 10, "top": 40, "width": 240, "height": 240})

    def test_the_carets_own_line_is_read_to_its_end_too(self):
        self.buffer.caret = 11
        self.buffer.places = [(11, 19, Rect(110, 220, 100, 30)), (19, 25, Rect(400, 220, 100, 30)), NEAR_PLACES[3]]
        self.assertEqual(self.ask()["rect"], {"left": 10, "top": 170, "width": 390, "height": 60})

    def test_text_standing_directly_in_the_body_gets_the_documents_rectangle_and_says_so(self):
        self.buffer.places = [(0, 28, Rect(100, 50, 800, 600))]  # no element of its own holds any of the four lines
        self.buffer.document_node = 0
        answer = self.ask()
        self.assertEqual(answer["rect"], {"left": 0, "top": 0, "width": 800, "height": 600})
        self.assertIs(answer["wholeDocument"], True)

    def test_a_next_line_held_by_the_document_alone_is_said_too(self):
        self.buffer.places = [NEAR_PLACES[1], (11, 28, Rect(100, 50, 800, 600))]
        self.buffer.document_node = 1
        self.assertIs(self.ask()["wholeDocument"], True)

    def test_a_carets_line_held_by_the_document_alone_is_said_too(self):
        self.buffer.places = [(0, 28, Rect(100, 50, 800, 600)), NEAR_PLACES[2]]
        self.buffer.document_node = 0
        self.assertIs(self.ask()["wholeDocument"], True)

    def test_lines_in_elements_of_their_own_do_not_say_the_document(self):
        self.assertNotIn("wholeDocument", self.ask())

    def test_an_element_with_no_size_does_not_stretch_the_rectangle(self):
        for empty in (Rect(0, 0, 0, 20), Rect(0, 0, 20, 0)):
            self.buffer.places = [NEAR_PLACES[1], (11, 25, empty)]
            self.assertEqual(self.ask()["rect"], {"left": 30, "top": 40, "width": 40, "height": 20})

    def test_lines_with_no_place_at_all_say_so(self):
        self.buffer.places = [(6, 11, Rect(0, 0, 0, 0)), (11, 25, Rect(0, 0, 0, 0))]
        answer = self.ask()
        self.assertEqual((answer["rect"], answer["text"]), (None, "Looking after\n"))
        self.assertIn("no node of these lines has a place", answer["reason"])

    def test_the_last_line_of_the_page_is_its_own_rectangle_and_has_no_next_text(self):
        self.buffer.caret = 25
        answer = self.ask()
        self.assertEqual((answer["rect"], answer["text"]), ({"left": 10, "top": 210, "width": 50, "height": 20}, None))

    def test_the_focus_is_given_with_its_states_as_they_are_now_and_its_place(self):
        self.nvda.focus.states = [Named("OFFSCREEN"), Named("FOCUSED")]
        self.assertEqual(self.ask()["focus"], {"states": ["FOCUSED", "OFFSCREEN"], "rect": {"left": 0, "top": 0, "width": 800, "height": 600}})

    def test_a_focus_with_no_place_has_a_null_one(self):
        self.nvda.focus.location = None
        self.assertEqual(self.ask()["focus"], {"states": ["FOCUSABLE", "FOCUSED"], "rect": None})  # no error: nothing failed

    def test_no_document_still_answers_with_the_focus_and_says_why_there_is_no_rectangle(self):
        self.nvda.focus = Obj("editor", "EDITABLETEXT", location=Rect(310, 220, 10, 10), windowHandle=2)
        answer = self.ask()
        self.assertEqual((answer["rect"], answer["text"], answer["document"]), (None, None, None))
        self.assertEqual(answer["reason"], "the focus has no ready virtual buffer")
        self.assertEqual(answer["focus"]["rect"], {"left": 10, "top": 20, "width": 10, "height": 10})

    def test_a_document_still_loading_is_not_read(self):
        self.buffer.isLoading = True
        self.assertEqual(self.ask()["reason"], "the focus has no ready virtual buffer")

    def test_a_read_that_fails_is_answered_with_the_reason_and_reaches_nobody_else(self):
        self.buffer.places = []
        answer = self.ask()
        self.assertEqual((answer["rect"], answer["document"]), (None, 1))
        self.assertIn("no node at offset 6", answer["reason"])
        self.assertEqual(answer["text"], "Looking after\n")  # the line was read, only its place was not
        self.assertEqual(self.queued("error"), [])

    def test_a_focus_that_dies_mid_read_keeps_the_line(self):
        class Dying(Obj):
            @property
            def states(self):
                raise OSError("gone")

            @states.setter
            def states(self, value):
                pass

        self.nvda.focus = Dying("Page")
        self.nvda.focus.treeInterceptor = self.buffer
        answer = self.ask()
        self.assertEqual(answer["rect"]["height"], 160)
        self.assertIn("gone", answer["focus"]["error"])

    def test_asking_moves_nothing_and_says_nothing(self):
        self.ask()
        self.assertEqual(self.buffer.caret, 6)
        self.assertEqual(self.nvda.emulated, [])
        self.assertEqual(self.queued("speech") + self.queued("gesture"), [])

    def test_two_questions_each_get_their_own_answer(self):
        self.ask(5)
        self.ask(6)
        self.assertEqual([answer["id"] for answer in self.queued("near")], [5, 6])

    def test_hello_says_the_question_is_taken(self):
        self.assertIs(self.plugin._streamer.hello["nearLine"], True)

    def test_a_question_with_no_whole_number_as_its_id_is_refused(self):
        for line in (b'{"type":"near"}', b'{"type":"near","id":"4"}'):
            self.plugin._streamer._command(line)
        self.nvda.run_queue()
        self.assertEqual([e["message"].split(",")[0] for e in self.queued("error")], ["a near question's id is a whole number"] * 2)
        self.assertEqual(self.queued("near"), [])


class AskedForTheFocusWithCommandsOff(PluginCase):
    def test_the_question_is_refused_as_a_key_is(self):
        self.plugin._streamer._command(b'{"type":"focus","id":3}')
        self.nvda.run_queue()
        (error,) = self.queued("error")
        self.assertEqual((error["commandId"], error["message"]), (3, "commands are off in the add-on's settings"))
        self.assertEqual((self.queued("focusRetaken"), self.nvda.queued_events), ([], []))


class WebPage(PluginCase):
    """A page NVDA's focus is in, and the freezes that happen to it."""

    settings = '{"commands": true}'

    def page(self, **document):
        """An editor in a paragraph of a document in a window, where Windows has the focus."""
        self.document = Node("DOCUMENT", "Editor page", Node("WINDOW", "Edge"), **document)
        self.paragraph = Node("PARAGRAPH", parent=self.document)
        self.nvda.real_focus = Node("EDITABLETEXT", "Editor", self.paragraph)

    def nvda_takes_the_focus(self, obj):
        self.nvda.modules["api"].setFocusObject(obj)

    def nvda_takes_the_real_focus(self):
        self.nvda_takes_the_focus(self.nvda.modules["api"].getDesktopObject().objectWithFocus())

    def lose_the_document(self):
        self.page()
        self.nvda.cancel_parent_of = self.paragraph
        self.nvda_takes_the_real_focus()
        self.assertIsNone(self.nvda.focus.treeInterceptor)

    def recover(self):
        """A freeze and its recovery. What that queues has not run."""
        watchdog = self.nvda.modules["watchdog"]
        watchdog.isAttemptingRecovery = True
        time.sleep(0.05)
        before = self.queued_for_the_focus()
        watchdog.isAttemptingRecovery = False
        deadline = time.time() + 3
        while time.time() < deadline and self.queued_for_the_focus() == before:
            time.sleep(0.005)
        self.assertGreater(self.queued_for_the_focus(), before, "the recovery queued no check")

    def queued_for_the_focus(self):
        """How much of the add-on's focus work is in NVDA's queue."""
        return sum(args[:1] == ("focus",) for _, args, _ in list(self.nvda.queue))

    def freeze(self):
        """A freeze and its recovery, and everything NVDA then queues."""
        self.recover()
        self.nvda.run_queue()

    def run_gain_focus(self):
        ((name, obj),) = self.nvda.queued_events
        self.assertEqual(name, "gainFocus")
        self.nvda.queued_events.clear()
        self.nvda_takes_the_focus(obj)

    def cancel_gain_focus(self):
        """NVDA runs the queued `gainFocus` and the watchdog cancels it. NVDA logs that and drops the event."""
        self.nvda.cancel_focus = True
        with self.assertRaises(self.nvda.modules["exceptions"].CallCancelled):
            self.run_gain_focus()
        self.nvda.cancel_focus = False

    def reasons(self):
        return [e["reason"] for e in self.queued("focusRetaken")]

    def limit_lines(self):
        return [line for line in self.nvda.logged if "not taking the focus again" in line]


class LostDocument(WebPage):
    """A11-1075: the watchdog cancels a parent lookup, NVDA swallows it, and the focus's ancestors skip the document."""

    LOST = "the document was lost in a freeze"

    def test_a_document_lost_to_a_cancelled_lookup_is_there_after_the_add_ons_repair(self):
        self.lose_the_document()
        self.freeze()
        self.run_gain_focus()
        self.assertIsNotNone(self.nvda.focus.treeInterceptor)
        self.assertEqual([(e["reason"], e["id"], e["inDocument"]) for e in self.queued("focusRetaken")], [(self.LOST, None, True)])
        self.assertIn("the focus's document is lost", " ".join(self.nvda.logged))

    def test_asking_for_the_focus_without_the_desktop_step_repairs_nothing(self):
        self.lose_the_document()
        self.plugin._drop_cut_off_ancestors = lambda obj: None
        self.freeze()
        self.run_gain_focus()
        self.assertIsNone(self.nvda.focus.treeInterceptor)

    def test_a_clients_question_gets_the_lost_document_back(self):
        self.lose_the_document()
        self.plugin._streamer._command(b'{"type":"focus","id":1}')
        self.pump_until("focusRetaken")
        self.run_gain_focus()
        self.assertIsNotNone(self.nvda.focus.treeInterceptor)
        self.assertEqual(self.queued("error"), [])

    def test_a_question_with_the_document_in_place_leaves_nvdas_focus_alone(self):
        self.page()
        self.nvda_takes_the_real_focus()
        focus = self.nvda.focus
        self.plugin._streamer._command(b'{"type":"focus","id":1}')
        self.pump_until("focusRetaken")
        self.assertIs(self.nvda.focus, focus)

    def assert_nothing_retaken(self):
        self.freeze()
        self.assertEqual((self.queued("focusRetaken"), self.nvda.queued_events, self.queued("error")), ([], [], []))

    def test_a_freeze_that_lost_nothing_retakes_nothing(self):
        self.page()
        self.nvda_takes_the_real_focus()
        self.assertIsNotNone(self.nvda.focus.treeInterceptor)
        self.assert_nothing_retaken()

    def test_a_document_nvda_gives_no_interceptor_is_not_a_lost_one(self):
        no_class = property(lambda self: (_ for _ in ()).throw(NotImplementedError))
        for what, traits in (("an editable document or an application", {"shouldCreateTreeInterceptor": False}), ("an app NVDA sleeps in", {"sleepMode": True}),
                             ("an app with browse mode off", {"appModule": type("App", (), {"disableBrowseModeByDefault": True})()})):
            with self.subTest(what):
                self.page(**traits)
                self.nvda.ancestors, self.nvda.focus = [], WebObject(self.nvda, self.nvda.real_focus)
                self.assert_nothing_retaken()
        with self.subTest("a document with no interceptor class"):
            self.page()
            self.nvda.focus = WebObject(self.nvda, self.nvda.real_focus)
            self.addCleanup(setattr, WebObject, "treeInterceptorClass", WebObject.treeInterceptorClass)
            WebObject.treeInterceptorClass = no_class
            self.assert_nothing_retaken()

    def test_with_browse_mode_on_page_load_off_no_document_is_lost(self):
        self.nvda.modules["config"].conf["virtualBuffers"]["enableOnPageLoad"] = False
        self.page()
        self.nvda.focus = WebObject(self.nvda, self.nvda.real_focus)
        self.assert_nothing_retaken()

    def test_with_no_foreground_window_nothing_is_retaken(self):
        self.lose_the_document()
        self.nvda.foreground = 0
        self.assert_nothing_retaken()

    def test_the_desktop_step_does_not_start_the_count_again(self):
        self.lose_the_document()
        self.freeze()
        for _ in range(8):
            if self.nvda.queued_events:
                self.cancel_gain_focus()
                self.nvda.run_queue()
        self.assertEqual((len(self.queued("focusRetaken")), len(self.limit_lines())), (5, 1))


class RepairAfterEveryFreeze(WebPage):
    """A11-1215: a repair that failed does not stop the next one, and a focus cut off from its document is found."""

    CUT_OFF = "the focus was cut off from its document in a freeze"
    NO_OBJECT = "the foreground window has no focus object after a freeze"

    def nvda_has_no_focus(self):
        self.page()
        self.nvda.focus = None

    def lose_the_focus_and_the_repair(self):
        """NVDA has no focus object, and the add-on's own repair has its `objectWithFocus` cancelled."""
        self.nvda_has_no_focus()
        self.nvda.cancel_object_with_focus = True
        self.freeze()
        self.assertEqual(([e["source"] for e in self.queued("focusRetaken")], self.nvda.queued_events), ([None], []))

    def assert_the_next_freeze_repairs_it(self):
        self.freeze()
        self.run_gain_focus()
        self.assertIsNotNone(self.nvda.focus.treeInterceptor)

    def test_a_repair_whose_question_was_cancelled_does_not_stop_the_next_one(self):
        self.lose_the_focus_and_the_repair()
        self.assert_the_next_freeze_repairs_it()

    def test_a_repair_that_failed_does_not_stop_one_for_the_next_window(self):
        self.lose_the_focus_and_the_repair()
        self.nvda.foreground = 2
        self.assert_the_next_freeze_repairs_it()

    def test_a_cancelled_repair_event_does_not_stop_the_next_one(self):
        self.nvda_has_no_focus()
        self.freeze()
        self.cancel_gain_focus()
        self.nvda.run_queue()  # the cancel itself asks for the next repair
        self.run_gain_focus()
        self.assertEqual((self.reasons(), self.nvda.focus.name), ([self.NO_OBJECT, "setting it was cancelled"], "Editor"))
        self.assertIsNotNone(self.nvda.focus.treeInterceptor)

    def test_a_cancelled_check_is_made_good_by_the_next_one(self):
        self.lose_the_document()
        self.nvda.cancel_object_with_focus = True
        self.freeze()
        self.assertEqual((self.reasons(), [e["where"] for e in self.queued("error")]), ([], ["focus"]))
        self.assert_the_next_freeze_repairs_it()

    def cut_the_focus_off(self):
        """NVDA takes the focus, and the question whether the document holds it is cancelled."""
        self.page()
        self.nvda.cancel_containment_of = self.nvda.real_focus
        self.nvda_takes_the_real_focus()
        self.assertIsNone(self.nvda.focus.treeInterceptor)
        self.assertEqual(len(self.nvda.interceptors), 1)

    def test_a_focus_cut_off_from_its_document_is_taken_again_with_no_desktop_step(self):
        self.cut_the_focus_off()
        self.freeze()
        self.assertEqual((self.reasons(), self.nvda.focus.name), ([self.CUT_OFF], "Editor"))
        self.run_gain_focus()
        self.assertIsNotNone(self.nvda.focus.treeInterceptor)
        self.assertNotIn("the focus's document is lost", " ".join(self.nvda.logged))

    def test_a_dead_document_is_not_one_the_focus_is_cut_off_from(self):
        self.cut_the_focus_off()
        self.nvda.interceptors[0].isAlive = False
        self.freeze()
        self.assertEqual((self.reasons(), self.nvda.queued_events), ([], []))

    def test_an_object_nvda_keeps_out_of_its_document_is_not_cut_off(self):
        self.page()
        self.nvda.real_focus = Node("EDITABLETEXT", "Cell", Node("APPLICATION", "Grid", self.paragraph))
        self.nvda_takes_the_real_focus()
        self.assertEqual((len(self.nvda.interceptors), self.nvda.focus.treeInterceptor), (1, None))
        self.freeze()
        self.assertEqual((self.reasons(), self.nvda.queued_events, self.queued("error")), ([], [], []))

    def test_the_check_waits_for_a_focus_that_is_on_its_way(self):
        self.cut_the_focus_off()
        obj = self.nvda.modules["api"].getDesktopObject().objectWithFocus()
        events = []

        def gain_focus():
            events.append(obj)
            self.nvda.pending_gain_focus = False
            self.nvda_takes_the_focus(obj)

        self.nvda.pending_gain_focus = True
        self.recover()  # the check is queued ahead of the event
        self.nvda.queue.append((gain_focus, (), {}))
        self.nvda.run_queue()
        self.assertEqual((len(events), self.reasons(), self.nvda.queued_events), (1, [], []))
        self.assertIsNotNone(self.nvda.focus.treeInterceptor)

    def test_the_check_still_looks_after_a_focus_that_repaired_nothing(self):
        self.cut_the_focus_off()
        self.nvda.pending_gain_focus = True
        self.recover()
        self.nvda.queue.append((setattr, (self.nvda, "pending_gain_focus", False), {}))  # it runs, and takes nothing
        self.nvda.run_queue()
        self.assertEqual(self.reasons(), [self.CUT_OFF])

    def test_while_a_repair_is_queued_no_second_one_is(self):
        self.page()
        self.nvda.cancel_focus = True
        for _ in range(2):
            with self.assertRaises(self.nvda.modules["exceptions"].CallCancelled):
                self.nvda_takes_the_real_focus()
        self.nvda.run_queue()
        self.assertEqual(len(self.queued("focusRetaken")), 1)

    def freeze_times(self, count):
        for _ in range(count):
            self.freeze()

    def test_the_repairs_for_one_window_are_limited_and_the_limit_is_logged_once(self):
        self.nvda_has_no_focus()
        self.freeze_times(7)
        self.assertEqual(self.reasons(), [self.NO_OBJECT] * 5)
        (line,) = self.limit_lines()
        self.assertIn("window 1", line)

    def test_a_focus_that_is_taken_starts_the_count_again(self):
        self.nvda_has_no_focus()
        self.freeze_times(6)
        self.nvda_takes_the_real_focus()
        self.nvda.focus = None
        self.freeze_times(6)
        self.assertEqual((len(self.reasons()), len(self.limit_lines())), (10, 2))

    def test_another_window_starts_the_count_again(self):
        self.nvda_has_no_focus()
        self.freeze_times(6)
        self.nvda.foreground = 2
        self.freeze_times(6)
        self.assertEqual((len(self.reasons()), len(self.limit_lines())), (10, 2))

    def test_a_clients_question_is_neither_limited_nor_counted(self):
        self.nvda_has_no_focus()
        for command_id in range(6):
            self.plugin._streamer._command(b'{"type":"focus","id":%d}' % command_id)
        self.nvda.run_queue()
        self.assertEqual(len(self.reasons()), 6)
        self.freeze_times(6)
        self.assertEqual(self.reasons().count(self.NO_OBJECT), 5)

    def test_a_window_with_no_focus_object_gets_one_answer_and_no_loop(self):
        self.nvda_has_no_focus()
        self.nvda.real_focus = None
        self.freeze()
        self.assertEqual((self.reasons(), self.nvda.queued_events), ([self.NO_OBJECT], []))


class AfterAHungApp(WebPage):
    """A11-1257: a check or a repair made while the app is hung sees only a window, and no recovery follows when it answers."""

    EDGE, STAND_IN = 1, 2

    def setUp(self):
        super().setUp()
        self.nvda.window_classes[self.STAND_IN] = "Ghost"

    def hang_with_the_stand_in_in_front(self):
        """The editor page, and then what Windows answers with while its app is hung: the stand-in window."""
        self.page()
        self.editor = self.nvda.real_focus
        self.nvda.foreground = self.STAND_IN
        self.nvda.real_focus = Obj("Edge (Not Responding)", "WINDOW", windowHandle=self.STAND_IN)

    def hang_with_its_own_window_in_front(self):
        self.page()
        self.editor = self.nvda.real_focus
        self.nvda.hung_windows.add(self.EDGE)
        self.nvda.real_focus = Obj("Edge", "WINDOW", windowHandle=self.EDGE)

    def answer(self):
        """The app answers: its own window is in front, and Windows has the focus in the page again."""
        self.nvda.hung_windows.clear()
        self.nvda.foreground, self.nvda.real_focus = self.EDGE, self.editor

    def look_for_a_while(self):
        """Lets the poll run many times. Returns how much focus work it left in NVDA's queue."""
        time.sleep(0.15)
        return self.queued_for_the_focus()

    def look_again(self):
        self.assertEqual(self.look_for_a_while(), 1, "the app answered and one check of the focus was not queued")
        self.nvda.run_queue()

    def assert_the_page_is_taken(self):
        self.run_gain_focus()
        self.assertEqual(self.nvda.focus.name, "Editor")
        self.assertIsNotNone(self.nvda.focus.treeInterceptor)

    def repair_while_hung(self):
        """A freeze, and the repair that takes the window the hung app is answered for with."""
        self.nvda.focus = None
        self.freeze()
        self.run_gain_focus()
        self.assertEqual(self.nvda.focus.role.name, "WINDOW")

    def test_a_repair_that_took_the_stand_in_window_is_made_good_once_the_app_answers(self):
        self.hang_with_the_stand_in_in_front()
        self.repair_while_hung()
        self.answer()
        self.look_again()
        self.assert_the_page_is_taken()

    def test_a_repair_that_took_the_apps_own_window_is_made_good_once_the_app_answers(self):
        self.hang_with_its_own_window_in_front()
        self.repair_while_hung()
        self.answer()
        self.look_again()
        self.assert_the_page_is_taken()

    def check_while_hung_that_finds_nothing(self):
        """NVDA's focus is the app's window already, so a check during the hang sees nothing wrong."""
        self.hang_with_its_own_window_in_front()
        self.nvda.focus = self.nvda.real_focus
        self.freeze()
        self.assertEqual(self.reasons(), [])

    def test_a_check_that_found_nothing_while_the_app_was_hung_is_made_again_once_it_answers(self):
        self.check_while_hung_that_finds_nothing()
        self.answer()
        self.look_again()
        self.assert_the_page_is_taken()

    def test_a_check_that_waited_for_a_focus_on_its_way_is_made_again_once_the_app_answers(self):
        self.hang_with_its_own_window_in_front()
        self.nvda.focus = self.nvda.real_focus
        self.nvda.pending_gain_focus = True
        self.recover()
        self.nvda.queue.append((setattr, (self.nvda, "pending_gain_focus", False), {}))
        self.nvda.run_queue()
        self.answer()
        self.look_again()
        self.assert_the_page_is_taken()

    def test_a_clients_question_during_a_hang_is_followed_by_a_check_once_the_app_answers(self):
        self.hang_with_its_own_window_in_front()
        self.plugin._streamer._command(b'{"type":"focus","id":1}')
        self.nvda.run_queue()
        self.run_gain_focus()
        self.answer()
        self.look_again()
        self.assert_the_page_is_taken()

    def assert_one_check_and_only_once_it_answers(self, hang):
        hang()
        self.nvda.focus = self.nvda.real_focus
        self.freeze()
        self.assertEqual(self.look_for_a_while(), 0)
        self.answer()
        self.look_again()
        self.assertEqual(self.look_for_a_while(), 0)

    def test_while_the_stand_in_stays_in_front_nothing_is_queued_and_one_check_is_once_it_goes(self):
        self.assert_one_check_and_only_once_it_answers(self.hang_with_the_stand_in_in_front)

    def test_while_its_own_window_stays_hung_nothing_is_queued_and_one_check_is_once_it_answers(self):
        self.assert_one_check_and_only_once_it_answers(self.hang_with_its_own_window_in_front)

    def test_with_no_foreground_window_the_wait_goes_on(self):
        self.check_while_hung_that_finds_nothing()
        self.nvda.foreground = 0
        self.assertEqual(self.look_for_a_while(), 0)
        self.answer()
        self.look_again()
        self.assert_the_page_is_taken()

    def test_an_app_that_answers_and_lost_nothing_gets_no_repair(self):
        self.page()
        self.nvda_takes_the_real_focus()
        self.nvda.hung_windows.add(self.EDGE)
        self.freeze()
        self.nvda.hung_windows.clear()
        self.look_again()
        self.assertEqual((self.reasons(), self.nvda.queued_events, self.queued("error")), ([], [], []))

    def test_a_freeze_in_an_app_that_answers_leaves_nothing_to_wait_for(self):
        self.page()
        self.nvda_takes_the_real_focus()
        self.freeze()
        self.nvda.foreground = self.EDGE + 2
        self.assertEqual(self.look_for_a_while(), 0)


class DeadDocument(PluginCase):
    """A11-1075: a document that is gone, which NVDA keeps until the focus moves, is not ready."""

    settings = '{"commands": true}'

    def reported(self, **state):
        """The `buffer` event of a focused virtual buffer in this state, and the mode and API of a `pong`."""
        buffer = self.nvda.modules["virtualBuffers"].VirtualBuffer()
        buffer.__dict__.update(state)
        self.nvda.focus.treeInterceptor = buffer
        count = len(self.queued("buffer"))
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer", count + 1)
        self.plugin._queue_ping(1)
        self.nvda.run_queue()
        event, pong = self.queued("buffer")[-1], self.queued("pong")[-1]
        return (event["state"], event["document"], event["mode"], event["api"]), (pong["mode"], pong["api"])

    def test_a_dead_document_is_none_with_no_mode_api_or_document(self):
        self.assertEqual(self.reported(), (("ready", 1, "browse", "virtualBuffer"), ("browse", "virtualBuffer")))
        self.assertEqual(self.reported(isAlive=False), (("none", None, None, None), (None, None)))

    def test_a_loading_document_is_still_loading(self):
        state, _ = self.reported(isAlive=True, isLoading=True, isReady=False)
        self.assertEqual(state, ("loading", 1, None, "virtualBuffer"))

    def test_a_dead_document_is_not_read_for_speech(self):
        buffer = self.nvda.modules["virtualBuffers"].VirtualBuffer()
        buffer.isAlive = False
        self.nvda.focus.treeInterceptor = self.nvda.caret = buffer
        self.assertIsNone(self.plugin._focused_buffer())


class LostFocus(PluginCase):
    def take_focus(self, obj):
        """As NVDA's `executeEvent` does: what `setFocusObject` raises is logged there, and the event is dropped."""
        try:
            return self.nvda.modules["api"].setFocusObject(obj)
        except self.nvda.modules["exceptions"].CallCancelled:
            return None

    def test_a_gain_focus_cancelled_every_time_is_taken_again_up_to_the_limit_and_logged(self):
        self.nvda.cancel_focus = True
        self.take_focus(self.nvda.real_focus)
        self.pump_until("focusRetaken")
        self.assertEqual(self.nvda.queued_events, [("gainFocus", self.nvda.real_focus)])
        for _ in range(8):
            self.take_focus(self.nvda.real_focus)  # cancelled again
            self.nvda.run_queue()
        self.assertEqual((len(self.nvda.queued_events), len(self.queued("focusRetaken"))), (5, 5))
        self.assertEqual(len([line for line in self.nvda.logged if "not taking the focus again" in line]), 1)

    def test_after_a_focus_is_taken_a_later_cancel_is_answered_again(self):
        for _ in range(2):
            self.nvda.cancel_focus = True
            self.take_focus(self.nvda.real_focus)
            self.nvda.run_queue()
            self.nvda.cancel_focus = False
            self.take_focus(self.nvda.real_focus)
        self.assertEqual(len(self.nvda.queued_events), 2)

    def test_after_a_freeze_the_focus_is_taken_again_only_if_the_foreground_window_has_none(self):
        watchdog = self.nvda.modules["watchdog"]
        for foreground, expected in ((1, 0), (2, 1)):
            self.nvda.focus.windowHandle, self.nvda.foreground = 1, foreground
            watchdog.isAttemptingRecovery = True
            time.sleep(0.05)
            watchdog.isAttemptingRecovery = False
            deadline = time.time() + 0.3
            while time.time() < deadline:
                self.nvda.run_queue()
                time.sleep(0.01)
            self.assertEqual(len(self.nvda.queued_events), expected)

    def recover_from_a_freeze(self):
        watchdog = self.nvda.modules["watchdog"]
        watchdog.isAttemptingRecovery = True
        time.sleep(0.05)
        watchdog.isAttemptingRecovery = False

    def test_after_a_freeze_with_no_focus_object_at_all_the_focus_is_taken_again(self):
        self.nvda.focus = None
        self.recover_from_a_freeze()
        self.pump_until("focusRetaken")
        self.assertEqual(self.nvda.queued_events, [("gainFocus", self.nvda.real_focus)])

    def test_an_error_while_looking_for_the_focus_is_sent_and_logged(self):
        def broken():
            raise OSError("no foreground window to ask")

        self.nvda.modules["winUser"].getForegroundWindow = broken
        self.recover_from_a_freeze()
        self.pump_until("error")
        (event,) = self.queued("error")
        self.assertEqual(event["where"], "focus")
        (line,) = self.nvda.warned
        self.assertIn("no foreground window to ask", line)

    def test_terminate_puts_nvdas_function_back(self):
        api = self.nvda.modules["api"]
        self.assertNotEqual(api.setFocusObject, self.nvda.set_focus)
        self.plugin.terminate()
        self.assertEqual(api.setFocusObject, self.nvda.set_focus)


class Mode(PluginCase):
    """The mode is read from NVDA's state on scriptDone, pong and buffer, never from a mode sound."""

    settings = '{"commands": true}'

    def load_document(self, **state):
        browse_document = self.nvda.modules["browseMode"].BrowseModeTreeInterceptor
        document = type("Buffer", (browse_document,), {"isLoading": False, "isReady": True, "passThrough": False, **state})()
        self.nvda.focus = self.nvda.caret = Obj("Editor", "EDITABLETEXT", ("FOCUSED",))
        self.nvda.focus.treeInterceptor = document
        return document

    def modes(self):
        """The mode each of the three events reports after one more key and one ping."""
        done, pongs = len(self.queued("scriptDone")), len(self.queued("pong"))
        self.press("f13", done + 1)
        self.plugin._streamer.on_ping(pongs + 1)
        self.pump_until("scriptDone", done + 1)
        self.pump_until("pong", pongs + 1)
        return self.queued("scriptDone")[-1]["mode"], self.queued("pong")[-1]["mode"]

    def test_a_new_document_whose_focus_is_an_editor_is_in_focus_mode_with_no_sound(self):
        self.load_document(passThrough=True)
        self.plugin.event_gainFocus(self.nvda.focus, lambda: None)
        self.pump_until("buffer")
        self.assertEqual(self.queued("buffer")[0]["mode"], "focus")
        self.assertEqual(self.modes(), ("focus", "focus"))
        self.assertEqual(self.queued("sound"), [])

    def test_the_mode_after_the_toggle_is_browse(self):
        document = self.load_document(passThrough=True)
        self.nvda.scripts["NVDA+space"] = lambda: setattr(document, "passThrough", False)
        self.press("NVDA+space", 1)
        self.pump_until("scriptDone")
        self.assertEqual(self.queued("scriptDone")[0]["mode"], "browse")

    def test_there_is_no_mode_without_a_ready_document(self):
        self.assertEqual(self.modes(), (None, None))  # no document
        self.load_document(isLoading=True, isReady=False, passThrough=True)
        self.assertEqual(self.modes(), (None, None))
        self.pump_until("buffer")  # the watch runs on the idle poll, which may come after the key and the ping
        self.assertEqual([e["mode"] for e in self.queued("buffer")], [None])

    def test_a_document_with_no_browse_mode_has_no_mode(self):
        # LibreOffice Writer's tree interceptor: ready, `passThrough` False, and no browse or focus mode to be in.
        self.nvda.focus.treeInterceptor = type("Compound", (), {"isReady": True, "passThrough": False})()
        self.assertEqual(self.modes(), (None, None))

    def test_a_document_that_cannot_be_read_has_no_mode_and_its_key_still_ends(self):
        self.load_document(passThrough=property(lambda self: 1 / 0))
        self.assertEqual(self.modes(), (None, None))
        self.assertIn("mode", {e["where"] for e in self.queued("error")})


class Commands(PluginCase):
    settings = '{"commands": true}'

    def test_a_silent_key_of_the_client_ends_in_script_done_then_settled(self):
        self.press("f13", 4)
        self.pump_until("idle")
        self.assertEqual([e["type"] for e in self.queued()][:3], ["gesture", "scriptDone", "settled"])

    def test_a_key_command_is_queued_on_nvdas_thread_and_emulated_with_its_id(self):
        self.plugin._streamer.on_command({"type": "key", "key": "tab", "id": 41})
        self.assertEqual(self.nvda.emulated, [])  # not run on the socket's thread
        self.nvda.run_queue()
        self.assertEqual([g.displayName for g in self.nvda.emulated], ["tab"])
        (event,) = self.queued("gesture")
        self.assertEqual(event["commandId"], 41)

    def test_a_key_command_carries_its_window_to_the_idle_of_its_step_only(self):
        self.plugin._streamer.on_command({"type": "key", "key": "tab", "id": 5, "settleMs": 40})
        self.pump_until("idle")
        self.assertEqual([e["settleMs"] for e in self.queued("idle")], [40])
        self.plugin._streamer.on_command({"type": "key", "key": "tab", "id": 6})
        self.pump_until("idle", 2)
        self.assertEqual([e["settleMs"] for e in self.queued("idle")], [40, 150])

    def test_a_handler_failing_while_a_clients_key_is_pending_does_not_name_that_key(self):
        self.press("tab", 7)
        func, args, kwargs = self.nvda.queue.pop(0)
        func(*args, **kwargs)  # the key is emulated; its marker is still queued
        self.plugin._guard("synthIndexReached", lambda: 1 / 0)
        self.assertEqual([e["commandId"] for e in self.queued("error")], [None])

    def test_a_ping_is_answered_from_nvdas_thread_so_a_frozen_one_does_not_answer(self):
        self.plugin._streamer.on_ping(12)
        self.assertEqual(self.queued("pong"), [])
        self.nvda.run_queue()
        self.assertEqual([e["id"] for e in self.queued("pong")], [12])

    def test_an_emulation_that_fails_has_no_script_done_and_leaves_no_key_behind(self):
        def boom(gesture):
            self.input_core.decide_executeGesture.decide(gesture=gesture)
            raise RuntimeError("no such key")

        self.nvda.on_emulate = boom
        self.press("tab", 8)
        self.nvda.run_queue()
        self.say("after")
        self.assertEqual(self.queued("scriptDone"), [])
        self.assertEqual(self.queued("error")[0]["commandId"], 8)
        self.assertEqual(self.queued("speech")[0]["trigger"], {"kind": "unknown"})

    def test_a_command_that_fails_names_its_id_and_does_not_mark_the_next_key(self):
        self.plugin._streamer.on_command({"type": "launch", "id": 2})
        self.nvda.run_queue()
        (error,) = self.queued("error")
        self.assertEqual(error["commandId"], 2)
        self.input_core.decide_executeGesture.decide(gesture=Gesture("a"))
        self.assertIsNone(self.queued("gesture")[0]["commandId"])

    def test_a_malformed_command_is_an_error_carrying_nothing_pressed(self):
        self.plugin._streamer.on_command({"type": "launch", "id": 2})
        self.nvda.run_queue()
        self.assertEqual(self.nvda.emulated, [])
        self.assertEqual(self.queued("error")[0]["where"], "command")


if __name__ == "__main__":
    unittest.main()
