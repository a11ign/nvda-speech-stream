"""The setting `treeRecording` (A11-1139): the buffer's markup and the focus chain on speech, against stand-in NVDA modules."""

import base64
import importlib.util
import socket
import time
import unittest
import zlib
from pathlib import Path
from unittest import mock

from nvda_stubs import Gesture, Obj, VirtualBuffer
from test_plugin import PluginCase

SPEC = importlib.util.spec_from_file_location("nvda_tree", Path(__file__).resolve().parent / "globalPlugins" / "nvdaSpeechStream" / "tree.py")
tree = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tree)


def unpack(record):
    return zlib.decompress(base64.b64decode(record["packed"])).decode("utf-8", "surrogatepass")


class Clock:
    def __init__(self, step=0.0):
        self.now, self.step = 0.0, step

    def __call__(self):
        self.now += self.step
        return self.now


class Numbering(unittest.TestCase):
    def setUp(self):
        self.buffers = tree.Buffers(Clock(2.0))
        self.kept = tree.Kept()
        self.reads = []

    def number(self, key, markup="<a/>", kept=None):
        return self.buffers.number_of(1, kept or self.kept, key, lambda: self.reads.append(key) or markup)

    def test_a_buffer_is_read_once_until_its_key_differs(self):
        self.assertEqual([self.number("a"), self.number("a"), self.number("b"), self.number("b")], [1, 1, 2, 2])
        self.assertEqual(self.reads, ["a", "b"])

    def test_each_is_sent_once_with_its_markup_packed_its_size_and_its_cost(self):
        self.number("a", "<t>é\ud800</t>")
        (record,), cut = self.buffers.take()
        self.assertEqual(unpack(record), "<t>é\ud800</t>")
        self.assertEqual((record["number"], record["document"], record["bytes"]), (1, 1, 12))
        self.assertEqual((record["readMs"], record["packMs"]), (2.0, 2.0))
        self.assertEqual(cut, {"documentFull": 0, "sessionFull": 0})
        self.assertEqual(self.buffers.take()[0], [])

    def test_a_document_keeps_no_more_than_its_bound_and_another_document_still_does(self):
        with mock.patch.object(tree, "MAX_BUFFERS", 2):
            self.assertEqual([self.number(key) for key in "abcc"], [1, 2, None, None])
            self.assertEqual(self.number("z", kept=tree.Kept()), 3)
        self.assertEqual(self.reads, ["a", "b", "z"])  # past the bound nothing is read
        self.assertEqual(self.buffers.take()[1], {"documentFull": 1, "sessionFull": 0})
        self.assertEqual(self.buffers.take()[1], {"documentFull": 0, "sessionFull": 0})  # counted since the last take

    def test_a_buffer_that_would_pass_the_sessions_bound_is_left_out_and_counted(self):
        self.number("a")
        size = len(self.buffers.take()[0][0]["packed"])
        with mock.patch.object(tree, "MAX_PACKED", size * 2 - 1):
            self.assertEqual((self.number("b"), self.number("b")), (None, None))
        buffers, cut = self.buffers.take()
        self.assertEqual((buffers, cut["sessionFull"]), ([], 1))
        self.assertEqual(self.reads, ["a", "b"])

    def test_once_the_sessions_bound_is_spent_nothing_more_is_read(self):
        self.number("a")
        size = len(self.buffers.take()[0][0]["packed"])
        with mock.patch.object(tree, "MAX_PACKED", size):
            self.assertIsNone(self.number("b"))
        self.assertEqual(self.reads, ["a"])
        self.assertEqual(self.buffers.take()[1]["sessionFull"], 1)

    def test_a_buffer_that_exactly_fills_the_session_is_kept(self):
        self.number("a")
        size = len(self.buffers.take()[0][0]["packed"])
        with mock.patch.object(tree, "MAX_PACKED", size * 2):
            self.assertEqual(self.number("b"), 2)

    def test_after_a_client_joins_the_same_buffer_is_read_and_sent_again(self):
        self.number("a")
        self.buffers.take()
        self.buffers.forget()
        self.assertEqual((self.number("a"), self.number("a")), (2, 2))
        self.assertEqual([each["number"] for each in self.buffers.take()[0]], [2])

    def test_a_read_that_fails_is_asked_again(self):
        def fail():
            raise OSError("rpc")

        with self.assertRaises(OSError):
            self.buffers.number_of(1, self.kept, "a", fail)
        self.assertEqual(self.number("a"), 1)


class Completeness(unittest.TestCase):
    """A11-1296: no buffer of the size A11-1139 lost is left out, and one that is says which bound did it."""

    def setUp(self):
        self.buffers = tree.Buffers(Clock())
        self.kept = tree.Kept()

    def number(self, key):
        return self.buffers.number_of(1, self.kept, key, lambda: "<a>%s</a>" % key)

    def test_a_document_sends_512_different_buffers_and_names_the_513th_left_out(self):
        numbers = [self.number(key) for key in range(512)]
        self.assertEqual((self.number(512), self.kept.cut), (None, "documentFull"))
        sent, cut = self.buffers.take()
        self.assertEqual([each["number"] for each in sent], numbers)
        self.assertEqual((len(sent), cut), (512, {"documentFull": 1, "sessionFull": 0}))

    def test_past_a_documents_bound_the_bound_is_named_and_a_state_read_again_names_it_again(self):
        with mock.patch.object(tree, "MAX_BUFFERS", 1):
            self.number("a")
            self.assertIsNone(self.kept.cut)
            for _ in range(2):
                self.assertEqual((self.number("b"), self.kept.cut), (None, "documentFull"))

    def test_past_the_sessions_bound_the_bound_is_named_before_and_after_packing(self):
        self.number("a")
        size = len(self.buffers.take()[0][0]["packed"])
        for bound in (size, size * 2 - 1):  # spent already, and passed by this one once it is packed
            with self.subTest(bound=bound), mock.patch.object(tree, "MAX_PACKED", bound):
                self.assertEqual((self.number(bound), self.kept.cut), (None, "sessionFull"))
        self.assertEqual(self.buffers.take()[1]["sessionFull"], 2)
        self.assertEqual((self.number("c"), self.kept.cut), (3 - 1, None))


class Chain(unittest.TestCase):
    def test_the_objects_are_read_until_the_time_is_spent_and_the_rest_are_counted(self):
        clock = Clock()

        def read(obj):
            clock.now += tree.FOCUS_MS / 2
            return obj

        self.assertEqual(tree.read_chain("abcd", read, clock), {"objects": ["a", "b"], "omitted": 2, "ms": tree.FOCUS_MS})

    def test_which_speech_comes_with_the_chain(self):
        asked = [
            tree.asks_for_focus(trigger) for trigger in (
                {"kind": "event", "name": "gainFocus"}, {"kind": "event", "name": "focusEntered"},
                {"kind": "key", "key": "NVDA+tab"}, {"kind": "key", "key": "tab+nvda"},
                {"kind": "event", "name": "liveRegionChange"}, {"kind": "key", "key": "tab"},
                {"kind": "key", "key": "NVDA+shift+tab"}, {"kind": "unknown"},
            )
        ]
        self.assertEqual(asked, [True, True, True, True, False, False, False, False])


class Relation:
    def __init__(self, relationType, *ids):
        self.relationType, self.nTargets, self._ids = relationType, len(ids), ids

    def target(self, index):
        if self._ids[index] is None:
            raise OSError("gone")
        return type("Target", (), {"uniqueID": self._ids[index]})()


class Accessible:
    """A browser's IAccessible2: what it answers for one child."""

    attributes, uniqueID, states = "tag:a;", -7, 4

    def role(self):
        return 30

    def accRole(self, child):
        return 30

    def accState(self, child):
        return 0x100000

    def accName(self, child):
        return "Home"

    def accValue(self, child):
        return "https://example.test/"

    def accDescription(self, child):
        raise OSError("no description")

    def accKeyboardShortcut(self, child):
        return None

    def accLocation(self, child):
        return (1, 2, 3, 4)


class TextInterface:
    nCharacters, caretOffset, nSelections = 4, 2, 1
    Selection = [(1, 3)]

    def text(self, start, end):
        return "Home"[start:end]


class FocusObj(Obj):
    """A focus object with the raw interfaces NVDA's IAccessible object holds."""

    IAccessibleChildID = 0

    def __init__(self, name, role="LINK", relations=(), text=True):
        super().__init__(name, role)
        self.IAccessibleObject, self._IA2Relations = Accessible(), list(relations)
        if text:
            self.IAccessibleTextObject = TextInterface()


class AnObject(unittest.TestCase):
    def test_what_the_browser_answers_is_kept_raw_and_a_question_it_cannot_answer_does_not_stop_the_rest(self):
        obj = FocusObj("Home", relations=[Relation("labelledBy", 5, None), Relation("details")])
        answer = tree.read_object(obj, lambda target: target)
        self.assertIn("no description", answer["errors"].pop("description"))
        self.assertEqual(answer.pop("errors"), {})
        self.assertEqual(answer["relations"][0]["targets"][0], {"uniqueID": 5})
        self.assertIn("gone", answer["relations"][0]["targets"][1]["errors"]["uniqueID"])
        self.assertEqual(answer.pop("relations")[1], {"type": "details", "count": 0, "targets": []})
        self.assertEqual(answer, {
            "msaaRole": 30, "msaaStates": 0x100000, "name": "Home", "value": "https://example.test/", "shortcut": None,
            "location": [1, 2, 3, 4], "ia2Role": 30, "ia2States": 4, "attributes": "tag:a;", "uniqueID": -7,
            "text": {"length": 4, "text": "Home", "caret": 2, "selections": [[1, 3]]},
        })

    def test_long_text_and_many_targets_are_cut_and_say_how_long_they_were(self):
        obj = FocusObj("Home", relations=[Relation("controllerFor", *range(12))])
        with mock.patch.object(tree, "MAX_FOCUS_TEXT", 2):
            answer = tree.read_object(obj, lambda target: target)
        self.assertEqual((answer["text"]["length"], answer["text"]["text"]), (4, "Ho"))
        (relation,) = answer["relations"]
        self.assertEqual((relation["count"], len(relation["targets"])), (12, tree.MAX_TARGETS))

    def test_an_object_with_no_text_interface_or_no_accessible_at_all(self):
        self.assertNotIn("text", tree.read_object(FocusObj("Home", text=False), lambda target: target))
        self.assertIn("object", tree.read_object(Obj("window"), lambda target: target)["errors"])


class TreeCase(PluginCase):
    settings = '{"commands": true, "treeRecording": true}'

    def load(self, *items, caret=0):
        """A focused buffer, which the caret is in."""
        buffer = VirtualBuffer(items or ("Search", "Trending"), caret)
        self.nvda.focus.treeInterceptor = self.nvda.caret = buffer
        return buffer

    def key(self, name, command_id, script):
        self.nvda.scripts[name] = script
        self.press(name, command_id)
        self.pump_until("scriptDone", len(self.queued("scriptDone")) + 1)

    def sources(self):
        return [event["source"] for event in self.queued("speech")]


class TreeOff(PluginCase):
    settings = '{"commands": true}'

    def test_off_by_default_nothing_is_read_and_speech_is_as_before(self):
        buffer = VirtualBuffer()
        reads = []
        buffer.makeTextInfo = reads.append
        self.nvda.focus = FocusObj("Home")
        self.nvda.focus.treeInterceptor, self.nvda.caret = buffer, self.nvda.focus
        self.plugin.event_gainFocus(self.nvda.focus, lambda: self.say("Home"))
        self.nvda.scripts["h"] = lambda: self.say("Heading")
        self.press("h", 1)
        self.pump_until("scriptDone")
        self.assertEqual((reads, buffer.markup_reads), ([], 0))
        for event in self.queued("speech"):
            self.assertEqual(set(event["source"]) - {"how", "role", "states", "name", "ms"}, set())


class TreeOnSpeech(TreeCase):
    def test_a_buffer_is_sent_once_and_read_again_only_after_a_change(self):
        buffer = self.load("Search", "Trending", caret=6)
        self.say("Search")
        self.say("Search")
        first, again = self.sources()
        (record,) = first["tree"]["buffers"]
        self.assertEqual(unpack(record), "<control>SearchTrending</control>")
        self.assertEqual(again["tree"]["buffers"], [])
        self.assertEqual(buffer.markup_reads, 1)
        state = first["tree"]["now"]
        self.assertEqual(
            {name: state[name] for name in ("buffer", "document", "changes", "offset", "docHandle", "rootID")},
            {"buffer": record["number"], "document": record["document"], "changes": 0, "offset": 6, "docHandle": 1, "rootID": -1},
        )
        self.assertEqual(again["tree"]["now"]["buffer"], record["number"])
        self.assertIsInstance(state["ms"], float)

        buffer.items = ["Sign up"]
        buffer._handleUpdate()
        self.say("Sign up")
        after = self.sources()[-1]["tree"]
        self.assertEqual([unpack(record) for record in after["buffers"]], ["<control>Sign up</control>"])
        self.assertEqual((after["now"]["changes"], after["now"]["buffer"]), (1, after["buffers"][0]["number"]))

    def test_a_change_that_leaves_the_length_as_it_was_is_read_once_nvda_has_counted_it(self):
        buffer = self.load("Price 1")
        self.say("Price 1")
        buffer.items = ["Price 2"]
        buffer._handleUpdate()
        self.say("Price 2")
        self.assertEqual([unpack(record) for record in self.sources()[-1]["tree"]["buffers"]], ["<control>Price 2</control>"])

    def test_a_buffer_loaded_again_is_read_although_no_change_was_counted(self):
        buffer = self.load()
        self.say("Search")
        buffer.items = ["New page"]
        self.say("New page")
        self.assertEqual([unpack(record) for record in self.sources()[-1]["tree"]["buffers"]], ["<control>New page</control>"])

    def test_the_buffer_before_the_key_and_the_one_at_the_speech_are_told_apart(self):
        buffer = self.load("Menu", caret=2)

        def script():
            buffer.items, buffer.caret = ["Menu", "Open"], 4
            buffer._handleUpdate()
            self.say("Open")

        self.key("enter", 1, script)
        record = self.sources()[0]["tree"]
        (gesture,) = self.queued("gesture")
        before, now = record["before"], record["now"]
        self.assertEqual((before["changes"], before["offset"], before["key"]), (0, 2, gesture["seq"]))
        self.assertEqual((now["changes"], now["offset"]), (1, 4))
        texts = {each["number"]: unpack(each) for each in record["buffers"]}
        self.assertEqual((texts[before["buffer"]], texts[now["buffer"]]), ("<control>Menu</control>", "<control>MenuOpen</control>"))

    def test_a_silent_keys_buffer_travels_with_the_next_speech(self):
        buffer = self.load("First")
        self.key("f13", 1, lambda: None)
        buffer.items = ["Second"]
        buffer._handleUpdate()
        self.key("h", 2, lambda: self.say("Second"))
        record = self.sources()[0]["tree"]
        self.assertEqual([unpack(each) for each in record["buffers"]], ["<control>First</control>", "<control>Second</control>"])

    def test_a_hand_pressed_keys_script_has_its_before_too(self):
        self.load("Menu")
        self.press_by_hand("h").executeScript(lambda: self.say("Menu"))
        self.assertEqual(self.sources()[0]["tree"]["before"]["changes"], 0)

    def test_speech_after_the_script_keeps_the_keys_before_and_a_key_without_a_script_drops_it(self):
        self.load("Menu")
        self.key("tab", 1, lambda: None)
        self.say("Home")
        self.press_by_hand("x")  # no script runs for it
        self.say("Later")
        first, later = self.sources()
        self.assertEqual(first["tree"]["before"]["changes"], 0)
        self.assertIsNone(later["tree"]["before"])

    def test_a_modifier_leaves_the_before_of_the_key_it_follows(self):
        buffer = self.load("Menu")
        self.key("tab", 1, lambda: None)
        buffer._handleUpdate()  # a modifier's script that read the buffer itself would now find one change
        with mock.patch.object(Gesture, "isModifier", True):  # a client's: NVDA's script for it is marked too
            self.key("shift", 2, lambda: self.say("Home"))
        self.assertEqual(self.sources()[0]["tree"]["before"]["changes"], 0)

    def test_with_no_ready_buffer_there_is_no_state(self):
        self.say("Clock")
        self.assertEqual(self.sources()[0]["tree"], {"before": None, "now": None, "buffers": [], "cut": {"documentFull": 0, "sessionFull": 0}, "readsCut": 0})

    def test_a_read_that_fails_is_said_and_speech_goes_on(self):
        buffer = self.load()

        def fail(*args):
            raise OSError("rpc failed")

        self.nvda.modules["NVDAHelper.localLib"].VBuf_getTextInRange = fail
        self.key("h", 1, lambda: self.say("Search"))
        (event,) = self.queued("speech")
        self.assertEqual(event["text"], "Search")
        self.assertIn("rpc failed", event["source"]["tree"]["now"]["error"])
        self.assertIn("rpc failed", event["source"]["tree"]["before"]["error"])
        self.assertEqual(buffer.markup_reads, 0)


class AStateLeftOut(TreeCase):
    def test_it_names_the_bound_beside_its_document_and_changes(self):
        buffer = self.load("Menu")
        with mock.patch.object(self.module.tree, "MAX_BUFFERS", 1):
            self.say("Menu")
            buffer._handleUpdate()
            self.say("Menu")
            self.say("Menu")
        first, second, third = (source["tree"]["now"] for source in self.sources())
        self.assertNotIn("cut", first)
        for state in (second, third):
            self.assertEqual((state["buffer"], state["cut"], state["document"], state["changes"]), (None, "documentFull", first["document"], 1))


class AClientJoining(TreeCase):
    def join(self):
        """A client connects and shows its token, as the worker's does."""
        client = socket.create_connection(("127.0.0.1", self.plugin._streamer.port), timeout=3)
        self.addCleanup(client.close)
        client.sendall(b'{"type":"auth","token":"t"}\n')
        self.assertIn(b"hello", client.recv(4096))  # the hello is sent before the client is registered
        deadline = time.time() + 3
        while time.time() < deadline and not self.plugin._streamer._clients:
            time.sleep(0.01)
        time.sleep(0.05)
        return self.plugin._streamer._clients[-1]

    settings = '{"commands": true, "treeRecording": true, "token": "t", "port": 0}'

    def test_it_is_sent_the_buffer_again_and_is_given_longer_to_take_an_event(self):
        self.load("Menu")
        self.say("Menu")
        registered = self.join()
        self.say("Menu")
        first, later = self.sources()
        self.assertEqual([unpack(each) for each in later["tree"]["buffers"]], ["<control>Menu</control>"])
        self.assertNotEqual(later["tree"]["now"]["buffer"], first["tree"]["now"]["buffer"])
        self.assertEqual(registered.gettimeout(), 5.0)


class AClientWithTheRecordingOff(PluginCase):
    settings = '{"token": "t", "port": 0}'
    join = AClientJoining.join

    def test_it_is_given_as_long_as_before(self):
        self.assertEqual(self.join().gettimeout(), 0.5)


class FocusOnSpeech(TreeCase):
    def focus(self, obj, *ancestors):
        self.nvda.focus, self.nvda.ancestors = obj, list(ancestors)

    def test_a_focus_events_speech_holds_the_focus_and_its_ancestors_up_to_the_outermost_document(self):
        window, page = FocusObj("window", "WINDOW"), FocusObj("page", "DOCUMENT")
        frame, inner = FocusObj("frame", "FRAME"), FocusObj("inner", "DOCUMENT")
        link = FocusObj("Home")
        self.focus(link, window, page, frame, inner)
        self.plugin.event_gainFocus(link, lambda: self.say("Home"))
        (source,) = self.sources()
        chain = source["focus"]
        self.assertEqual([each["name"] for each in chain["objects"]], ["Home"] * 4)  # link, inner, frame, page: not the window. The fake browser names all alike
        self.assertEqual(chain["omitted"], 0)
        self.assertIsInstance(chain["ms"], float)

    def test_a_chain_with_no_document_is_read_whole(self):
        self.focus(FocusObj("Address", "EDITABLETEXT"), FocusObj("window", "WINDOW"))
        self.plugin.event_focusEntered(self.nvda.focus, lambda: self.say("Address"))
        self.assertEqual(len(self.sources()[0]["focus"]["objects"]), 2)

    def test_nvda_tab_has_the_chain_and_a_tab_has_none(self):
        self.focus(FocusObj("Home"))
        self.press_by_hand("NVDA+tab").executeScript(lambda: self.say("Home link"))
        self.press_by_hand("tab").executeScript(lambda: self.say("Home link"))
        report, tab = self.sources()
        self.assertEqual(len(report["focus"]["objects"]), 1)
        self.assertNotIn("focus", tab)

    def test_a_chain_that_cannot_be_read_does_not_stop_speech_or_the_tree(self):
        self.load()
        self.nvda.modules["api"].getFocusAncestors = mock.Mock(side_effect=RuntimeError("gone"))
        self.plugin.event_gainFocus(self.nvda.focus, lambda: self.say("Home"))
        (source,) = self.sources()
        self.assertNotIn("focus", source)
        self.assertEqual(len(source["tree"]["buffers"]), 1)

    def test_an_ancestor_whose_role_cannot_be_read_does_not_lose_the_chain(self):
        class Dead(Obj):
            def __init__(self):
                pass

            @property
            def role(self):
                raise RuntimeError("dead")

        link, page = FocusObj("Home"), FocusObj("page", "DOCUMENT")
        self.focus(link, page, Dead())
        self.plugin.event_gainFocus(link, lambda: self.say("Home"))
        self.assertEqual(len(self.sources()[0]["focus"]["objects"]), 3)


if __name__ == "__main__":
    unittest.main()
