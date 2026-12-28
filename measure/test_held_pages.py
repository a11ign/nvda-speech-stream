"""held_pages/judge.py on made-up captures (A11-974)."""

import argparse
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
import unittest.mock

def load(script):
    """held_pages/<script>.py by path, under a name of its own: quiet_wait/judge.py is imported as `judge` in the same run."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "held_pages", script + ".py")
    spec = importlib.util.spec_from_file_location("held_pages_" + script, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


judge = load("judge")
# Its two neighbours import it as `judge`: they get this one, and the name is put back afterwards.
with unittest.mock.patch.dict(sys.modules, {"judge": judge}):
    changes, afterwards = load("changes"), load("afterwards")

PORTS = [str(number) for number in range(1, 7)]
FRESH = {"event": "nvdaStart", "ok": True, "reused": False}


def held_mark(changes=()):
    document = {"origin": "o", "path": "/", "wait": "still", "ranAfterInput": 0,
                "parked": {"intervals": 1, "chains": 2, "frameLoops": 0, "timeouts": 0, "delays": []},
                "changes": {"unprompted": {"count": len(changes), "first": list(changes)},
                            "afterInput": {"count": 0, "first": []}}}
    return {"event": "timersHeld", "documents": [document], "workers": 0, "outOfProcessFrames": 0}


def marks(held=held_mark()):
    timed = [FRESH, {"event": "frozenPage", "atMs": 1000}, {"event": "documentReady", "atMs": 2000},
             {"event": "readBudget", "atMs": 5000}, {"event": "readThrough", "atMs": 9000}]
    return timed + ([held] if held else [])


def write_jobs(root, pages, diagnostics=marks(), code="abc"):
    """`pages` is {port: (guidepup's transcripts, ours)}, a letter a capture."""
    number = 0
    for page, transcripts in pages.items():
        for backend, letters in zip(("guidepup", "own"), transcripts):
            for letter in letters:
                number += 1
                job = "fj-%s-%04d" % (page, number)
                folder = os.path.join(root, job)
                os.makedirs(folder)
                capture = {"environment": {"screenReaderBackend": backend, "workerCode": code}, "diagnostics": diagnostics,
                           "transcript": ["Home", letter]}
                with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
                    json.dump({"capture": capture}, handle)
                entry = {"page": "http://pages.test:%s/" % page, "box": "a", "file": "p.json", "status": "done",
                         "httpStatus": 200, "error": None, "startedAt": "2026-12-26T10:00:00.000Z",
                         "finishedAt": "2026-12-26T10:01:40.000Z"}
                with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
                    json.dump({"job": job, "submittedAt": "2026-12-26T10:00:00.%06d" % number,
                               "body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)


def six(**different):
    pages = {port: ("AAAA", "AAAA") for port in PORTS}
    pages.update({key[1:]: value for key, value in different.items()})
    return pages


def rewrite(folder, **changed):
    """Replace fields of the one capture of a job folder; `workerCode` is its environment's."""
    path = os.path.join(folder, "p.json")
    with open(path, encoding="utf-8") as handle:
        record = json.load(handle)
    capture = record["capture"]
    if "workerCode" in changed:
        capture["environment"]["workerCode"] = changed.pop("workerCode")
    capture.update(changed)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(record, handle)


def judged(pages, not_held=None, diagnostics=marks(), code="abc", not_held_code="abc", rewritten=None, again_code=None):
    """`rewritten` is {job folder of this run: what `rewrite` replaces in it}. With `again_code`, page 1 has second
    captures of that worker."""
    with tempfile.TemporaryDirectory() as root:
        folders = {name: os.path.join(root, name) for name in ("jobs", "before")}
        write_jobs(folders["jobs"], pages, diagnostics, code)
        write_jobs(folders["before"], not_held or six(), marks(held=None), not_held_code)
        for job, changed in (rewritten or {}).items():
            rewrite(os.path.join(folders["jobs"], job), **changed)
        again = os.path.join(root, "again") if again_code else None
        if again:
            write_jobs(again, {"1": ("AAAA", "AAAA")}, diagnostics, again_code)
        design = os.path.join(root, "design.json")
        with open(design, "w", encoding="utf-8") as handle:
            json.dump({"pages": [{"url": "http://pages:%s/" % port, "passes": 4} for port in PORTS]}, handle)
        args = argparse.Namespace(jobs=folders["jobs"], again=again, not_judged=[], design=design,
                                  not_held=[folders["before"]], not_held_design=design)
        return judge.judge(args, trials=2000)[0]


class Outcomes(unittest.TestCase):
    def test_pages_read_alike_match(self):
        result = judged(six())
        self.assertEqual((result["outcome"], result["emptyPlaces"]), ("match", []))

    def test_pages_read_differently_do_not_match(self):
        result = judged(six(**{"p%s" % port: ("AAAA", "BBBB") for port in PORTS}))
        self.assertEqual(result["outcome"], "no match")
        difference = result["pages"]["1"]["differences"][0]
        self.assertEqual(difference["field"], "transcript")
        self.assertEqual([(row["reason"], row["guidepup"], row["own"]) for row in difference["values"]],
                         [("new", "0 of 4", "4 of 4"), ("missing", "4 of 4", "0 of 4")])

    def test_an_empty_place_leaves_it_open_and_is_named(self):
        result = judged(six(p1=("AAAA", "AAA")))
        self.assertEqual((result["outcome"], result["verdict"], result["emptyPlaceAlone"]), ("open", "no match", True))
        self.assertEqual(result["emptyPlaces"], [{"page": "1", "backend": "own", "pass": 4}])

    def test_a_capture_without_the_mark_was_not_held_and_leaves_it_open(self):
        result = judged(six(), diagnostics=marks(held=None))
        self.assertEqual((result["outcome"], result["pages"]["1"]["held"]["withoutTheMark"]), ("open", 8))


def judged_with_void(*jobs, **more):
    """Page 1 has a fifth capture of ours; the named ones are void, and the rest are all alike."""
    void = {"diagnostics": marks({**held_mark(), "void": True, "voidReasons": ["keptChanging"]}),
            "transcript": ["Home", "Z"], **more}
    return judged(six(p1=("AAAA", "AAAAA")), rewritten={job: void for job in jobs})


class Void(unittest.TestCase):
    """A capture the worker says did not come to rest (A11-986)."""

    def test_it_is_left_out_listed_with_its_backend_and_its_second_try_takes_the_place(self):
        result = judged_with_void("fj-1-0005")
        self.assertEqual((result["outcome"], result["emptyPlaces"], result["pages"]["1"]["differences"]), ("match", [], []))
        self.assertEqual(result["voidCaptures"], [{"job": "fj-1-0005", "page": "1", "backend": "own", "pass": 1,
                                                   "secondTry": False, "voidReasons": ["keptChanging"]}])

    def test_a_second_void_leaves_the_place_empty(self):
        with tempfile.TemporaryDirectory() as root:
            write_jobs(root, {"1": ("", "AA")}, marks({**held_mark(), "void": True, "voidReasons": ["ceiling"]}))
            captures = judge.repeat_comparison.read_jobs(root)
        counted, rows = judge.repeat_comparison.fill_places(captures, 1)
        self.assertEqual(counted, {})
        self.assertEqual([(row["state"], row["secondTry"]) for row in rows], [("void", False), ("void", True)])

    def test_a_mark_that_says_nothing_of_void_counts(self):
        result = judged(six())
        self.assertEqual((result["voidCaptures"], result["emptyPlaces"]), ([], []))


def printed(result):
    """The first line `main` prints of a result."""
    args = [part for name in ("jobs", "design", "not-held", "not-held-design", "out") for part in ("--" + name, "x")]
    with unittest.mock.patch.object(judge, "judge", return_value=(result, {})), \
            unittest.mock.patch.object(judge.timed_comparison, "write_json"), \
            contextlib.redirect_stdout(io.StringIO()) as out:
        judge.main(args)
    return out.getvalue().splitlines()[0]


class PrintedLine(unittest.TestCase):
    def test_it_says_how_many_captures_were_void_and_which_worker_codes_ran(self):
        result = judged_with_void("fj-1-0005")
        self.assertEqual(printed(result), "match (match []); 0 empty places; 1 void; worker codes ['abc']")

    def test_it_says_none_were_void(self):
        self.assertIn("; 0 void;", printed(judged(six())))

    def test_a_second_try_that_is_void_too_is_counted_and_leaves_it_open(self):
        result = judged_with_void("fj-1-0005", "fj-1-0009")
        self.assertEqual(result["outcome"], "open")
        self.assertIn("; 2 void;", printed(result))


class WorkerCodes(unittest.TestCase):
    """Only captures of one worker version can settle a run (A11-1081)."""

    def assert_open(self, result, codes):
        self.assertEqual((result["workerCodes"], result["outcome"], result["verdict"], result["decidedBy"]),
                         (codes, "open", "match", []))

    def test_one_code_is_named(self):
        result = judged(six())
        self.assertEqual((result["workerCodes"], result["outcome"]), (["abc"], "match"))

    def test_a_capture_of_another_worker_leaves_it_open(self):
        self.assert_open(judged(six(), rewritten={"fj-1-0005": {"workerCode": "def"}}), ["abc", "def"])

    def test_a_capture_that_records_no_code_leaves_it_open(self):
        self.assert_open(judged(six(), rewritten={"fj-1-0005": {"workerCode": None}}), [None, "abc"])

    def test_captures_that_all_record_no_code_leave_it_open(self):
        self.assert_open(judged(six(), code=None), [None])

    def test_a_second_capture_of_another_worker_leaves_it_open(self):
        self.assert_open(judged(six(), again_code="def"), ["abc", "def"])

    def test_a_void_captures_code_is_not_compared(self):
        result = judged_with_void("fj-1-0005", workerCode="def")
        self.assertEqual((result["workerCodes"], result["outcome"]), (["abc"], "match"))

    def test_the_not_held_captures_code_is_not_compared(self):
        result = judged(six(), not_held_code="def")
        self.assertEqual((result["workerCodes"], result["outcome"]), (["abc"], "match"))


class Figures(unittest.TestCase):
    def test_the_shares_of_equal_transcripts_held_and_not_held(self):
        page = judged(six(p1=("AAAB", "AAAA")), not_held=six(p1=("ABCD", "AAAA")))["pages"]["1"]["transcripts"]
        self.assertEqual([page["held"][name]["share"] for name in ("twoOfGuidepup", "twoOfOurs", "oneOfEach")],
                         [0.5, 1.0, 0.75])
        self.assertEqual([page["notHeld"][name]["share"] for name in ("twoOfGuidepup", "twoOfOurs", "oneOfEach")],
                         [0.0, 1.0, 0.25])

    def test_the_split_counts_the_values_only_ours_gave_by_page(self):
        split = judged(six(), not_held=six(p1=("AAAA", "ABCA"), p2=("AAAA", "AAAB")))["onlyOursNotHeldFirstSet"]
        self.assertEqual((split["byPage"]["1"], split["byPage"]["2"], split["byPage"]["3"], split["total"]), (2, 1, 0, 3))

    def test_what_was_parked_and_a_text_change_before_the_read_ended(self):
        changes = [{"msAfterHold": 500, "kind": "childList", "element": "p", "text": True},
                   {"msAfterHold": 9000, "kind": "childList", "element": "p", "text": True}]
        page = judged(six(), diagnostics=marks(held_mark(changes)))["pages"]["1"]
        self.assertEqual((page["held"]["parked"]["chains"], page["held"]["waits"]), ([2, 2], {"still": 8}))
        self.assertEqual((page["held"]["unprompted"]["changes"], page["held"]["unprompted"]["textBeforeReadEnded"]), (16, 8))
        self.assertEqual(page["secondsToReading"], {"guidepup": 3.0, "own": 3.0})

    def test_what_changed_after_the_hold_is_given_for_each_side(self):
        with tempfile.TemporaryDirectory() as root:
            listed = [{"msAfterHold": 500, "kind": "childList", "element": "span#typed", "text": True},
                      {"msAfterHold": 900, "kind": "attributes", "element": "img", "text": False}]
            write_jobs(os.path.join(root, "ours"), {"1": ("", "A")}, marks(held_mark(listed)))
            write_jobs(os.path.join(root, "theirs"), {"2": ("A", "")})
            captures = judge.read_counted([os.path.join(root, "ours"), os.path.join(root, "theirs")])
        found = changes.changes_by_page(captures)
        ours = found["1"]["own"]
        self.assertEqual((ours["capturesWithATextChangeBeforeReadEnded"], ours["capturesByTextElement"]), (1, {"span#typed": 1}))
        self.assertEqual((ours["perCapture"]["changes"], ours["perCapture"]["text"]), ([2, 2], [1, 1]))
        self.assertEqual((found["1"]["guidepup"]["captures"], found["2"]["guidepup"]["capturesWithAChange"]), (0, 0))

    def test_the_values_only_guidepup_gave_are_traced_to_their_captures_and_refigured_without_one(self):
        with tempfile.TemporaryDirectory() as root:
            write_jobs(root, {"1": ("AAZA", "AAAA")})
            captures = judge.repeat_comparison.read_jobs(root)
        found = afterwards.look(captures, {"1": 4}, "fj-1-0003", trials=200)
        page = found["onlyGuidepupByPage"]["1"]
        self.assertEqual((page["values"], page["byCapture"], page["fromOneCaptureOnly"]), (1, {"fj-1-0003": 1}, 1))
        self.assertEqual((found["without"]["onlyGuidepupByPage"]["1"], found["without"]["together"]["onlyGuidepup"]["observed"]),
                         (0, 0))


if __name__ == "__main__":
    unittest.main()
