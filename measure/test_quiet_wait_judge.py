"""quiet_wait/judge.py on made-up captures (A11-969)."""

import argparse
import itertools
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "quiet_wait"))
import judge

FRESH = {"event": "nvdaStart", "ok": True, "reused": False}
NAME = "interaction.routeChange.headingAfter"
CAUSES = {"1": {NAME: {"cause": "b", "evidence": "made up"}}}


def marks(backend, ended="quiet", waited=6000, rests=1):
    if backend != "own":
        return [FRESH]
    return [FRESH, {"event": "bufferQuiet", "endedBy": ended, "waitedMs": waited},
            {"event": "pressWalk", "rests": {"count": rests, "ms": 250 * rests, "unread": 0}}]


def write_jobs(root, pages, boxes=("a",)):
    """`pages` is {port: (guidepup's headings, ours)}, a letter a capture, the same on each box."""
    number = 0
    for page, headings in pages.items():
        for box, (backend, letters) in itertools.product(boxes, zip(("guidepup", "own"), headings)):
            for letter in letters:
                number += 1
                folder = os.path.join(root, "fj-%s-%04d" % (page, number))
                os.makedirs(folder)
                capture = {"environment": {"screenReaderBackend": backend}, "diagnostics": marks(backend),
                           "transcript": ["Home"], "interaction": {"routeChange": {"headingAfter": letter}}}
                with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
                    json.dump({"capture": capture}, handle)
                entry = {"page": "http://pages.test:%s/" % page, "box": box, "file": "p.json", "status": "done",
                         "httpStatus": 200, "error": None, "startedAt": "2026-12-25T10:00:00.000Z",
                         "finishedAt": "2026-12-25T10:01:40.000Z"}
                with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
                    json.dump({"job": "fj-%s-%04d" % (page, number), "submittedAt": "2026-12-25T10:00:00.%06d" % number,
                               "body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)


def before_detail(new, missing):
    fields = {NAME: {"new": [json.dumps(v) for v in new], "missing": [json.dumps(v) for v in missing], "decidedBy": []}}
    return {"first": {"fields": {"1": fields}}, "again": {}}


def judged(now, before=(["B"], []), again=None):
    with tempfile.TemporaryDirectory() as root:
        folders = {name: os.path.join(root, name) for name in ("first", "again", "old")}
        write_jobs(folders["first"], {"1": now})
        write_jobs(folders["old"], {"1": ("AAAA", "ABBB")})
        if again:
            # One page failing is captured again at 4 a side on each of two boxes.
            write_jobs(folders["again"], {"1": again}, boxes=("a", "b"))
        design = os.path.join(root, "design.json")
        with open(design, "w", encoding="utf-8") as handle:
            json.dump({"pages": [{"url": "http://pages:1/", "passes": 4}]}, handle)
        args = argparse.Namespace(jobs=folders["first"], again=folders["again"] if again else None, not_judged=[],
                                  design=design, before_jobs=[folders["old"]])
        return judge.judge(args, CAUSES, before_detail(*before), trials=200)[0]


class Differences(unittest.TestCase):
    def test_a_value_that_is_gone_went_and_the_counts_stand_side_by_side(self):
        found = judged(("AAAA", "AAAA"))["differences"]["1"]
        self.assertEqual(found["difference"], "went")
        self.assertEqual(found["counts"], [{"field": NAME, "reason": "new", "value": 1,
                                            "before": {"guidepup": "0 of 4", "own": "3 of 4"},
                                            "now": {"guidepup": "0 of 4", "own": "0 of 4"}}])

    def test_the_same_value_on_the_same_side_came_back(self):
        found = judged(("AAAA", "AAAB"))["differences"]["1"]
        self.assertEqual((found["difference"], found["cameBack"]), ("came back", [{"field": NAME, "reason": "new"}]))

    def test_the_same_value_on_the_other_side_did_not_come_back(self):
        found = judged(("AAAB", "AAAA"), again=("AAAA", "AAAA"))["differences"]["1"]
        self.assertEqual(found["difference"], "went")

    def test_another_failure_with_no_second_set_is_not_shown(self):
        self.assertEqual(judged(("AAAA", "AAAC"))["differences"]["1"]["difference"], "not shown")

    def test_an_empty_place_is_not_shown(self):
        self.assertEqual(judged(("AAAA", "AAA"))["differences"]["1"]["difference"], "not shown")

    def test_a_value_that_comes_back_in_the_second_set_came_back(self):
        found = judged(("AAAA", "AAAC"), again=("AAAA", "AAAB"))["differences"]["1"]
        self.assertEqual(found["difference"], "came back")


class Cost(unittest.TestCase):
    def test_the_wait_and_the_rests_of_ours(self):
        cost = judged(("AAAA", "AAAA"))["waitCost"]["1"]
        self.assertEqual((cost["captures"], cost["meanWaitSeconds"], cost["endedQuiet"], cost["endedAtCeiling"],
                          cost["rests"], cost["restSeconds"], cost["withoutAWaitMark"]), (4, 6.0, 4, 0, 4, 1.0, 0))


if __name__ == "__main__":
    unittest.main()
