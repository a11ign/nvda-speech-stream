"""held_pages/forty_pages.py on made-up captures (A11-1005)."""

import collections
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


judge = load("judge", "forty_test_judge")
with unittest.mock.patch.dict(sys.modules, {"judge": judge}):
    changes = load("changes", "forty_test_changes")
    with unittest.mock.patch.dict(sys.modules, {"changes": changes}):
        own_clock = load("own_clock", "forty_test_own_clock")
        with unittest.mock.patch.dict(sys.modules, {"own_clock": own_clock}):
            forty = load("forty_pages", "held_pages_forty")

KINDS = ("gov", "app-like", "education", "commerce", "news")
BOX = "a"


def mark(void=False, hidden=False, later_hidden=False):
    document = {"origin": "o", "path": "/", "wait": "still", "hidden": hidden,
                "parked": {name: 0 for name in judge.PARKED_TYPES}, "changes": {"unprompted": {"count": 0, "first": []}}}
    return {"event": "timersHeld", "documents": [document] + [{**document, "hidden": True}] * later_hidden, "clock": {"beforeReadingMs": 3000},
            "void": void, "voidReasons": ["ceiling"] if void else []}


class Run:
    """Jobs of one capture each, in order of submission. A capture's transcript is its words, a line each."""

    def __init__(self, root):
        self.root, self.number = root, 0

    def job(self, page, backend, words="a b", held=None, fault=None, failed=False, box=BOX, seconds=None):
        self.number += 1
        name = "fj-%04d" % self.number
        folder = os.path.join(self.root, name)
        os.makedirs(folder)
        diagnostics = [{"event": "nvdaStart", "ok": True, "reused": False}, held or mark()]
        capture = {"environment": {"screenReaderBackend": backend}, "diagnostics": diagnostics,
                   "transcript": words.split(), **({"fault": fault} if fault else {})}
        with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
            json.dump({"capture": capture}, handle)
        broken = failed or bool(fault)
        entry = {"page": "http://pages.test:%s/" % page, "box": box, "file": "p.json",
                 "status": "failed" if broken else "done", "httpStatus": 200, "error": None,
                 "startedAt": "2026-12-26T10:00:00.000Z",
                 "finishedAt": "2026-12-26T10:%02d:00.000Z" % (seconds or (5 if backend == "guidepup" else 3))}
        with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
            json.dump({"job": name, "submittedAt": "2026-12-26T10:00:00.%06d" % self.number, "boxes": [{"name": box}],
                       "body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)
        return name

    def page(self, page, guidepup=("a b", "a b"), own=("a b", "a b")):
        for backend, captures in (("guidepup", guidepup), ("own", own)):
            for words in captures:
                self.job(page, backend, words)


def read(build, pages=("1", "2"), kept=None):
    """(readers' output, the judge's) over the captures `build` makes, on a design of one box and 2 captures."""
    with tempfile.TemporaryDirectory() as root:
        jobs = os.path.join(root, "jobs")
        os.mkdir(jobs)
        build(Run(jobs))
        design = os.path.join(root, "design.json")
        with open(design, "w", encoding="utf-8") as handle:
            json.dump({"pages": [{"url": "http://pages:%s/" % page, "boxes": [BOX], "passes": 2, "kind": "news"}
                                 for page in pages]}, handle)
        judged, _ = own_clock.judge_run(jobs, own_clock.read_design(design), trials=500)
        folders = [jobs]
        if kept:
            folders.append(os.path.join(root, "kept"))
            os.mkdir(folders[-1])
            kept(Run(folders[-1]))
        return forty.readers(design, folders, judged), judged


class Design(unittest.TestCase):
    def setUp(self):
        ports = [18200 + number for number in range(40)]
        pool = [{"url": "http://x:%d/" % port, "category": KINDS[port % 5]} for port in ports]
        pool += [{"url": "http://x:%d/" % port, "category": "gov"} for port in (18117, 18102, 18999)]
        serve = [{"port": row, "served": "s%d" % row, "url": "http://x:%d/%s" % (row, "a/b.html" if row == 18201 else "")}
                 for row in ports + [18117, 18102]]
        self.serve = serve
        gate = {port: 100 + port - 18200 for port in ports}
        self.boxes = ["b1", "b2", "b3"]
        self.design = forty.design(pool, serve, [{"port": 18102}], gate, self.boxes)
        self.pages = self.design["pages"]

    def test_the_pages_are_the_pool_served_and_not_compared_yet(self):
        # 18117 is one of the first four, 18102 has been compared, 18999 is not served.
        self.assertEqual(sorted(row["port"] for row in self.pages), [18200 + number for number in range(40)])
        self.assertEqual({row["kind"] for row in self.pages}, set(KINDS))
        self.assertEqual({(row["passes"], len(row["boxes"])) for row in self.pages}, {(2, 1)})
        with open(os.path.join(os.path.dirname(HELD_PAGES), "results", "held_pages_own_clock_design.json")) as handle:
            self.assertEqual(self.design["body"], json.load(handle)["body"])

    def test_a_page_is_named_as_its_captures_will_be(self):
        urls = {row["port"]: row["url"] for row in self.pages}
        self.assertEqual((urls[18201], urls[18200]), ("http://pages:18201/a/b.html", "http://pages:18200/"))
        # A design written without the paths is given them, and keeps the rest.
        bare = {**self.design, "pages": [{**row, "url": "http://pages:%d/" % row["port"]} for row in self.pages]}
        self.assertEqual(forty.with_served_paths(bare, self.serve), self.design)

    def test_the_work_is_balanced_longest_first(self):
        work = collections.Counter()
        for row in self.pages:
            work[row["boxes"][0]] += row["estimatedSeconds"]
        self.assertLessEqual(max(work.values()) - min(work.values()), max(row["estimatedSeconds"] for row in self.pages))
        self.assertEqual([row["port"] for row in self.pages if row["boxes"] == ["b1"]][0], 18239)

    def test_the_order_is_reversed_on_every_other_page_of_a_box(self):
        orders = [row["order"] for row in self.pages if row["boxes"] == ["b2"]]
        self.assertEqual(orders[:3], [["guidepup", "own", "own", "guidepup"], ["own", "guidepup", "guidepup", "own"],
                                      ["guidepup", "own", "own", "guidepup"]])

    def test_a_page_that_timed_out_in_the_gate_counts_as_52_minutes(self):
        self.assertEqual(forty.estimate(18116, {18116: 522}), 3120)
        self.assertEqual(forty.estimate(18100, {18100: 100}), 284)


class Gate(unittest.TestCase):
    def test_a_page_weighs_its_median_capture(self):
        with tempfile.TemporaryDirectory() as root:
            run = Run(root)
            for minutes in (1, 2, 9):
                run.job("18100", "guidepup", seconds=minutes)
            self.assertEqual(forty.gate_seconds(root), {18100: 120})


class Readers(unittest.TestCase):
    def test_only_the_captured_page_being_hidden_counts(self):
        found, _ = read(lambda run: (run.page("1"), run.job("2", "guidepup", held=mark(later_hidden=True))))
        self.assertEqual(found["readers"]["guidepup"]["captures"], [])

    def test_a_capture_kept_from_the_judge_is_counted_and_marked(self):
        found, _ = read(lambda run: run.page("1"), pages=("1",),
                        kept=lambda run: run.job("1", "own", failed=True, box="dropped"))
        row, = found["readers"]["own"]["captures"]
        self.assertEqual((row["box"], row["judged"], row["secondTry"], row["kinds"]), ("dropped", False, None, ["failed"]))

    def test_a_job_that_never_started_is_listed_for_its_reader(self):
        def build(run):
            run.page("1")
            folder = os.path.join(run.root, "fj-none")
            os.makedirs(folder)
            with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
                json.dump({"job": "fj-none", "submittedAt": "2026-12-26T11:00:00", "body": {"screenReaderBackend": "own"},
                           "pages": ["http://pages.test:1/"], "captures": []}, handle)

        found, _ = read(build, pages=("1",))
        self.assertEqual([one["job"] for one in found["readers"]["own"]["unstartedJobs"]], ["fj-none"])
        self.assertEqual(found["readers"]["guidepup"]["unstartedJobs"], [])

    def test_a_capture_counted_against_ours_is_not_listed_from(self):
        def build(run):
            run.job("1", "guidepup", "a")
            run.job("1", "guidepup", "a")
            run.job("1", "own", "a o", held=mark(hidden=True))
            run.job("1", "own", "a o")

        found, _ = read(build, pages=("1",))
        self.assertEqual(found["oneSided"], [])
        self.assertEqual(found["valuesGivenByExactlyTwo"], {"count": 0, "pagesCounted": 0})

    def test_a_page_without_4_counted_captures_is_left_out_of_the_count_of_two(self):
        def build(run):
            run.job("1", "guidepup", "a g")
            run.job("1", "guidepup", "a g")
            run.job("1", "own", "a")

        found, _ = read(build, pages=("1",))
        self.assertEqual(found["valuesGivenByExactlyTwo"], {"count": 0, "pagesCounted": 0})

    def test_a_page_with_no_capture_at_all_is_named(self):
        found, _ = read(lambda run: run.page("1"))
        self.assertEqual(found["pagesAReaderDidNotRead"], [{"page": "2", "counted": {"guidepup": 0, "own": 0}}])

    def test_a_pair_is_the_two_captures_of_one_pass(self):
        def build(run):
            run.job("1", "guidepup", seconds=5)
            run.job("1", "guidepup", seconds=9)
            run.job("1", "own", failed=True)
            run.job("1", "own", seconds=2)
            run.job("1", "own", failed=True)

        found, _ = read(build, pages=("1",))
        self.assertEqual(found["savingByKind"]["news"], {"pairs": 1, "guidepup": 540.0, "own": 120.0, "saved": 0.7778})

    def test_each_kind_of_trouble_is_counted_against_the_reader_it_happened_to(self):
        def build(run):
            run.job("1", "guidepup", failed=True)
            run.job("1", "guidepup", held=mark(void=True))
            run.job("1", "guidepup", held=mark(hidden=True))
            run.job("1", "own", held=mark(hidden=True))
            run.job("1", "own", fault=own_clock.NO_DOCUMENT)
            run.job("1", "guidepup")

        found, judged = read(build, pages=("1",))
        counts = {backend: row["counts"] for backend, row in found["readers"].items()}
        self.assertEqual(counts["guidepup"], {"failed": 1, "void": 1, "hidden": 1, "noDocument": 0})
        self.assertEqual(counts["own"], {"failed": 1, "void": 0, "hidden": 1, "noDocument": 1})
        # The hidden one took the failed one's place as its second try.
        self.assertEqual([row["secondTry"] for row in found["readers"]["guidepup"]["captures"]], [False, False, True])
        # A hidden capture of guidepup's is counted and changes no rule.
        self.assertEqual(len(judged["countedAgainstOurs"]), 2)

    def test_a_second_try_that_fails_is_marked(self):
        def build(run):
            run.job("1", "guidepup", failed=True)
            run.job("1", "guidepup")
            run.job("1", "own")
            run.job("1", "own")
            run.job("1", "guidepup", failed=True)

        found, _ = read(build, pages=("1",))
        self.assertEqual([row["secondTry"] for row in found["readers"]["guidepup"]["captures"]], [False, True])

    def test_only_values_both_captures_of_one_reader_gave_are_one_sided(self):
        found, judged = read(lambda run: run.page("1", guidepup=("a g h", "a g"), own=("a o", "a o")), pages=("1",))
        numbers = {(row["onlyOn"], row["value"]) for row in found["oneSided"]}
        # g and o are in both captures of one side; h in one only.
        self.assertEqual(sorted(side for side, _ in numbers), ["guidepup", "own"])
        self.assertEqual(len(judged["pages"]["1"]["oneSided"]), 3)
        self.assertEqual(found["oneSided"][0]["counted"], {"guidepup": 2, "own": 2})

    def test_values_given_by_exactly_two_of_four_are_counted(self):
        # g (guidepup twice) and x (one of each) are in 2 captures; a in 4, y in 1.
        found, _ = read(lambda run: run.page("1", guidepup=("a g x", "a g"), own=("a x y", "a")), pages=("1",))
        self.assertEqual(found["valuesGivenByExactlyTwo"], {"count": 2, "pagesCounted": 1})

    def test_a_page_one_reader_did_not_read_is_named_and_not_listed(self):
        def build(run):
            run.page("1")
            run.job("2", "guidepup", failed=True)
            run.job("2", "guidepup", failed=True)
            run.job("2", "own", "a b")
            run.job("2", "own", "a c")
            run.job("2", "guidepup", failed=True)
            run.job("2", "guidepup", failed=True)

        found, judged = read(build)
        self.assertEqual(found["pagesAReaderDidNotRead"], [{"page": "2", "counted": {"guidepup": 0, "own": 2}}])
        self.assertEqual(found["oneSided"], [])
        self.assertTrue([row for row in judged["pages"]["2"]["oneSided"] if row["captures"] == 2])
        self.assertEqual(judged["outcome"], "open")

    def test_the_time_saved_is_given_by_kind(self):
        found, _ = read(lambda run: run.page("1"), pages=("1",))
        self.assertEqual(found["savingByKind"]["news"]["pairs"], 2)
        self.assertEqual((found["savingByKind"]["news"]["guidepup"], found["savingByKind"]["news"]["own"]), (600.0, 360.0))


class Judge(unittest.TestCase):
    def test_one_box_and_2_captures_a_page_are_judged_with_each_left_out(self):
        def build(run):
            run.page("1")
            run.page("2")

        _, judged = read(build)
        self.assertEqual((judged["outcome"], len(judged["leftOut"]), judged["emptyPlaces"]), ("match", 8, []))


if __name__ == "__main__":
    unittest.main()
