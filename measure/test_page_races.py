"""page_races/causes.py on made-up steps (A11-973)."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "page_races"))
import causes


def said(role, ms, event=None, after=None):
    cause = {"kind": "event", "name": event} if event else {"kind": "unknown"}
    one = {"phrase": "page text", "ms": ms, "cause": cause, "from": {"role": role}}
    return one if after is None else {**one, "afterStep": after}


def record(*keys, late=(), **said_in):
    """Keys sent 100 ms apart. `said_in` is {"s<index>": utterances}."""
    steps = [{"key": key, "sentAtEpochMs": 1000 + 100 * index, "utterances": list(said_in.get("s%d" % index, []))}
             for index, key in enumerate(keys)]
    return {"event": "ownNvdaRecord", "steps": steps, "late": list(late)}


class Route(unittest.TestCase):
    def test_a_document_spoken_before_nvda_ran_the_tab_even_after_it_was_sent(self):
        found = causes.route_of(record("k", "enter", "tab", late=[said("DOCUMENT", 140, after=1)]))
        self.assertEqual(found, {"documentBeforeTabRan": True, "documentMsAfterEnter": 140, "tabSentMsAfterEnter": 100})

    def test_a_document_first_spoken_in_the_tabs_own_step_came_too_late(self):
        found = causes.route_of(record("enter", "tab", s1=[said("LINK", 20), said("DOCUMENT", 90)]))
        self.assertEqual(found, {"documentBeforeTabRan": False, "documentMsAfterEnter": None, "tabSentMsAfterEnter": 100})

    def test_a_page_that_was_not_replaced_and_a_record_with_no_such_pair_say_nothing(self):
        self.assertIsNone(causes.route_of(record("enter", "tab", s1=[said("LINK", 20)])))
        self.assertIsNone(causes.route_of(record("enter", "h")))


class Escape(unittest.TestCase):
    def test_a_focus_heard_after_the_escapes_own_step_was_run_before_control_home(self):
        found = causes.escape_of(record("escape", "control+home", "h", late=[said("LANDMARK", 150, "gainFocus", after=0)]))
        self.assertEqual(found, {"focusBeforeControlHomeRan": True, "focusMsAfterEscape": 150, "controlHomeSentMsAfterEscape": 100})

    def test_a_focus_heard_after_control_homes_step_came_after_it_and_counts_from_the_escape(self):
        found = causes.escape_of(record("escape", "control+home", "h", late=[said("LANDMARK", 150, "gainFocus", after=1)]))
        self.assertEqual((found["focusBeforeControlHomeRan"], found["focusMsAfterEscape"]), (False, 250))

    def test_the_route_probes_escape_is_the_last_one_and_no_focus_after_it_says_nothing(self):
        early = said("LANDMARK", 50, "gainFocus", after=0)
        self.assertIsNone(causes.escape_of(record("escape", "control+home", "escape", "control+home", late=[early])))
        self.assertIsNone(causes.escape_of(record("h")))

    def test_focuses_on_a_landmark_are_counted_with_those_that_followed_an_escape(self):
        late = [said("LANDMARK", 90, "gainFocus", after=0), said("LANDMARK", 40, "gainFocus", after=1), said("LANDMARK", 10, "gainFocus", after=2),
                said("BUTTON", 90, "gainFocus", after=0)]
        self.assertEqual(causes.landmark_focuses(record("escape", "h", "tab", late=late)), {"focuses": 3, "afterAnEscape": 2, "msAfterEscape": [90, 140]})


class Start(unittest.TestCase):
    def test_a_skipped_refresh_and_the_first_step_that_spoke_a_document(self):
        diagnostics = [{"event": "browseBufferRefreshSkipped", "why": "NVDA is in no browse-mode or focus-mode document, so"},
                       {"event": "bufferQuiet", "buffer": "none"}, {"event": "documentReady", "ok": True}]
        found = causes.start_of(diagnostics, record("nvda+t", "escape", "tab", late=[said("REGION", 5, "focusEntered", after=-1)], s2=[said("DOCUMENT", 9)]))
        self.assertEqual(found, {"refreshSkippedForNoDocument": True, "lastFocusBeforeFirstKey": "REGION", "firstDocumentStep": 2,
                                 "firstDocumentSecondsAfterFirstKey": 0.2, "bufferAtQuiet": "none", "documentReadyOk": True})

    def test_a_refresh_skipped_for_another_reason_is_not_a_missing_document(self):
        found = causes.start_of([{"event": "browseBufferRefreshSkipped", "why": "a dialog is open"}], record("h"))
        self.assertEqual((found["refreshSkippedForNoDocument"], found["firstDocumentStep"]), (False, None))


class Rebuilt(unittest.TestCase):
    def write(self, root, number, backend, next_focus, diagnostics=()):
        folder = os.path.join(root, "fj-%d" % number)
        os.makedirs(folder)
        capture = {"environment": {"screenReaderBackend": backend}, "transcript": ["page text"],
                   "diagnostics": [{"event": "nvdaStart", "ok": True, "reused": False}, *diagnostics],
                   "interaction": {"routeChange": {"nextFocusAfter": next_focus}}}
        with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
            json.dump({"capture": capture}, handle)
        entry = {"page": "http://pages.test:18102/", "box": "a", "file": "p.json", "status": "done", "httpStatus": 200,
                 "error": None, "startedAt": "2026-12-25T10:00:00.000Z", "finishedAt": "2026-12-25T10:01:00.000Z"}
        with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
            json.dump({"job": "fj-%d" % number, "submittedAt": "2026-12-25T10:00:0%d" % number,
                       "body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)

    def test_our_captures_get_a_row_each_and_no_page_text_is_written(self):
        with tempfile.TemporaryDirectory() as root:
            self.write(root, 1, "guidepup", "secret button")
            self.write(root, 2, "own", "secret button", [record("h")])
            self.write(root, 3, "own", "secret link", [record("h")])
            result = causes.rebuild([root])
        self.assertEqual((result["capturesOfOurs"], result["noDocument"]), (2, []))
        self.assertEqual([(row["job"], row["value"]["guidepupGaveIt"]) for row in result["captures"]], [("fj-2", True), ("fj-3", False)])
        self.assertNotIn("secret", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
