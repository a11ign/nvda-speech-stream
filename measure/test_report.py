"""report.py on hand-written events: steps, the settle window, the capture-to-session rule, list differences."""

import unittest

import compare
import report


def hello(wall=1766318400.0):
    return {"v": 1, "seq": 1, "t": 1000.0, "type": "hello", "nvda": "2026.1.1", "wallClock": wall}


def event(seq, t, kind, **fields):
    return {"v": 1, "seq": seq, "t": 1000.0 + t, "type": kind, **fields}


def speech(seq, t, text):
    return event(seq, t, "speech", raw="['%s']" % text, text=text, source={"how": "caret", "ms": 0.4})


def walk(*parts):
    """A session: hello, then one Control press and one key, with the given extra events (kind, ms after the key, ...)."""
    events = [hello(), event(2, 0.0, "gesture", key="leftControl", isModifier=True, commandId=None),
              event(3, 260.0, "gesture", key="downArrow", isModifier=False, commandId=None), event(4, 270.0, "settled", after=3)]
    seq = 5
    for kind, offset, *rest in parts:
        events.append(speech(seq, 260.0 + offset, rest[0]) if kind == "speech" else event(seq, 260.0 + offset, kind, after=3))
        seq += 1
    return events


class Steps(unittest.TestCase):
    def test_the_control_press_before_a_key_is_the_guidepup_debounce(self):
        step = report.steps_of(walk(("speech", 40.0, "Home link")))[0]
        self.assertEqual((260.0, 1), (step["control_gap"], len(step["speech"])))

    def test_a_chord_modifier_is_not_a_control_press(self):
        events = [hello(), event(2, 0.0, "gesture", key="leftShift", isModifier=True, commandId=None),
                  event(3, 1.0, "gesture", key="shift+k", isModifier=False, commandId=None)]
        self.assertIsNone(report.steps_of(events)[0]["control_gap"])

    def test_a_step_ends_at_the_next_gesture(self):
        events = walk(("speech", 40.0, "one")) + [event(9, 400.0, "gesture", key="leftControl", isModifier=True, commandId=None), speech(10, 420.0, "two")]
        self.assertEqual(1, len(report.steps_of(events)[0]["speech"]))


class SettleWindow(unittest.TestCase):
    def step(self, *parts):
        return report.steps_of(walk(*parts))[0]

    def test_a_silent_step_is_idle_one_window_after_it_settled(self):
        took, late = report.idle_with_window(self.step(), 150)
        self.assertEqual((160.0, []), (took, late))

    def test_a_window_shorter_than_the_gap_misses_the_utterance(self):
        step = self.step(("speech", 50.0, "Home link"))
        self.assertEqual(1, len(report.idle_with_window(step, 0)[1]))
        self.assertEqual(1, len(report.idle_with_window(step, 20)[1]))
        self.assertEqual([], report.idle_with_window(step, 50)[1])

    def test_an_utterance_inside_the_window_pushes_idle_back(self):
        took, late = report.idle_with_window(self.step(("speech", 50.0, "a"), ("speech", 120.0, "b")), 100)
        self.assertEqual(([], 220.0), (late, took))

    def test_an_utterance_after_the_window_is_late_and_idle_does_not_wait_for_it(self):
        took, late = report.idle_with_window(self.step(("speech", 40.0, "a"), ("speech", 700.0, "b")), 150)
        self.assertEqual((190.0, ["b"]), (took, [compare.phrase(compare.strings_of(x["raw"])) for x in late]))


class Idle(unittest.TestCase):
    def test_an_idle_that_names_a_later_gesture_still_ends_the_step(self):
        session = walk(("speech", 40.0, "a"), ("idle", 190.0))
        self.assertEqual(0, report.never_idle(session))

    def test_a_key_with_no_idle_before_the_next_key_is_counted(self):
        session = walk(("speech", 40.0, "a")) + [event(9, 600.0, "gesture", key="downArrow", isModifier=False, commandId=None)]
        self.assertEqual(2, report.never_idle(session))  # the first key, and the last one, which the session ends on


class SpeechBeforeSettled(unittest.TestCase):
    def test_idle_never_fires_before_the_settle_it_follows(self):
        step = {"t": 0.0, "settled": [150.0], "speech": [{"t": 100.0, "raw": "['a']"}]}
        self.assertEqual((150.0, []), report.idle_with_window(step, 0))

    def test_an_utterance_after_an_early_one_is_still_absorbed_by_the_window(self):
        step = {"t": 0.0, "settled": [150.0, 300.0], "speech": [{"t": 100.0, "raw": "['a']"}, {"t": 200.0, "raw": "['b']"}]}
        self.assertEqual((250.0, []), report.idle_with_window(step, 50))  # 100 absorbed, 200 within 50 of the settle at 150, the settle at 300 is 100 on


class Sessions(unittest.TestCase):
    def test_a_stream_file_splits_at_each_hello(self):
        events = [hello(), event(2, 1.0, "cancel"), hello(), event(2, 1.0, "cancel")]
        self.assertEqual([2, 2], [len(s) for s in report.split_sessions(events)])

    def test_a_capture_that_starts_just_before_a_restart_belongs_to_the_session_it_overlaps_most(self):
        old = [hello(1766318400.0), event(2, 1000.0, "cancel")]
        new = [hello(1766318420.0), event(2, 1000.0, "cancel")]
        early = {"status": "done", "start": 12 * 3600 + 18.0, "end": 12 * 3600 + 45.0}
        mine = report.captures_of_session([old, new], [early])
        self.assertEqual([[], [early]], mine)

    def test_a_failed_capture_belongs_to_no_session(self):
        session = [hello(), event(2, 1000.0, "cancel")]
        self.assertEqual([[]], report.captures_of_session([session], [{"status": "failed", "start": 12 * 3600, "end": 12 * 3600 + 1}]))


class Lists(unittest.TestCase):
    def test_an_absent_list_and_an_empty_one_are_the_same(self):
        self.assertEqual([], report.differing({"dialogEvents": []}, {}))

    def test_a_list_that_changed_is_named(self):
        self.assertEqual(["transcript"], report.differing({"transcript": ["a"], "x": []}, {"transcript": ["b"], "x": []}))

    def test_volatile_keys_are_not_compared(self):
        record = {"capture": {"diagnostics": [1], "structure": {"links": ["a"]}}}
        self.assertEqual(["structure.links"], list(report.lists_of(record)))

    def test_an_address_never_reaches_a_result(self):
        self.assertEqual("nothing is serving <host>:18501", report.ADDRESS.sub("<host>", "nothing is serving 203.0.113.9:18501"))


class Canonical(unittest.TestCase):
    def test_nvda_adds_language_commands_and_drops_empty_strings_so_both_are_ignored(self):
        logged = "[LangChangeCommand ('en_GB'), 'link', 'graphic', 'Home']"
        queued = "['link', '', 'graphic', '', LangChangeCommand (None), 'Home']"
        self.assertEqual(compare.canonical(logged), compare.canonical(queued))

    def test_a_different_word_is_a_different_utterance(self):
        self.assertNotEqual(compare.canonical("['link', 'Home']"), compare.canonical("['link', 'About']"))

    def test_another_speech_command_is_kept(self):
        self.assertNotEqual(compare.canonical("['a']"), compare.canonical("[PitchCommand (multiplier=1.5), 'a']"))


if __name__ == "__main__":
    unittest.main()
