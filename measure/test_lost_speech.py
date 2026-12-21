"""lost_speech.py on hand-written log events and records."""

import json
import os
import tempfile
import unittest

import lost_speech


def key(t, gesture):
    return {"t": t, "kind": "input", "gesture": "kb(desktop):" + gesture}


def said(t, text):
    return {"t": t, "kind": "speak", "strs": [text]}


def step(gesture, *utterances):
    return {"g": gesture, "t": 0.0, "u": [{"p": text, "t": i * 0.002} for i, text in enumerate(utterances)]}


def outcomes(found):
    return [outcome for _, outcome in found]


class KeySteps(unittest.TestCase):
    def test_the_control_press_is_no_step_and_speech_after_the_wait_is_not_the_steps(self):
        events = [key(10.0, "leftControl"), key(10.3, "downArrow"), said(10.4, "one"), said(11.5, "late")]
        steps = lost_speech.key_steps(events)
        self.assertEqual([(s["g"], [u["p"] for u in s["u"]]) for s in steps], [("downArrow", ["one"])])


class Alignment(unittest.TestCase):
    def test_a_record_holding_the_second_utterance_is_later_only_and_a_missing_one_is_nothing(self):
        steps = [step("downArrow", "alpha heading"), step("downArrow", "bravo link", "charlie button"), step("downArrow", "delta edit")]
        found = lost_speech.outcomes_in_order(steps, ["alpha heading", "charlie button"])
        self.assertEqual(outcomes(found), ["first", "later_only", "nothing"])
        self.assertEqual(lost_speech.gap_bucket(found[1][0]), "up to 5 ms")

    def test_a_lost_step_does_not_pull_the_later_entries_out_of_place(self):
        steps = [step("downArrow", text) for text in ("alpha heading", "bravo link", "charlie button", "bravo link")]
        found = lost_speech.outcomes_in_order(steps, ["alpha heading", "charlie button", "bravo link"])
        self.assertEqual(outcomes(found), ["first", "nothing", "first", "first"])

    def test_what_the_read_through_skips_on_purpose_is_a_repeat_not_a_loss(self):
        long_line = "check box, not checked"
        steps = [step("downArrow", long_line), step("downArrow", "short"), step("downArrow", long_line),
                 step("downArrow", "short"), step("downArrow", "short")]
        found = lost_speech.outcomes_in_order(steps, [long_line, "short", "short"])
        self.assertEqual(outcomes(found), ["first", "first", "repeat", "first", "repeat"])


class ReadThrough(unittest.TestCase):
    def outcomes_of(self, spoken, transcript):
        events = [key(10.0 + i, "downArrow") for i in range(len(spoken))] + [said(10.1 + i, text) for i, text in enumerate(spoken)]
        record = {"transcript": transcript, "structure": {}, "interaction": {"focusOrder": []}}
        return outcomes(lost_speech.capture_outcomes(record, sorted(events, key=lambda e: e["t"]))["transcript"])

    def test_the_first_line_is_read_in_place_and_belongs_to_no_down_arrow(self):
        self.assertEqual(self.outcomes_of(["link", "link", "edit"], ["link", "link", "edit"]), ["first", "repeat", "first"])

    def test_an_arrow_symbol_in_the_log_is_the_name_the_record_holds(self):
        self.assertEqual(self.outcomes_of(["column 2, \u2190"], ["top line", "column 2, left arrow"]), ["first"])


class Pool(unittest.TestCase):
    def test_a_sweep_keeps_one_entry_across_containers_and_never_lists_an_end_message(self):
        steps = [step("d", "main landmark, section, Email"), step("d", "no next landmark"), step("d", "Donate, button")]
        found = lost_speech.outcomes_in_pool(steps, ["section, Email"])
        self.assertEqual(outcomes(found), ["first", "nothing"])


class RouteChange(unittest.TestCase):
    def test_the_heading_the_route_change_probe_read_is_in_the_pool(self):
        record = {"structure": {}, "interaction": {"routeChange": {"headingBefore": "Latest, heading, level 2", "headingAfter": None}}}
        self.assertIn("Latest, heading, level 2", lost_speech.sweep_pool(record))


def capture_record(focus_order, stop):
    return {"transcript": [], "structure": {}, "interaction": {"focusOrder": focus_order},
            "diagnostics": [{"event": "walkPresses", "pressTimes": [10000, 12000]}, {"event": "focusOrder", "stop": stop}]}


WALK = [key(10.27, "tab"), said(10.3, "Home, link"), key(10.6, "NVDA+tab"), said(10.7, "Home, link, focused"),
        key(12.27, "tab"), said(12.3, "Search tabs"), key(12.6, "NVDA+tab"), said(12.7, "Search tabs, button, focused")]


class Walk(unittest.TestCase):
    def test_the_report_after_the_press_that_left_the_page_is_not_a_stop(self):
        found = lost_speech.capture_outcomes(capture_record(["Home, link, focused"], "left-page"), WALK)
        self.assertEqual(outcomes(found["focusOrder"]), ["first"])

    def test_a_walk_that_stayed_on_the_page_keeps_its_last_report(self):
        found = lost_speech.capture_outcomes(capture_record(["Home, link, focused"], "cycled"), WALK)
        self.assertEqual(outcomes(found["focusOrder"]), ["first", "nothing"])


LOG = """IO - inputCore.InputManager.executeGesture (08:00:01.000) - MainThread (1):
Input: kb(desktop):tab
IO - speech.speech.speak (08:00:01.100) - MainThread (1):
Speaking ['Home', 'link']
IO - speech.speech.speak (08:00:01.102) - MainThread (1):
Speaking ['main landmark']
"""


class Measure(unittest.TestCase):
    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as handle:
            handle.write(text)

    def test_a_close_pair_in_a_step_no_list_holds_is_counted_and_a_capture_without_a_log_is_unread(self):
        with tempfile.TemporaryDirectory() as folder:
            captures = [{"page": "http://host:1/", "box": box, "status": "done", "file": box + ".json",
                         "startedAt": "2026-12-21T08:00:00Z", "finishedAt": "2026-12-21T08:00:05Z"} for box in ("b1", "b2")]
            self.write(os.path.join(folder, "jobs", "j", "manifest.json"), json.dumps({"job": "j", "captures": captures}))
            for box in ("b1", "b2"):
                self.write(os.path.join(folder, "jobs", "j", box + ".json"), json.dumps({"capture": capture_record([], "cycled")}))
            self.write(os.path.join(folder, "logs", "b1", "final", "nvda.log"), LOG)
            result = lost_speech.measure([(os.path.join(folder, "jobs"), os.path.join(folder, "logs"))])
        self.assertEqual((result["captures"], result["captures_without_log"]), (1, 1))
        self.assertEqual(result["close_pair_steps"], {"gap": "up to 5 ms", "by_key": {"tab": 1}, "total": 1, "spoken_steps": 1})


if __name__ == "__main__":
    unittest.main()
