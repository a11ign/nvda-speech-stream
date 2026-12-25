"""page_again.py: the tallied count against repeat_comparison's listed one, and the start table, on made-up data."""

import contextlib
import io
import json
import os
import random
import tempfile
import unittest

import page_again
import repeat_comparison

PAGE_URL = "http://pages.test:18182/"
SECRET = "English, a line of page text"


def marks(*events):
    return [{"event": event, "atMs": at, **more} for event, at, more in events]


STARTED = {"ok": True, "reused": False}
FRESH = marks(("screenReaderBackend", 1000, {}), ("rendererMemory", 9000, {}), ("nvdaStart", 13300, STARTED))
REUSED = marks(("screenReaderBackend", 1000, {}), ("nvdaStart", 1200, {"ok": True, "reused": True}))
RESTARTED = marks(("screenReaderBackend", 1000, {}), ("nvdaStart", 5500, STARTED), ("nvdaRecycle", 11500, {}),
                  ("nvdaStart", 17300, STARTED))


def late(phrase, after=-1, kind="unknown"):
    return {"phrase": phrase, "afterStep": after, "cause": {"kind": kind}}


def own_record(*phrases):
    return marks(("ownNvdaRecord", 20000, {"late": list(phrases)}))


def job(root, number, backend="guidepup", box="a", lines=("graphic", SECRET), diagnostics=FRESH, page=PAGE_URL):
    folder = os.path.join(root, "fj-%03d" % number)
    os.makedirs(folder)
    capture = {"environment": {"screenReaderBackend": backend, "workerCode": "abc"}, "diagnostics": diagnostics,
               "transcript": list(lines)}
    with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
        json.dump({"capture": capture}, handle)
    entry = {"page": page, "box": box, "file": "p.json", "status": "done", "httpStatus": 200, "error": None,
             "startedAt": "2026-12-24T10:00:00.000Z", "finishedAt": "2026-12-24T10:01:40.000Z"}
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump({"job": "fj-%03d" % number, "submittedAt": "2026-12-24T10:00:%06.3f" % (number / 1000),
                   "body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)


BEFORE = {"design": {"pages": 4, "boxes": 2, "passes": 4}, "saving": {"perPage": {"18182": 0.5, "18117": 0.4}},
          "pages": {"18182": {"result": "no match", "fields": {"transcript": {"p": 0.1786}}}, "18117": {"result": "match"}},
          "captures": [{"page": "18182", "job": "fj-a"}, {"page": "18117", "job": "fj-b"}]}


def written(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle)
    return path


def run_main(*argv):
    with contextlib.redirect_stdout(io.StringIO()):
        page_again.main(list(argv))


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


class TalliedCount(unittest.TestCase):
    def assert_same_as_listed(self, sizes):
        source = random.Random(958)
        for _ in range(12):
            boxes = [tuple([source.choice("AAAB" if side else "AABC") for _ in range(count)] for side, count in enumerate(box))
                     for box in sizes]
            self.assertEqual(page_again.tallied_permutation_test(boxes), repeat_comparison.permutation_test(boxes), boxes)

    def test_four_passes(self):
        self.assert_same_as_listed([(4, 4), (4, 4)])

    def test_uneven_boxes(self):
        self.assert_same_as_listed([(4, 4), (3, 4)])
        self.assert_same_as_listed([(4, 2), (1, 3)])

    def test_eight_against_eight_by_hand(self):
        # Each box is furthest apart only when one backend holds all eight As: 2 ways a box, 4 of 12870 x 12870.
        box = (["A"] * 8, ["B"] * 8)
        self.assertEqual(page_again.tallied_permutation_test([box, box]), (4, 165636900))

    def test_none_where_a_kind_of_pair_is_missing(self):
        self.assertIsNone(page_again.tallied_permutation_test([(["A"], ["B"])]))
        self.assertIsNone(page_again.tallied_permutation_test([(["A", "A"], [])]))

    def test_the_rule_gets_its_own_function_back(self):
        listed = repeat_comparison.permutation_test
        with self.assertRaises(KeyError), page_again.tallied_count():
            self.assertIs(repeat_comparison.permutation_test, page_again.tallied_permutation_test)
            raise KeyError
        self.assertIs(repeat_comparison.permutation_test, listed)


class StartTable(unittest.TestCase):
    def rows(self, *specs):
        with tempfile.TemporaryDirectory() as root:
            for number, spec in enumerate(specs):
                job(root, number, **spec)
            return page_again.start_table(root)

    def row(self, **spec):
        return self.rows(spec)[0]

    def test_a_fresh_start_leaves_out_renderer_memory(self):
        row = self.row()
        self.assertEqual((row["nvdaStartSeconds"], row["restarts"], row["nvdaFresh"], row["state"]), (12.3, 0, True, "counted"))

    def test_a_reused_nvda(self):
        row = self.row(diagnostics=REUSED)
        self.assertEqual((row["nvdaStartSeconds"], row["restarts"], row["nvdaFresh"], row["state"]), (0.2, 0, False, "void"))

    def test_a_restarted_nvda_is_timed_from_its_last_start(self):
        row = self.row(diagnostics=RESTARTED)
        self.assertEqual((row["nvdaStartSeconds"], row["restarts"]), (5.8, 1))

    def test_the_second_line_names_the_language_or_not(self):
        self.assertTrue(self.row()["english"])
        self.assertFalse(self.row(lines=("English, graphic", "a line"))["english"])
        self.assertIsNone(self.row(lines=())["english"])

    def test_unasked_english_is_known_for_ours_only(self):
        self.assertIsNone(self.row()["unaskedEnglish"])
        heard = FRESH + own_record(late("clickable, English, text"))
        self.assertTrue(self.row(backend="own", diagnostics=heard)["unaskedEnglish"])

    def test_speech_a_key_caused_or_after_the_first_command_is_not_unasked(self):
        asked = FRESH + own_record(late("English, text", kind="key"), late("English, text", after=0), late("in Englishman, text"))
        self.assertFalse(self.row(backend="own", diagnostics=asked)["unaskedEnglish"])

    def test_table_mode_writes_every_folder_and_no_page_text(self):
        with tempfile.TemporaryDirectory() as root:
            job(os.path.join(root, "one"), 1)
            job(os.path.join(root, "two"), 2, backend="own", diagnostics=FRESH + own_record(late(SECRET)))
            out = os.path.join(root, "out.json")
            run_main("--table", os.path.join(root, "one"), os.path.join(root, "two"), "--out", out)
            text = read(out)
        self.assertEqual([row["job"] for row in json.loads(text)["starts"]], ["fj-001", "fj-002"])
        self.assertNotIn("page text", text)
        self.assertNotIn("pages.test", text)


class Comparison(unittest.TestCase):
    def measure(self, odd_guidepup=None, passes=8):
        with tempfile.TemporaryDirectory() as root:
            number = 0
            for box in ("a", "b"):
                for _ in range(passes):
                    for backend in ("guidepup", "own"):
                        lines = ("graphic", "a line" if (backend, number) == ("guidepup", odd_guidepup) else SECRET)
                        job(os.path.join(root, "run"), number, backend=backend, box=box, lines=lines)
                        number += 1
            job(os.path.join(root, "earlier"), 999)
            out = os.path.join(root, "out.json")
            run_main("--jobs", os.path.join(root, "run"), "--earlier", os.path.join(root, "earlier"),
                     "--before", written(os.path.join(root, "before.json"), BEFORE), "--out", out,
                     "--detail", os.path.join(root, "detail.json"))
            return read(out)

    def test_eight_of_each_on_two_boxes_match(self):
        text = self.measure()
        result = json.loads(text)
        self.assertEqual((result["verdict"], result["incomplete"], result["design"]),
                         ("match", False, {"pages": 1, "boxes": 2, "passes": 8}))
        self.assertEqual(len(result["starts"]), 32)
        self.assertNotIn("page text", text)
        self.assertNotIn("pages.test", text)

    def test_a_value_only_guidepup_gave_is_no_match(self):
        result = json.loads(self.measure(odd_guidepup=0))
        self.assertEqual(result["verdict"], "no match")
        self.assertEqual(result["pages"]["18182"]["fields"]["transcript"]["decidedBy"], ["missing"])

    def test_four_passes_are_not_enough(self):
        self.assertTrue(json.loads(self.measure(passes=4))["incomplete"])

    def test_jobs_of_another_page_are_refused(self):
        with tempfile.TemporaryDirectory() as root:
            job(os.path.join(root, "run"), 1, page="http://pages.test:18117/")
            job(os.path.join(root, "earlier"), 2)
            with self.assertRaisesRegex(ValueError, "18117"):
                page_again.compare(os.path.join(root, "run"), [os.path.join(root, "earlier")], "unread")

    def test_the_fifths_figures_are_copied_unchanged(self):
        self.assertEqual(json.loads(self.measure())["fifth"],
                         {"design": BEFORE["design"], "page": BEFORE["pages"]["18182"], "saving": 0.5,
                          "captures": [BEFORE["captures"][0]]})


if __name__ == "__main__":
    unittest.main()
