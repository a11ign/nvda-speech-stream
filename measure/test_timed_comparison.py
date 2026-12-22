"""timed_comparison.py on hand-written fleet jobs."""

import json
import os
import tempfile
import unittest

import timed_comparison

PAGE = "http://10.0.0.1:18117/"


def job(root, name, backend, box, seconds, links=("Home, link",), status="done", page=PAGE, said=None):
    folder = os.path.join(root, name, "results")
    os.makedirs(folder)
    capture = {"environment": {"screenReaderBackend": said or backend}, "transcript": ["one"], "diagnostics": [{"atMs": seconds}],
               "structure": {"links": list(links)}, "interaction": {"focusEvents": {"events": seconds}, "routeChange": {"atMs": seconds}, "formChanges": [{"baselineWaitedMs": seconds}]},
               "observed": {"links": {"complete": True}}}
    with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
        json.dump({"capture": capture}, handle)
    entry = {"page": page, "box": box, "file": "p.json", "status": status, "httpStatus": 200, "error": None,
             "startedAt": "2026-12-22T10:00:00.000Z", "finishedAt": "2026-12-22T10:%02d:%02d.000Z" % divmod(seconds, 60)}
    with open(os.path.join(root, name, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump({"body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)


def measure(*jobs):
    with tempfile.TemporaryDirectory() as root:
        for index, spec in enumerate(jobs):
            job(root, "fj-%d" % index, **spec)
        return timed_comparison.report(timed_comparison.load_captures(root))


def one(backend, box, seconds, **more):
    return {"backend": backend, "box": box, "seconds": seconds, **more}


class Saving(unittest.TestCase):
    def test_it_is_of_the_totals_over_pairs_where_both_finished(self):
        result, _ = measure(one("guidepup", "a", 100), one("own", "a", 80), one("guidepup", "b", 300), one("own", "b", 270),
                            one("guidepup", "c", 500), one("own", "c", 10, status="failed"))
        self.assertEqual(result["saving"]["overall"], 0.125)
        self.assertEqual(result["saving"]["perBox"], {"a": 0.2, "b": 0.1})
        self.assertEqual(result["saving"]["pairs"], 2)
        self.assertEqual([(row["box"], row["backend"]) for row in result["failed"]], [("c", "own")])
        self.assertFalse(result["savesEnough"])

    def test_fifteen_percent_is_enough(self):
        self.assertTrue(measure(one("guidepup", "a", 100), one("own", "a", 85))[0]["savesEnough"])

    def test_nothing_paired_saves_nothing(self):
        result, _ = measure(one("guidepup", "a", 100))
        self.assertIsNone(result["saving"]["overall"])
        self.assertFalse(result["savesEnough"])

    def test_no_address_is_written(self):
        result, _ = measure(one("guidepup", "a", 100), one("own", "a", 90))
        self.assertNotIn("10.0.0.1", json.dumps(result))

    def test_a_record_by_the_other_backend_is_refused(self):
        with self.assertRaisesRegex(ValueError, "asked for 'own' and its record says 'guidepup'"):
            measure(one("own", "a", 90, said="guidepup"))


class Lists(unittest.TestCase):
    def test_a_difference_guidepups_boxes_do_not_show_is_beyond_noise(self):
        result, detail = measure(one("guidepup", "a", 100), one("own", "a", 80, links=("Away, link",)),
                                 one("guidepup", "b", 100), one("own", "b", 80))
        self.assertEqual([(row["box"], row["list"], row["beyondNoise"]) for row in result["differences"]], [("a", "structure.links", True)])
        self.assertEqual((detail[0]["onlyGuidepup"], detail[0]["onlyOwn"]), (["Home, link"], ["Away, link"]))

    def test_a_list_guidepups_own_boxes_disagree_on_is_noise(self):
        result, _ = measure(one("guidepup", "a", 100), one("own", "a", 80, links=("Away, link",)),
                            one("guidepup", "b", 100, links=("Else, link",)), one("own", "b", 80, links=("Else, link",)))
        self.assertEqual([row["beyondNoise"] for row in result["differences"]], [False])

    def test_timings_and_the_object_mark_are_not_differences(self):
        result, _ = measure(one("guidepup", "a", 100, links=("Home, link, \ufffc",)), one("own", "a", 80))
        self.assertEqual(result["differences"], [])


if __name__ == "__main__":
    unittest.main()
