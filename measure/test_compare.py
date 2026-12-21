"""compare.py on hand-written fixtures: the stream against NVDA's log, and A11-790's read-through count."""

import json
import tempfile
import unittest
from pathlib import Path

import compare

LOG = """\
INFO - core (12:00:00.000) - MainThread (1):
NVDA started
IO - inputCore.InputManager.executeGesture (12:00:01.000) - MainThread (1):
Input: kb(desktop):downArrow
IO - speech.speech.speak (12:00:01.100) - MainThread (1):
Speaking ['Home', 'link']
IO - inputCore.InputManager.executeGesture (12:00:02.000) - MainThread (1):
Input: kb(desktop):downArrow
IO - speech.speech.speak (12:00:02.100) - MainThread (1):
Speaking [PitchCommand(multiplier=1.5), 'About', ' ', 'link']
IO - speech.speech.speak (12:00:02.200) - MainThread (1):
Speaking [PitchCommand(multiplier=1.5)]
IO - inputCore.InputManager.executeGesture (12:00:03.000) - MainThread (1):
Input: kb(desktop):downArrow
IO - speech.speech.speak (12:00:03.100) - MainThread (1):
Speaking ['Contact', 'link']
"""

# 2026-12-21T12:00:00Z is 1766318400.0 seconds; the stream's t = 1000 ms is the hello's own moment.
WALL = 1766318400.0


def stream_line(seq, t, **fields):
    return json.dumps({"v": 1, "seq": seq, "t": 1000.0 + t * 1000.0, **fields})


def stream_file(directory, raws, gestures=("downArrow", "downArrow", "downArrow")):
    lines = [json.dumps({"v": 1, "seq": 1, "t": 1000.0, "type": "hello", "nvda": "2026.1.1", "wallClock": WALL,
                         "commands": False, "settleMs": 150})]
    seq = 2
    for when, kind, value in raws:
        if kind == "gesture":
            lines.append(stream_line(seq, when, type="gesture", key=value, isModifier=False, commandId=None))
        else:
            lines.append(stream_line(seq, when, type="speech", raw=value, text="", commands=[], priority="NORMAL",
                                     trigger={"kind": "unknown"}, source={"how": "focus"}))
        seq += 1
    path = Path(directory) / "stream.jsonl"
    path.write_text("\n".join(lines) + "\n")
    return str(path)


class StreamAgainstLog(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        log = Path(self.dir.name) / "nvda.log"
        log.write_text(LOG)
        self.log = compare.parse_log(str(log))

    def stream(self, raws):
        return compare.parse_stream(stream_file(self.dir.name, raws))

    def test_a_command_only_sequence_is_not_counted_as_speech(self):
        spoken = [e for e in self.log if e["kind"] == "speak" and compare.phrase(e["strs"])]
        self.assertEqual(3, len(spoken))

    def test_every_speaking_line_in_the_stream_is_a_match(self):
        events = self.stream([
            (1.0, "gesture", "downArrow"), (1.1, "speech", "['Home', 'link']"),
            (2.0, "gesture", "downArrow"), (2.1, "speech", "[PitchCommand(multiplier=1.5), 'About', ' ', 'link']"),
            (3.0, "gesture", "downArrow"), (3.1, "speech", "['Contact', 'link']"),
        ])
        result = compare.match_stream_to_log(self.log, events, 43200.5, 43203.5)
        self.assertEqual((3, 3, 3, 0, 0), (result["log"], result["stream"], result["matched"], result["missing"], result["extra"]))

    def test_a_line_the_stream_lacks_is_missing_and_one_it_adds_is_extra(self):
        events = self.stream([
            (1.1, "speech", "['Home', 'link']"),
            (3.1, "speech", "['Contact', 'link']"),
            (3.2, "speech", "['Footer', 'landmark']"),
        ])
        result = compare.match_stream_to_log(self.log, events, 43200.5, 43203.5)
        self.assertEqual((2, 1, 1), (result["matched"], result["missing"], result["extra"]))
        self.assertEqual([("Footer", "landmark")], result["extra_examples"])
        self.assertEqual([("\x00PitchCommand", "About", " ", "link")], result["missing_examples"])

    def test_byte_equal_counts_matched_pairs_not_positions(self):
        log = [{"kind": "speak", "t": 43201.0 + i, "raw": "['%s']" % word, "strs": [word]} for i, word in enumerate("abc")]
        events = self.stream([(2.1, "speech", "['b']"), (3.1, "speech", "['c']")])
        result = compare.match_stream_to_log(log, events, 43200.5, 43203.5)
        self.assertEqual((2, 2), (result["matched"], result["byte_equal"]))

    def test_a_stream_without_a_hello_cannot_be_put_on_the_logs_clock(self):
        with self.assertRaises(ValueError):
            compare.stream_time_of_day([{"type": "speech", "t": 1.0}])


class Readthrough(unittest.TestCase):
    def test_steps_read_from_the_log_and_from_the_stream_agree(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nvda.log"
            path.write_text(LOG)
            from_log = compare.steps_of_log(compare.parse_log(str(path)))
            events = compare.parse_stream(stream_file(directory, [
                (1.0, "gesture", "downArrow"), (1.1, "speech", "['Home', 'link']"),
                (2.0, "gesture", "downArrow"), (2.1, "speech", "[PitchCommand(multiplier=1.5), 'About', ' ', 'link']"),
                (3.0, "gesture", "downArrow"), (3.1, "speech", "['Contact', 'link']"),
            ]))
            from_stream = compare.steps_of_stream(events)
        self.assertEqual([[u["p"] for u in s["u"]] for s in from_log], [[u["p"] for u in s["u"]] for s in from_stream])

    def test_a_phrase_the_worker_skips_as_a_repeat_is_not_a_loss(self):
        steps = [{"g": "downArrow", "t": 0, "u": [{"p": p, "t": 0}]} for p in ("Home, link", "About, link", "About, link")]
        result = compare.readthrough(steps, ["Home, link", "About, link"])
        self.assertEqual((2, 1, 0), (result["matched"], result["repeat"], result["unexplained"]))

    def test_a_phrase_that_is_nowhere_in_the_record_is_unexplained(self):
        steps = [{"g": "downArrow", "t": 0, "u": [{"p": p, "t": 0}]} for p in ("Home, link", "Zebra crossing, heading")]
        result = compare.readthrough(steps, ["Home, link"])
        self.assertEqual((1, 1), (result["matched"], result["unexplained"]))

    def test_a_silent_step_is_counted_and_not_matched(self):
        steps = [{"g": "downArrow", "t": 0, "u": []}, {"g": "downArrow", "t": 1, "u": [{"p": "Home, link", "t": 1}]}]
        result = compare.readthrough(steps, ["Home, link"])
        self.assertEqual((1, 1), (result["silent"], result["matched"]))

    def test_keys_other_than_down_arrow_are_not_read_through_steps(self):
        steps = [{"g": "tab", "t": 0, "u": [{"p": "Home, link", "t": 0}]}]
        self.assertEqual(0, compare.readthrough(steps, ["Home, link"])["steps"])


if __name__ == "__main__":
    unittest.main()
