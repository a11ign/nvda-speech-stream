"""The wait simulated on made-up changes, and the reading of a made-up record (A11-969)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "quiet_wait"))
import choose_wait
import summarise_recordings


def said(document, t, since=()):
    """One utterance with what the recording says of the buffer."""
    return {"from": {"buffer": {"document": document, "t": t, "since": [[at, 10] for at in since], "omitted": 0}}}


def record(*steps, late=()):
    return {"steps": [{"key": key, "utterances": list(utterances)} for key, utterances in steps], "late": list(late)}


def held(changes, page="1", read=8.0):
    return {"refreshed": True, "page": page, "changes": changes, "readSeconds": read}


class TheWait(unittest.TestCase):
    def test_a_still_buffer_waits_the_quiet_time(self):
        self.assertEqual(choose_wait.wait_for([], 6, 12), (6.0, "quiet"))

    def test_one_late_change_starts_the_quiet_time_again(self):
        self.assertEqual(choose_wait.wait_for([5.5], 6, 12), (11.5, "quiet"))

    def test_a_change_after_the_quiet_time_is_not_waited_for(self):
        self.assertEqual(choose_wait.wait_for([6.5], 6, 12), (6.0, "quiet"))

    def test_a_buffer_that_never_stops_ends_at_the_ceiling(self):
        self.assertEqual(choose_wait.wait_for([n * 0.5 for n in range(1, 100)], 6, 12), (12, "ceiling"))

    def test_changes_before_the_refresh_do_not_count(self):
        self.assertEqual(choose_wait.wait_for([-2.0, -1.0], 6, 12), (6.0, "quiet"))

    def test_the_table_counts_the_buffers_that_still_change_during_the_read_after_the_wait(self):
        row = choose_wait.row_of([held([]), held([9.0]), held([15.0])], 6, 12)
        self.assertEqual((row["meanWaitSeconds"], row["stillChangingInTheRead"], row["recordings"]), (6.0, 1, 3))

    def test_the_two_numbers_rest_on_the_latest_first_change_of_the_page_recorded_most(self):
        chosen = choose_wait.choose([held([-1.0, 4.3], "a"), held([5.5, 7.0], "a"), held([], "a"), held([9.0], "b")])
        self.assertEqual(chosen, {"page": "a", "latestFirstChangeSeconds": 5.5, "quietSeconds": 6, "ceilingSeconds": 12})


class TheRecord(unittest.TestCase):
    def test_times_are_from_the_refresh_and_of_the_refreshed_document_only(self):
        read = choose_wait.recording_of(record(
            ("nvda+f5", [said(1, 10_000)]),
            ("downarrow", [said(1, 12_000, since=[10_500, 11_000])]),
            ("downarrow", [said(1, 13_000)]),
            ("tab", [said(2, 14_000, since=[13_500])]),
        ))
        self.assertEqual(read, {"refreshed": True, "changes": [0.5, 1.0], "readSeconds": 3.0, "omitted": 0})

    def test_a_page_reloaded_by_the_key_is_timed_from_its_first_change(self):
        read = choose_wait.recording_of(record(
            ("nvda+t", [said(1, 9_000)]),
            ("nvda+f5", []),
            ("downarrow", [said(2, 14_000, since=[11_000, 12_000])]),
        ))
        self.assertEqual((read["changes"], read["readSeconds"]), ([0.0, 1.0], 3.0))

    def test_no_buffer_at_the_read_means_no_refresh_and_a_later_one_is_not_taken_for_it(self):
        read = choose_wait.recording_of(record(("downarrow", [said(1, 1_000)]), ("nvda+f5", [said(1, 2_000)])))
        self.assertEqual(read, {"refreshed": False})

    def test_a_capture_that_recorded_no_buffer_is_not_used(self):
        self.assertIsNone(choose_wait.recording_of(record(("downarrow", [{}]))))


class TheRead(unittest.TestCase):
    def test_updates_are_split_at_the_first_line_read(self):
        found = summarise_recordings.during_the_read(record(
            ("nvda+f5", [said(1, 10_000)]),
            ("downarrow", [said(1, 12_000, since=[10_500, 12_500])]),
            ("downarrow", [said(1, 13_000)]),
        ))
        self.assertEqual((found["readSeconds"], found["updatesBeforeRead"], found["updatesInRead"]),
                         ([2.0, 3.0], [0.5], [2.5]))


class TheDialog(unittest.TestCase):
    STEPS = [{"key": "shift+f", "sentAtEpochMs": 1000}, {"key": "enter", "sentAtEpochMs": 1100}]

    def timing(self, *scrolled):
        scrolls = [{"atEpochMs": at, "target": "document", "x": 0, "y": 0} for at in scrolled]
        opened = {"name": "Search", "trigger": "scroll", "atEpochMs": 1200, "scrolls": scrolls}
        return summarise_recordings.dialog_timing(opened, self.STEPS)

    def test_a_last_scroll_between_the_jump_and_enter_is_the_jumps(self):
        found = self.timing(900, 1097)
        self.assertEqual((found["scrolledByTheJump"], found["msBefore"]), (True, {"shift+f": 200, "enter": 100}))
        self.assertEqual([one["msBefore"] for one in found["scrolls"]], [300, 103])

    def test_a_scroll_after_enter_is_not_the_jumps(self):
        self.assertFalse(self.timing(1097, 1150)["scrolledByTheJump"])

    def test_no_scroll_is_not_the_jumps(self):
        self.assertFalse(self.timing()["scrolledByTheJump"])


if __name__ == "__main__":
    unittest.main()
