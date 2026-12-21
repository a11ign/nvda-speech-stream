"""drive_compare.py on hand-written lists, steps and keys: the difference counts, the parts of a plan, and late utterances by page."""

import unittest

import compare
import drive_compare as dc
import report


def step(key, *texts):
    return {"g": key, "t": 0.0, "u": [{"p": t, "t": 0.0} for t in texts]}


class Lists(unittest.TestCase):
    def test_equal_changed_missing_and_extra_are_counted_separately(self):
        record = ["Home, link", "About us, link", "Contact the team, link", "Privacy, link"]
        rebuilt = ["Home, link", "About us, links", "Press, link", "Contact the team, link"]
        row = dc.list_difference(rebuilt, record)
        self.assertEqual((row["equal"], row["changed"], row["missing"], row["extra"]), (2, 1, 1, 1))
        self.assertEqual((row["record"], row["rebuilt"]), (4, 4))

    def test_identical_lists_are_all_equal(self):
        row = dc.list_difference(["a b", "c d"], ["a b", "c d"])
        self.assertEqual((row["equal"], row["changed"], row["missing"], row["extra"]), (2, 0, 0, 0))

    def test_the_end_of_a_sweep_and_a_silent_step_are_not_entries(self):
        steps = [step("h", "One, heading"), step("h", "Two, heading"), step("h", "no next heading"), step("h")]
        self.assertEqual(dc.first_texts(steps, {"h"}), ["One, heading", "Two, heading"])

    def test_utterances_after_the_first_are_counted_apart_because_guidepup_keeps_none_of_them(self):
        steps = [step("tab", "a"), step("tab", "b", "c", "d"), step("tab", "e", "f"), step("h", "x", "y")]
        self.assertEqual(dc.later_utterances(steps, {"tab"}), (2, 3))

    def test_a_sweep_is_read_in_the_direction_that_fits(self):
        steps = [step("shift+h", "Two, heading"), step("shift+h", "One, heading")]
        row, direction = dc.best_direction(steps, "h", ["Two, heading", "One, heading"])
        self.assertEqual((direction, row["equal"]), ("backward", 2))

    def test_the_rebuilt_lists_cover_the_read_through_the_focus_order_and_every_structure_list(self):
        record = {"capture": {"transcript": ["a b"], "interaction": {"focusOrder": ["c d"]},
                              **{"structure": {"headings": [], "links": [], "landmarks": [], "formFields": [], "graphics": [], "lists": [], "tableCells": [], "frames": []}}}}
        rows = dc.rebuilt_lists([step("downArrow", "a b"), step("NVDA+tab", "c d")], record)
        self.assertEqual(set(rows), {"transcript", "interaction.focusOrder", *dc.SWEEP_KEYS})
        self.assertEqual((rows["transcript"]["equal"], rows["interaction.focusOrder"]["equal"]), (1, 1))


class Parts(unittest.TestCase):
    def test_a_page_splits_into_read_through_letter_sweeps_and_tab_walk_each_from_its_anchor(self):
        keys = ["NVDA+upArrow", "escape", "control+home"] + ["downArrow"] * 3 + ["escape", "control+home", "h", "h", "shift+h", "escape", "control+home", "k", "k"] + ["tab", "NVDA+tab", "tab", "NVDA+tab"]
        parts = dc.split_parts(keys)
        self.assertEqual([p["name"] for p in parts], ["read-through", "letters-h", "letters-k", "tab-walk"])
        self.assertEqual(parts[0]["keys"][:3], ["NVDA+upArrow", "escape", "control+home"])
        self.assertEqual(parts[1]["keys"], ["escape", "control+home", "h", "h", "shift+h"])
        self.assertEqual(parts[3]["keys"], ["tab", "NVDA+tab", "tab", "NVDA+tab"])
        self.assertEqual([k for p in parts for k in p["keys"]], keys)  # nothing is dropped or reordered

    def test_a_letter_swept_twice_gets_two_parts_with_distinct_names(self):
        parts = dc.split_parts(["h", "k", "h"])
        self.assertEqual([p["name"] for p in parts], ["letters-h", "letters-k", "letters-h-2"])

    def test_keys_that_belong_to_no_kind_at_the_end_stay_with_the_last_part(self):
        parts = dc.split_parts(["tab", "escape"])
        self.assertEqual(parts[0]["keys"], ["tab", "escape"])

    def test_shift_tab_is_part_of_the_tab_walk_and_a_chord_with_shift_and_a_letter_is_a_letter(self):
        self.assertEqual(dc.key_class("shift+tab"), ("tabwalk", "tab"))
        self.assertEqual(dc.key_class("shift+H"), ("letter", "h"))
        self.assertEqual(dc.key_class("control+home"), (None, None))


def hello(wall=1766318400.0):
    return {"v": 1, "seq": 1, "t": 1000.0, "type": "hello", "nvda": "2026.1.1", "wallClock": wall}


def ev(seq, t, kind, **fields):
    return {"v": 1, "seq": seq, "t": 1000.0 + t, "type": kind, **fields}


class Late(unittest.TestCase):
    def session(self):
        """Two Tab steps 10 s apart. The first has a speech 300 ms after `settled`, which a 250 ms window misses."""
        return [hello(),
                ev(2, 0, "gesture", key="tab", isModifier=False, commandId=None), ev(3, 10, "speech", raw="['a']", text="a", source={}),
                ev(4, 20, "settled", after=2), ev(5, 320, "speech", raw="['b']", text="b", source={}),
                ev(6, 10000, "gesture", key="tab", isModifier=False, commandId=None), ev(7, 10010, "speech", raw="['c']", text="c", source={}),
                ev(8, 10020, "settled", after=6)]

    def test_a_late_utterance_belongs_to_the_page_whose_capture_holds_its_step(self):
        session = self.session()
        origin = compare.stream_time_of_day(session)(session[1])
        caps = [{"page": "18182", "status": "done", "start": origin - 1, "end": origin + 5, "record": None},
                {"page": "18117", "status": "done", "start": origin + 8, "end": origin + 15, "record": None}]
        late, outside = dc.late_by_page(caps, [session])
        self.assertEqual((late, outside), ({"18182": {"tab": 1}}, {}))

    def test_a_late_utterance_outside_every_capture_is_counted_apart_never_dropped(self):
        session = self.session()
        origin = compare.stream_time_of_day(session)(session[1])
        caps = [{"page": "18117", "status": "done", "start": origin + 8, "end": origin + 15, "record": None}]
        late, outside = dc.late_by_page(caps, [session])
        self.assertEqual((late, outside), ({}, {"tab": 1}))

    def test_the_window_decides_what_is_late(self):
        session = self.session()
        steps = report.steps_of(session)
        self.assertEqual(len(report.idle_with_window(steps[0], 250)[1]), 1)
        self.assertEqual(len(report.idle_with_window(steps[0], 500)[1]), 0)


if __name__ == "__main__":
    unittest.main()
