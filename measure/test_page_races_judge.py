"""page_races/judge.py on made-up captures (A11-973)."""

import importlib.util
import json
import os
import tempfile
import unittest

# By path, under a name of its own: quiet_wait/judge.py is imported as `judge` by its test, in the same run.
_spec = importlib.util.spec_from_file_location(
    "page_races_judge", os.path.join(os.path.dirname(os.path.abspath(__file__)), "page_races", "judge.py"))
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)

FRESH = {"event": "nvdaStart", "ok": True, "reused": False}
SKIP = "link, Skip to main content"


def step(key, at, kind="script", said=()):
    return {"key": key, "kind": kind, "sentAtEpochMs": at, "utterances": list(said)}


def spoken(role, name=None):
    cause = {"kind": "event", "name": name} if name else {"kind": "unknown"}
    return {"phrase": "made up", "ms": 10, "cause": cause, "from": {"role": role}}


def marks(buffer="ready", ended="had one", route="complete", document_first=True, late_focus=False, asked=False,
          answered=True):
    said = [spoken("DOCUMENT")]
    steps = [step("enter", 1000, said=said if document_first else ()), step("tab", 1100, said=() if document_first else said),
             step("escape", 1200, kind="escape", said=[spoken("LANDMARK", "gainFocus")] if answered else ()),
             step("control+home", 1600, said=[spoken("LANDMARK", "gainFocus")] if late_focus else ()), step("h", 1700)]
    answers = [{"inDocument": False, "source": {"role": "REGION", "states": [], "name": "page text"}, "mode": None, "waitedMs": 5}]
    return [FRESH, {"event": "documentFocus", "asked": asked, "ended": ended, "answers": answers if asked else [], "broughtToFront": None},
            {"event": "bufferQuiet", "buffer": buffer, "endedBy": "quiet", "waitedMs": 6000},
            {"event": "routeDocument", "replaced": True, "endedBy": route, "waitedMs": 1500},
            {"event": "ownNvdaRecord", "steps": steps, "late": []}]


def write_jobs(root, port, next_focus="link, Reports", heading="heading, Power", own_marks=None, boxes=("a", "b"), each=4):
    number = 0
    for box in boxes:
        for backend in ("guidepup", "own"):
            for _ in range(each):
                number += 1
                folder = os.path.join(root, "fj-%s-%04d" % (port, number))
                os.makedirs(folder)
                value = next_focus if backend == "own" else "link, Reports"
                capture = {"environment": {"screenReaderBackend": backend}, "transcript": ["Home"],
                           "diagnostics": (own_marks or marks()) if backend == "own" else [FRESH],
                           "interaction": {"routeChange": {name: held for name, held in
                                                            (("nextFocusAfter", value), ("headingAfter", heading)) if held}}}
                with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
                    json.dump({"capture": capture}, handle)
                entry = {"page": "http://pages.test:%s/" % port, "box": box, "file": "p.json", "status": "done", "httpStatus": 200,
                         "error": None, "startedAt": "2026-12-25T10:00:00.000Z",
                         "finishedAt": "2026-12-25T10:0%d:00.000Z" % (2 if backend == "own" else 4)}
                with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
                    json.dump({"job": "fj-%s-%04d" % (port, number), "submittedAt": "2026-12-25T10:00:00.%06d" % number,
                               "body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)


def judged(port=18102, **written):
    with tempfile.TemporaryDirectory() as root:
        write_jobs(os.path.join(root, "jobs"), port, **written)
        design = os.path.join(root, "design.json")
        with open(design, "w", encoding="utf-8") as handle:
            json.dump({"pages": [{"port": port, "url": "http://pages:%d/" % port, "passes": 8}]}, handle)
        return judge.judge(os.path.join(root, "jobs"), design, trials=200)


class Judge(unittest.TestCase):
    def test_four_a_side_on_each_of_two_boxes_is_one_whole_page_and_its_saving_and_waits(self):
        result = judged()
        self.assertFalse(result["pages"]["18102"]["incomplete"])
        self.assertEqual(result["pages"]["18102"]["result"], "match")
        self.assertEqual((result["saving"]["overall"], result["savingMet"]), (0.5, True))
        self.assertEqual(result["waitCost"]["18102"]["escapeSecondsPerCapture"], 0.4)
        self.assertEqual(result["waitCost"]["18102"]["routeMeanSeconds"], 1.5)
        self.assertEqual(result["mechanisms"]["18102"], {"captures": 8, "holdingTheValue": 0, "mechanismHeld": 8, "gone": True})

    def test_the_difference_is_not_gone_while_a_capture_holds_the_value(self):
        for value in (SKIP, "made up, document, read only"):
            found = judged(next_focus=value)["mechanisms"]["18102"]
            self.assertEqual((found["holdingTheValue"], found["gone"]), (8, False))

    def test_none_of_the_value_is_not_enough_where_a_tab_went_before_the_new_document(self):
        for written in (marks(route="ceiling"), marks(document_first=False)):
            found = judged(own_marks=written)["mechanisms"]["18102"]
            self.assertEqual((found["holdingTheValue"], found["mechanismHeld"], found["gone"]), (0, 0, False))

    def test_a_page_short_of_eight_is_not_gone(self):
        self.assertFalse(judged(boxes=("a",))["mechanisms"]["18102"]["gone"])

    def test_a_buffer_that_is_not_ready_needs_a_mark_that_says_why(self):
        self.assertEqual(len(judged(own_marks=marks(buffer="none"))["mechanisms"]["noDocument"]["unexplained"]), 8)
        self.assertTrue(judged(own_marks=marks(buffer="none", ended="none, in the page"))["mechanisms"]["noDocument"]["gone"])

    def test_what_nvda_answered_is_kept_without_the_objects_name(self):
        found = judged(own_marks=marks(ended="taken again", asked=True))["askedAgain"]
        self.assertEqual(len(found), 8)
        self.assertEqual(found[0]["answers"][0]["role"], "REGION")
        self.assertNotIn("page text", json.dumps(found))

    def test_a_focus_run_after_control_home_is_found(self):
        self.assertEqual(judge.late_escape_focuses(marks(late_focus=True)[-1]), 1)
        self.assertEqual(judge.late_escape_focuses(marks()[-1]), 0)

    def test_a_focus_heard_late_one_key_after_control_home_is_found_unless_that_key_moves_the_focus(self):
        for key, found in (("h", 1), ("tab", 0)):
            record = marks()[-1]
            record["steps"][-1]["key"] = key
            record["late"] = [{**spoken("LANDMARK", "gainFocus"), "afterStep": len(record["steps"]) - 1}]
            self.assertEqual(judge.late_escape_focuses(record), found)

    def test_18104_is_gone_only_where_every_escape_was_answered_before_control_home(self):
        self.assertTrue(judged(port=18104)["mechanisms"]["18104"]["gone"])
        for written in (marks(answered=False), marks(late_focus=True)):
            self.assertFalse(judged(port=18104, own_marks=written)["mechanisms"]["18104"]["gone"])
        self.assertFalse(judged(port=18104, heading="heading, Front page carousel")["mechanisms"]["18104"]["gone"])

    def test_a_capture_without_the_field_does_not_count_as_gone(self):
        self.assertFalse(judged(port=18104, heading=None)["mechanisms"]["18104"]["gone"])
        self.assertFalse(judged(next_focus=None)["mechanisms"]["18102"]["gone"])


if __name__ == "__main__":
    unittest.main()
