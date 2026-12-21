"""attribution.py on hand-written stream events."""

import collections
import unittest

import attribution


def gesture(t, key, modifier=False):
    return {"t": t, "type": "gesture", "key": key, "isModifier": modifier}


def settled(t):
    return {"t": t, "type": "settled"}


def key_speech(t, key, text="said"):
    return {"t": t, "type": "speech", "raw": "['%s']" % text, "trigger": {"kind": "key", "key": key}}


def event_speech(t, text="focused"):
    return {"t": t, "type": "speech", "raw": "['%s']" % text, "trigger": {"kind": "event", "name": "gainFocus"}}


def measure(events):
    total = collections.defaultdict(collections.Counter)
    steps = attribution.steps_of_capture(events)
    return total, attribution.measure_capture(steps, total)


class Kinds(unittest.TestCase):
    def test_each_key_of_the_captures_has_the_plans_kind(self):
        kinds = {key: attribution.kind_of(key) for key in ("downArrow", "shift+k", "shift+tab", "enter", "NVDA+f5", "NVDA+tab", "control+home", "escape", "5")}
        self.assertEqual(kinds, {"downArrow": "arrows", "shift+k": "letters", "shift+tab": "tab", "enter": "enter or space", "NVDA+f5": "page load",
                                 "NVDA+tab": "NVDA commands", "control+home": "NVDA commands", "escape": "NVDA commands", "5": "typed text"})


class Marker(unittest.TestCase):
    def test_script_speech_after_the_first_settled_shows_the_stand_in_is_not_the_marker(self):
        total, share = measure([gesture(0, "downArrow"), settled(10), key_speech(20, "downArrow")])
        self.assertEqual(total["arrows"]["script_speech_after_first_settled"], 1)
        self.assertEqual((share["first_settled_share"], share["by_trigger_share"]), (0.0, 1.0))

    def test_tab_and_a_step_with_event_speech_do_not_end_at_the_marker_by_trigger(self):
        total, share = measure([gesture(0, "tab"), settled(10), gesture(100, "k"), event_speech(110)])
        self.assertEqual(share["by_trigger_share"], 0.0)


class Attribution(unittest.TestCase):
    def test_late_speech_of_a_tab_goes_back_to_the_tab(self):
        total, _ = measure([gesture(0, "tab"), gesture(100, "downArrow"), event_speech(110)])
        self.assertEqual(total["arrows"]["utterances given to another step"], 1)
        self.assertEqual((total["arrows"]["steps_whose_set_changes"], total["tab"]["steps_whose_set_changes"]), (1, 1))

    def test_event_speech_with_no_waiting_key_near_it_is_in_no_step_by_cause(self):
        total, _ = measure([gesture(0, "h"), event_speech(10)])
        self.assertEqual(total["letters"]["utterances in a step by time, in none by cause"], 1)

    def test_speech_after_the_next_control_press_is_eaten_by_time_and_kept_by_cause(self):
        total, _ = measure([gesture(0, "NVDA+f5"), gesture(50, "leftControl", modifier=True), key_speech(60, "NVDA+f5")])
        self.assertEqual(total["page load"]["utterances eaten by time, given to its step by cause"], 1)
        self.assertEqual(total["page load"]["steps_whose_set_changes"], 1)

    def test_speech_time_and_cause_agree_on_changes_nothing(self):
        total, _ = measure([gesture(0, "downArrow"), key_speech(5, "downArrow"), gesture(50, "tab"), event_speech(90)])
        self.assertEqual(sum(row["steps_whose_set_changes"] for row in total.values()), 0)


if __name__ == "__main__":
    unittest.main()
