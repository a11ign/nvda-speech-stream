"""The order of events with `treeRecording` (A11-1296): keys, reads, changes and words, against stand-in NVDA modules."""

import unittest
from unittest import mock

from nvda_stubs import Node, Offsets, TextInfo, VirtualBuffer
from test_plugin import PluginCase

# The event types a reader of the order looks at, without the markers and timers between them.
ORDERED = ("rawKey", "gesture", "read", "bufferChange", "speech")


class OrderCase(PluginCase):
    settings = '{"commands": true, "treeRecording": true}'

    def setUp(self):
        super().setUp()
        self.numbered = []  # every event as it is numbered and queued, which a gathered `read` is only here
        enqueue = self.plugin._streamer._enqueue
        self.plugin._streamer._enqueue = lambda event: self.numbered.append(event) or enqueue(event)

    def load(self, *items, **traits):
        """A focused buffer in browse mode, which the caret is in."""
        buffer = VirtualBuffer(items or ("Search", "Trending"), **traits)
        self.nvda.focus.treeInterceptor = self.nvda.caret = buffer
        return buffer

    def hand(self, vk_code=9, pressed=True):
        return self.input_core.decide_handleRawKey.decide(vkCode=vk_code, scanCode=15, extended=False, pressed=pressed, injected=False)

    def read(self, buffer, start=0, end=6):
        return buffer.makeTextInfo(Offsets(start, end)).getTextWithFields()

    def flushed(self):
        """Every event of the order, once what was being gathered has its number."""
        with self.plugin._streamer._cv:
            self.plugin._streamer._end_run()
        return [event for event in self.numbered if event["type"] in ORDERED]

    def reads(self):
        return [event for event in self.flushed() if event["type"] == "read"]


class TheOrder(OrderCase):
    def test_the_hello_says_the_order_is_sent(self):
        self.assertIs(self.plugin._streamer.hello["eventOrder"], True)

    def test_a_key_a_read_a_change_and_a_word_come_out_in_the_order_they_happened_each_with_its_mode(self):
        buffer = self.load()
        self.plugin._mode()
        self.assertIs(self.hand(), True)  # the key goes on
        self.read(buffer)
        buffer.passThrough = True
        buffer._handleUpdate()
        self.say("Search")
        self.hand(pressed=False)
        events = self.flushed()
        self.assertEqual([(event["type"], event["mode"]) for event in events],
                         [("rawKey", "browse"), ("read", "browse"), ("bufferChange", "focus"), ("speech", "focus"), ("rawKey", "focus")])
        self.assertEqual([event["seq"] for event in events], sorted(event["seq"] for event in events))
        self.assertEqual([event["t"] for event in events], sorted(event["t"] for event in events))
        down = events[0]
        self.assertEqual((down["vkCode"], down["scanCode"], down["extended"], down["injected"], down["pressed"]), (9, 15, False, False, True))
        self.assertIs(events[-1]["pressed"], False)

    def test_a_change_is_not_held_back_behind_what_happened_after_it(self):
        buffer = self.load()
        buffer._handleUpdate()
        buffer._handleUpdate()  # within 20 ms of the first
        self.assertEqual([event["count"] for event in self.flushed() if event["type"] == "bufferChange"], [1, 2])

    def test_a_clients_key_has_its_gesture_and_no_up(self):
        self.load()
        self.nvda.scripts["h"] = lambda: self.say("Heading")
        self.press("h", 1)
        self.pump_until("scriptDone")
        events = self.flushed()
        self.assertEqual([event["type"] for event in events], ["gesture", "speech"])
        self.assertEqual([event["mode"] for event in events], ["browse", "browse"])

    def test_a_hand_pressed_keys_gesture_has_the_mode_last_read_and_asks_nothing(self):
        buffer = self.load()
        self.plugin._mode()
        buffer.passThrough = True
        self.press_by_hand("h")
        self.assertEqual(self.flushed()[-1]["mode"], "browse")

    def test_an_event_nvda_ran_says_the_mode(self):
        self.load()
        self.plugin.event_nameChange(self.nvda.focus, lambda: None)
        self.assertEqual(self.queued("event")[0]["mode"], "browse")


class Reads(OrderCase):
    def test_text_fields_and_a_search_are_each_said_with_their_document_and_range(self):
        buffer = self.load("Search", "Trending", places=[(0, 6, None), (6, 14, None)])
        self.plugin._mode()
        buffer._handleUpdate()
        self.assertEqual(buffer.makeTextInfo(Offsets(0, 6)).text, "Search")  # NVDA's own answer is unchanged
        self.read(buffer, 6, 14)
        found = list(buffer._iterNodesByAttribs({}, pos=buffer.makeTextInfo(Offsets(0, 0))))
        self.assertEqual(len(found), 1)
        said = [(event["kind"], event["document"], event["changes"], event["start"], event["end"], event["count"]) for event in self.reads()]
        self.assertEqual(said, [("text", 1, 1, 0, 6, 1), ("fields", 1, 1, 6, 14, 1), ("search", 1, 1, 0, 14, 2)])
        self.assertTrue(all(isinstance(event["ms"], float) for event in self.reads()))

    def test_a_search_backwards_covers_from_what_it_found_to_where_it_began(self):
        buffer = self.load("Search", "Trending", places=[(0, 6, None), (6, 14, None)])
        next(buffer._iterNodesByAttribs({}, direction="previous", pos=buffer.makeTextInfo(Offsets(14, 14))))
        next(buffer._iterNodesByAttribs({}, direction="previous", pos=buffer.makeTextInfo(Offsets(6, 6))))
        (search,) = self.reads()
        self.assertEqual((search["start"], search["end"], search["count"]), (0, 14, 2))

    def test_one_step_back_reaches_to_where_it_began_past_what_it_found(self):
        buffer = self.load("Search", "Trending", places=[(0, 6, None)])
        next(buffer._iterNodesByAttribs({}, direction="previous", pos=buffer.makeTextInfo(Offsets(14, 14))))
        (search,) = self.reads()
        self.assertEqual((search["start"], search["end"]), (0, 14))

    def test_a_read_nvda_makes_inside_another_is_part_of_it(self):
        buffer = self.load()
        buffer.header_cell = (0, 6)
        self.read(buffer, 6, 14)
        self.assertEqual([(event["kind"], event["start"], event["end"], event["count"]) for event in self.reads()], [("fields", 6, 14, 1)])

    def test_the_sender_taking_what_is_queued_does_not_part_a_run_of_reads(self):
        buffer, streamer = self.load(), self.plugin._streamer
        with streamer._cv:  # the sender's own thread waits while this holds
            self.say("before")
            self.read(buffer)
            streamer._take()
            self.read(buffer)
        self.assertEqual([event["count"] for event in self.reads()], [2])

    def test_reads_nothing_follows_are_sent_once_there_is_nothing_else_to_send(self):
        streamer = self.plugin._streamer
        with streamer._cv, mock.patch.object(streamer._cv, "wait"):  # held, so the sender's own thread waits
            streamer._queue.clear()
            self.read(self.load())
            batch, _ = streamer._take()
        self.assertEqual([event["type"] for event in batch if event["type"] == "read"], ["read"])

    def test_a_search_from_the_top_that_finds_nothing_is_said(self):
        buffer = self.load()
        self.assertEqual(list(buffer._iterNodesByAttribs({})), [])
        (search,) = self.reads()
        self.assertEqual((search["start"], search["end"], search["count"]), (None, None, 1))

    def test_like_reads_with_nothing_between_are_one_event_that_covers_them(self):
        buffer = self.load()
        self.read(buffer, 6, 14)
        self.read(buffer, 0, 6)
        self.read(buffer, 2, 4)
        (read,) = self.reads()
        self.assertEqual((read["start"], read["end"], read["count"]), (0, 14, 3))

    def test_anything_between_two_reads_parts_them(self):
        buffer = self.load()
        self.read(buffer)
        self.say("Search")
        self.read(buffer)
        self.assertEqual([event["type"] for event in self.flushed()], ["read", "speech", "read"])

    def test_a_change_of_the_buffer_between_two_reads_parts_them(self):
        buffer = self.load()
        self.read(buffer)
        self.plugin._document_of(buffer).counted()
        self.read(buffer)
        self.assertEqual([event["changes"] for event in self.reads()], [0, 1])

    def test_past_the_bound_reads_are_left_out_and_counted_on_the_next_speech_once(self):
        buffer = self.load()
        with mock.patch.object(self.module.stream, "MAX_READ_EVENTS", 1):
            self.read(buffer)
            self.say("one")
            self.read(buffer)
            self.read(buffer)
            self.say("two")
            self.say("three")
        self.assertEqual(len(self.reads()), 1)
        self.assertEqual([event["source"]["tree"]["readsCut"] for event in self.queued("speech")], [0, 2, 0])

    def test_the_add_ons_own_reads_are_not_nvdas(self):
        self.load("Search\n", "Trending", places=[(0, 7, mock.Mock(width=0, height=0))])
        self.plugin._send_near(1)
        self.assertEqual(self.reads(), [])

    def test_a_read_that_raises_raises_as_before_and_is_not_said(self):
        buffer = self.load()
        info = buffer.makeTextInfo(Offsets(0, 6))
        with mock.patch.object(TextInfo, "items_in", side_effect=OSError("rpc")):
            with self.assertRaises(OSError):
                info.getTextWithFields()
        self.assertEqual(self.reads(), [])


class ABufferBeingRecordedToo(OrderCase):
    settings = '{"commands": true, "treeRecording": true, "bufferRecording": true}'

    def test_what_buffer_recording_reads_is_not_nvdas_either(self):
        buffer = self.load()
        self.press("control+home", 1)
        self.press("downArrow", 2)
        self.nvda.run_queue()
        buffer.items = ["Search", "Changed"]
        buffer._handleUpdate()
        self.assertEqual(self.reads(), [])


class TheOrderOff(OrderCase):
    settings = '{"commands": true, "bufferRecording": true}'

    def test_nothing_is_hooked_nothing_is_wrapped_and_no_new_event_or_field_is_sent(self):
        self.assertNotIn("eventOrder", self.plugin._streamer.hello)
        self.assertEqual(self.input_core.decide_handleRawKey.handlers, [])
        for name in ("_getTextRange", "_getFieldsInRange"):
            self.assertEqual(getattr(TextInfo, name).__module__, "nvda_stubs")
        self.assertEqual(VirtualBuffer._iterNodesByAttribs.__module__, "nvda_stubs")
        buffer = self.load()
        self.read(buffer)
        buffer._handleUpdate()
        self.press_by_hand("h").executeScript(lambda: self.say("Heading"))
        self.plugin.event_nameChange(self.nvda.focus, lambda: None)
        events = self.flushed()
        self.assertEqual({event["type"] for event in events} - {"gesture", "speech", "bufferChange"}, set())
        self.assertFalse([event for event in self.queued() if "mode" in event and event["type"] in ("gesture", "speech", "bufferChange", "event")])


class TheHooksComeOff(OrderCase):
    def test_terminate_leaves_nvda_as_it_found_it(self):
        self.plugin.terminate()
        self.assertEqual(self.input_core.decide_handleRawKey.handlers, [])
        for owner, name in ((TextInfo, "_getTextRange"), (TextInfo, "_getFieldsInRange"), (VirtualBuffer, "_iterNodesByAttribs")):
            self.assertEqual(getattr(owner, name).__module__, "nvda_stubs")


if __name__ == "__main__":
    unittest.main()
