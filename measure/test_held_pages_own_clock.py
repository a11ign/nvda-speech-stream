"""held_pages/own_clock.py on made-up captures (A11-986)."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
import unittest.mock

HELD_PAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "held_pages")


def load(script, name):
    """held_pages/<script>.py by path: quiet_wait/judge.py is imported as `judge` in the same run."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(HELD_PAGES, script + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


judge = load("judge", "own_clock_test_judge")
with unittest.mock.patch.dict(sys.modules, {"judge": judge}):
    changes = load("changes", "own_clock_test_changes")
    with unittest.mock.patch.dict(sys.modules, {"changes": changes}):
        own_clock = load("own_clock", "held_pages_own_clock")

# So that a worker process of the leave-one-out can find the function it is given.
sys.modules[own_clock.__name__] = own_clock

PORTS = ["1", "2", "3"]
BOXES = ["a", "b"]
DESIGN = {port: {"boxes": BOXES, "passes": 4} for port in PORTS}


def held(void=False):
    document = {"origin": "o", "path": "/", "wait": "still", "parked": {name: 0 for name in judge.PARKED_TYPES},
                "changes": {"unprompted": {"count": 0, "first": []}}}
    return {"event": "timersHeld", "documents": [document], "clock": {"beforeReadingMs": 3000},
            "void": void, "voidReasons": ["ceiling"] if void else []}


class Run:
    """Jobs of one capture each, in order of submission. A capture's transcript is its letters, a line each."""

    def __init__(self, root):
        self.root, self.number = root, 0

    def job(self, page, box, backend, letter, mark=held(), fault=None):
        self.number += 1
        name = "fj-%04d" % self.number
        folder = os.path.join(self.root, name)
        os.makedirs(folder)
        diagnostics = [{"event": "nvdaStart", "ok": True, "reused": False}] + ([mark] if mark else [])
        capture = {"environment": {"screenReaderBackend": backend}, "diagnostics": diagnostics, "transcript": list(letter), **({"fault": fault} if fault else {})}
        with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
            json.dump({"capture": capture}, handle)
        entry = {"page": "http://pages.test:%s/" % page, "box": box, "file": "p.json", "status": "failed" if fault else "done", "httpStatus": 200,
                 "error": None, "startedAt": "2026-12-26T10:00:00.000Z",
                 "finishedAt": "2026-12-26T10:%02d:00.000Z" % (5 if backend == "guidepup" else 3)}
        with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
            json.dump({"job": name, "submittedAt": "2026-12-26T10:00:00.%06d" % self.number,
                       "body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)
        return name

    def pages(self, **different):
        """`different` is {p<port>: {box: (guidepup's letters, ours)}}; every other box reads "AAAA" on both."""
        for port in PORTS:
            for box in BOXES:
                letters = different.get("p" + port, {}).get(box, ("AAAA", "AAAA"))
                for backend, mine in zip(judge.BACKENDS, letters):
                    for letter in mine:
                        self.job(port, box, backend, letter)


def judged(build, **more):
    with tempfile.TemporaryDirectory() as root:
        build(Run(root))
        return own_clock.judge_run(root, DESIGN, trials=4000, **more)


class Outcomes(unittest.TestCase):
    def test_pages_read_alike_match_with_every_capture_left_out(self):
        result, _ = judged(lambda run: run.pages())
        self.assertEqual((result["outcome"], len(result["leftOut"]), result["leftOutChanging"]), ("match", 48, []))

    def test_pages_read_differently_do_not_match(self):
        apart = {box: ("AAAA", "BBBB") for box in BOXES}
        result, _ = judged(lambda run: run.pages(p1=apart, p2=apart, p3=apart))
        self.assertEqual((result["outcome"], result["verdict"], result["leftOutChanging"]), ("no match", "no match", []))

    def test_a_verdict_one_capture_turns_is_open(self):
        # One capture of guidepup's gives the lines all of ours give and no other of its own does: without it they are
        # lines only ours gave. As A11-974's `336088`.
        thin = {"a": (("x", "x", "x", "xPQR"), ("xPQR",) * 4)}
        result, _ = judged(lambda run: run.pages(p1=thin, p2=thin))
        self.assertEqual(result["verdict"], "match")
        self.assertTrue(result["leftOutChanging"])
        self.assertEqual(result["outcome"], "open")

    def test_an_empty_place_leaves_it_open_and_names_its_box(self):
        result, _ = judged(lambda run: run.pages(p1={"b": ("AAAA", "AAA")}))
        self.assertEqual((result["outcome"], result["emptyPlaces"]),
                         ("open", [{"page": "1", "box": "b", "backend": "own", "pass": 4}]))
        # The gap a left-out capture leaves is not an empty place.
        self.assertEqual({row["verdict"] for row in result["leftOut"]}, {"match"})

    def test_a_page_whose_hash_changed_leaves_it_open(self):
        result, _ = judged(lambda run: run.pages(), changed=["2"])
        self.assertEqual((result["outcome"], result["changedPages"]), ("open", ["2"]))

    def test_a_capture_without_the_mark_leaves_it_open(self):
        def build(run):
            run.pages(p1={"a": ("AAA", "AAAA")})
            run.job("1", "a", "guidepup", "A", mark=None)

        result, _ = judged(build)
        self.assertEqual((result["outcome"], len(result["withoutTheMark"])), ("open", 1))

    def test_a_void_capture_is_left_out_listed_and_its_second_try_takes_the_place(self):
        def build(run):
            run.job("1", "a", "own", "Z", mark=held(void=True))
            run.pages()

        result, _ = judged(build)
        self.assertEqual((result["outcome"], result["emptyPlaces"]), ("match", []))
        self.assertEqual(result["voidCaptures"], [{"job": "fj-0001", "page": "1", "backend": "own", "pass": 1,
                                                   "secondTry": False, "voidReasons": ["ceiling"]}])


def hidden_page():
    mark = held()
    mark["documents"][0]["hidden"] = True
    return mark


class CountedAgainstOurs(unittest.TestCase):
    """The ticket's Decision: ours ending in no document, or on a hidden page, is neither void nor taken again."""

    def run_with(self, **last):
        def build(run):
            run.pages(p1={"a": ("AAAA", "AAA")})
            run.job("1", "a", "own", "A", **last)

        return judged(build)[0]

    def assert_counted_against(self, result):
        self.assertEqual((result["outcome"], result["decidedBy"]), ("no match", ["emptyPlace", "ownReaderFailed"]))
        self.assertEqual((result["verdictOnWords"], result["countedAgainstOurs"]), ("match", ["fj-0048"]))
        self.assertEqual(result["failedByReader"], {"guidepup": 0, "own": 1})
        self.assertEqual(result["voidCaptures"], [])

    def test_no_document(self):
        self.assert_counted_against(self.run_with(fault="own-nvda-no-document"))

    def test_a_finished_capture_of_a_hidden_page(self):
        self.assert_counted_against(self.run_with(mark=hidden_page()))

    def test_a_hidden_page_the_worker_also_marks_void_is_not_void(self):
        self.assert_counted_against(self.run_with(mark={**hidden_page(), "void": True, "voidReasons": ["ceiling"]}))

    def test_a_later_document_that_is_hidden_is_not_the_page(self):
        mark = held()
        mark["documents"].append({**mark["documents"][0], "hidden": True})
        self.assertEqual(self.run_with(mark=mark)["countedAgainstOurs"], [])

    def test_guidepups_hidden_page_does_not_count_against_ours(self):
        def build(run):
            run.pages(p1={"a": ("AAA", "AAAA")})
            run.job("1", "a", "guidepup", "A", mark=hidden_page())

        self.assertEqual(judged(build)[0]["countedAgainstOurs"], [])

    def test_its_place_is_not_given_to_another_captures_second_try(self):
        def build(run):
            run.job("1", "a", "own", "A", fault="own-nvda-no-document")
            run.job("1", "a", "own", "A", mark=held(void=True))
            for letter in "AAA":
                run.job("1", "a", "own", letter)
            run.pages(p1={"a": ("AAAA", "")})

        result = judged(build)[0]
        self.assertEqual(result["emptyPlaces"], [{"page": "1", "box": "a", "backend": "own", "pass": 1}])
        self.assertEqual([(row["job"], row["pass"]) for row in result["voidCaptures"]], [("fj-0002", 2)])


class Design(unittest.TestCase):
    def test_a_capture_from_a_box_the_design_does_not_name_is_refused(self):
        def build(run):
            run.pages()
            run.job("1", "c", "own", "A")

        with self.assertRaisesRegex(ValueError, "boxes the design does not name"):
            judged(build)


class Figures(unittest.TestCase):
    def test_a_value_one_side_gave_is_numbered_with_its_captures(self):
        result, detail = judged(lambda run: run.pages(p1={"a": ("AAAA", "ZZZZ"), "b": ("AAAA", "ZAAA")}))
        self.assertEqual(result["pages"]["1"]["oneSided"],
                         [{"field": "transcript", "value": 1, "onlyOn": "own", "captures": 5, "of": 8, "most": True}])
        self.assertEqual(detail["values"]["1"][1]["value"], '"Z"')
        self.assertEqual(result["secondsACapture"], {"guidepup": 300.0, "own": 180.0})
        self.assertEqual(list(result["clocks"].values())[0], {"beforeReadingMs": 3000})

    def test_the_processes_give_what_one_gives(self):
        def build(run):
            run.pages(p1={"a": ("AABA", "ABBB")})

        self.assertEqual(judged(build, processes=2)[0]["leftOut"], judged(build)[0]["leftOut"])


if __name__ == "__main__":
    unittest.main()
