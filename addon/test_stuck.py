"""The watch over a client's unanswered ping (A11-933)."""
import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("nvda_stuck", Path(__file__).resolve().parent / "globalPlugins" / "nvdaSpeechStream" / "stuck.py")
stuck = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stuck)


class ThePingWatch(unittest.TestCase):
    def setUp(self):
        self.now, self.told = 0.0, []
        self.watch = stuck.PingWatch(clock=lambda: self.now, tell=self.told.append)

    def at(self, now):
        self.now = now
        self.watch.poll()
        return len(self.told)

    def test_nothing_is_told_without_a_ping_or_for_one_that_is_answered(self):
        self.assertEqual(self.at(100), 0)
        self.watch.asked()
        self.assertEqual(self.at(101), 0)
        self.watch.answered()
        self.assertEqual(self.at(200), 0)

    def test_an_unanswered_ping_is_told_once_for_each_wait_and_not_for_ever(self):
        self.watch.asked()
        self.assertEqual([self.at(now) for now in (1.4, 1.6, 1.7, 3.1, 4.6, 6.1, 60)], [0, 1, 1, 2, 3, 4, 4])

    def test_a_second_ping_does_not_hide_how_long_the_first_has_waited(self):
        self.watch.asked()
        self.now = 1.0
        self.watch.asked()
        self.assertEqual(self.at(1.6), 1)


if __name__ == "__main__":
    unittest.main()
