"""held_pages/eight_pages.py on made-up captures (A11-1033)."""

import json
import os
import tempfile
import unittest

import test_held_pages_forty as forty_test

judge = forty_test.judge
own_clock = forty_test.own_clock
with forty_test.unittest.mock.patch.dict(forty_test.sys.modules, {"forty_pages": forty_test.forty}):
    eight = forty_test.load("eight_pages", "held_pages_eight")

PORTS = (18114, 18122, 18123, 18157, 18176, 18128, 18129, 18158)
ANNOUNCED = "interaction.routeChange.announced"


class Run:
    """Fetched jobs of one capture each."""

    def __init__(self, root):
        self.root, self.number = root, 0
        os.makedirs(root)

    def job(self, port, backend, announced="x", box="real-box", seconds=None, names=(), links=(), first="a",
            replaced=False, failed=False, name=None, worker=eight.WORKER, extra=None):
        self.number += 1
        name = name or "fj-%s-%03d" % (os.path.basename(self.root), self.number)
        folder = os.path.join(self.root, name)
        os.makedirs(folder)
        diagnostics = [{"event": "nvdaStart", "ok": True, "reused": False}, forty_test.mark(),
                       {"event": "browseBufferRefreshed", "documentReplaced": replaced}]
        capture = {"environment": {"screenReaderBackend": backend}, "diagnostics": diagnostics, "transcript": [first, "b"],
                   "structure": {"links": list(links)},
                   "interaction": {"routeChange": {"announced": announced}, "focusReveal": {"revealedNames": list(names)}}}
        with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
            json.dump({"capture": capture}, handle)
        url = "http://pages.test:%d/" % port
        entry = {"page": url, "box": box, "file": "p.json", "status": "failed" if failed else "done", "httpStatus": 200,
                 "error": None, "startedAt": "2026-12-26T10:00:00.000Z",
                 "finishedAt": "2026-12-26T10:%02d:00.000Z" % (seconds or (10 if backend == "guidepup" else 6))}
        with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
            json.dump({"job": name, "submittedAt": "2026-12-26T10:00:00.%06d" % self.number, "pages": [url],
                       "boxes": [{"name": box}], "body": {"screenReaderBackend": backend, **(extra or {})},
                       "trial": {"version": worker}, "captures": [entry]}, handle)
        return name


def design_of(theirs):
    return {"worker": eight.WORKER, "body": {}, "pages": [{"port": port, "kind": "gov", "url": "http://pages:%d/" % port, "passes": 2, "boxes": ["joined"],
                       "guidepupJobs": theirs.get(port, [])} for port in PORTS]}


def run(root, theirs_of=lambda port: ("x", "x"), ours_of=lambda port: ("x", "x"), ours_seconds=6, theirs_minutes=None, **ours_extra):
    """(design, the two source folders, our job ids) with two captures of each reader on every page."""
    theirs, mine = Run(os.path.join(root, "theirs")), Run(os.path.join(root, "mine"))
    named, ours = {}, []
    for port in PORTS:
        named[port] = [theirs.job(port, "guidepup", value, box="their-box", seconds=theirs_minutes) for value in theirs_of(port)]
        ours += [mine.job(port, "own", value, box="our-box", seconds=ours_seconds, **ours_extra.get("p%d" % port, {}))
                 for value in ours_of(port)]
    return design_of(named), [theirs.root, mine.root], ours


def answered(root, **options):
    design, sources, ours = run(root, **options)
    out = os.path.join(root, "joined")
    eight.join(design, sources, ours, out)
    design_path = os.path.join(root, "design.json")
    with open(design_path, "w", encoding="utf-8") as handle:
        json.dump(design, handle)
    judged, _ = own_clock.judge_run(out, own_clock.read_design(design_path), trials=200)
    return eight.answers(design, out, judged), judged


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


class Design(unittest.TestCase):
    def test_names_our_boxes_and_guidepups_jobs_only(self):
        rows = [{"port": port, "kind": "gov", "served": "h", "url": "u%d" % port} for port in PORTS + (1,)]
        judge_design = {"pages": rows, "comparedBuild": 1, "guidepup": "g", "body": {}}
        tsv = ["j1\tb\tguidepup\t18114\tfirst\tt", "j2\tb\town\t18114\tfirst\tt", "j3\tb\tguidepup\t1\tfirst\tt"]
        found = {row["port"]: row for row in eight.design(judge_design, tsv)["pages"]}
        self.assertEqual(set(PORTS), set(found))
        self.assertEqual(["j1"], found[18114]["guidepupJobs"])
        self.assertEqual(("a11y-worker-16", ["joined"], 2), (found[18114]["ourBox"], found[18114]["boxes"], found[18114]["passes"]))
        self.assertEqual("a11y-worker-14", found[18128]["ourBox"])


class Join(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name
        self.design, self.sources, self.ours = run(self.root)
        self.out = os.path.join(self.root, "joined")

    def test_copies_name_one_box_and_originals_are_unchanged(self):
        original = os.path.join(self.sources[1], self.ours[0], "manifest.json")
        before = read(original)
        eight.join(self.design, self.sources, self.ours, self.out)
        copied = json.loads(read(os.path.join(self.out, self.ours[0], "manifest.json")))
        self.assertEqual(("joined", "our-box"), (copied["captures"][0]["box"], copied["captures"][0]["capturedOn"]))
        self.assertEqual([{"name": "joined", "capturedOn": "our-box"}], copied["boxes"])
        self.assertEqual(before, read(original))
        self.assertEqual(32, len(os.listdir(self.out)))

    def refuses(self, words, ours=None, design=None):
        with self.assertRaisesRegex(ValueError, words):
            eight.join(design or self.design, self.sources, self.ours if ours is None else ours, self.out)

    def test_refuses_an_output_folder_that_is_not_empty(self):
        os.makedirs(os.path.join(self.out, "x"))
        self.refuses("not empty")

    def test_refuses_a_guidepup_job_the_design_does_not_name(self):
        extra = Run(os.path.join(self.root, "extra")).job(18114, "guidepup")
        self.sources.append(os.path.join(self.root, "extra"))
        self.refuses("not one of the design's guidepup jobs", self.ours + [extra])

    def test_refuses_a_page_the_design_does_not_name(self):
        extra = Run(os.path.join(self.root, "extra")).job(1, "own")
        self.sources.append(os.path.join(self.root, "extra"))
        self.refuses("does not name", self.ours + [extra])

    def test_refuses_more_captures_than_places_and_second_tries(self):
        more = Run(os.path.join(self.root, "extra"))
        jobs = [more.job(18114, "own") for _ in range(3)]
        self.sources.append(more.root)
        self.refuses("more captures", self.ours + jobs)

    def refuses_ours(self, words, port=18114, **job):
        extra = Run(os.path.join(self.root, "extra"))
        added = extra.job(port, "own", **job)
        self.sources.append(extra.root)
        self.refuses(words, self.ours + [added])

    def test_refuses_ours_from_another_release(self):
        self.refuses_ours("not captured on worker", box="our-box", worker="0.30.21")

    def test_refuses_ours_with_another_body(self):
        self.refuses_ours("design's body", box="our-box", extra={"steps": 1})

    def test_refuses_a_page_of_ours_on_two_boxes(self):
        self.refuses_ours("more than one box", box="other-box")

    def test_refuses_a_job_named_twice_or_not_fetched(self):
        self.refuses("named twice", self.ours + self.ours[:1])
        self.refuses("not fetched", self.ours + ["fj-none"])


class Answers(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name

    def test_each_announced_answer(self):
        theirs = {18122: ("name", "name"), 18123: ("", ""), 18128: (None, None), 18176: ("", "Loading page")}
        ours = {18122: ("", ""), 18123: ("", ""), 18128: ("", "Loading page"), 18176: ("Loading page", "Loading page")}
        (result, detail), _ = answered(self.root, theirs_of=lambda p: theirs.get(p, ("x", "x")),
                                       ours_of=lambda p: ours.get(p, ("x", "x")))
        pages = result["pages"]
        self.assertEqual(["differs", "same", "guidepup gave none", "same"],
                         [pages[p]["announced"] for p in (18122, 18123, 18128, 18176)])
        self.assertEqual([False, True], [pages[p]["guidepupOwnDiffer"] for p in (18122, 18176)])
        self.assertTrue(pages[18122]["valuesThatDiffer"])
        self.assertEqual([], pages[18123]["valuesThatDiffer"])
        self.assertEqual({"guidepup": ["name", "name"], "own": ["", ""]}, detail[18122]["announced"])
        self.assertNotIn("Loading page", json.dumps(result))
        self.assertFalse(result["A11-1012#1"]["passes"])

    def test_a_value_where_guidepup_gave_one_skipped_probe_and_one_value(self):
        self.assertEqual("ours gave none", eight.announced_of(["x", "x"], [None, None]))
        self.assertEqual("same", eight.announced_of(["x", "x"], ["x", None]))
        self.assertEqual("ours gave none", eight.announced_of([None, "x"], [None]))
        self.assertEqual("same", eight.announced_of([None, "x"], ["x"]))
        self.assertEqual("no capture of ours", eight.announced_of(["x"], []))

    def saving(self, minutes):
        (result, _), _ = answered(self.root + "/%d" % int(minutes * 100), ours_seconds=minutes)
        return result["A11-1012#2"]

    def test_the_saving_above_and_below_the_bar(self):
        self.assertEqual({"passes": True, "saved": 0.4}, self.saving(6))
        self.assertEqual({"passes": False, "saved": 0.3}, self.saving(7))

    def test_a_saving_of_exactly_35_percent_does_not_pass(self):
        (result, _), _ = answered(self.root, theirs_minutes=20, ours_seconds=13)
        self.assertEqual({"passes": False, "saved": 0.35}, result["A11-1012#2"])

    def test_one_different_value_of_two_is_differs(self):
        self.assertEqual("differs", eight.announced_of(["x", "x"], ["x", "y"]))

    def test_a_row_that_did_not_count_has_no_time(self):
        rows = [{"page": "18114", "box": "joined", "pass": number, "backend": "own", "state": state, "seconds": seconds}
                for number, state, seconds in ((1, "counted", 10), (2, "void", 90))]
        self.assertEqual(10, eight.seconds_of(rows, {"18114": 18114}, (18114,))["median"]["own"])

    def test_medians_are_over_the_pages_asked(self):
        (result, _), _ = answered(self.root)
        self.assertEqual({"guidepup": 600.0, "own": 360.0}, result["seconds"]["eightPages"]["median"])
        self.assertEqual(0.4, result["seconds"]["eightPages"]["savedByMedian"])
        self.assertEqual(16, result["seconds"]["eightPages"]["pairTotals"]["pairs"])
        self.assertEqual(10, result["seconds"]["A11-1012Pages"]["pairTotals"]["pairs"])

    def test_the_named_values_present_and_absent(self):
        (result, _), _ = answered(self.root, p18128={"names": ["5 suggestions available"]},
                                  p18129={"links": ["content info landmark, x"]},
                                  p18158={"first": "clickable", "replaced": True})
        self.assertEqual({18128: [True, True], 18129: [True, True], 18158: [True, True]}, result["A11-1013#1"]["pages"])
        self.assertTrue(result["A11-1013#1"]["passes"])
        self.assertEqual([True, True], result["pages"][18158]["reloaded"]["own"])
        self.assertEqual([False, False], result["pages"][18158]["reloaded"]["guidepup"])

    def test_a_named_value_absent_fails_the_line(self):
        (result, _), _ = answered(self.root, p18128={"names": ["suggestions", "available"]},
                                  p18129={"links": ["content info landmark"]}, p18158={"first": "heading"})
        self.assertEqual({18128: [False, False], 18129: [True, True], 18158: [False, False]}, result["A11-1013#1"]["pages"])
        self.assertFalse(result["A11-1013#1"]["passes"])

    def test_clickable_after_the_first_line_is_not_the_first_line(self):
        self.assertFalse(eight.named_value(18158, {"parts": {"transcript": ["heading", "clickable"]}}, {}))

    def test_a_page_with_one_counted_capture_of_ours_holds_neither_line(self):
        good = {"p18128": {"names": ["5 suggestions available"]}, "p18129": {"links": ["content info landmark"]},
                "p18158": {"first": "clickable"}}
        design, sources, ours = run(self.root, **good)
        out = os.path.join(self.root, "joined")
        eight.join(design, sources, ours, out)
        dropped = {ours[0], ours[2 * PORTS.index(18128)]}
        rows = [{"job": job, "state": "failed" if job in dropped else "counted", "page": str(port), "backend": backend,
                 "box": "joined", "pass": number, "seconds": 1}
                for index, port in enumerate(PORTS)
                for backend, jobs in (("guidepup", design["pages"][index]["guidepupJobs"]), ("own", ours[2 * index:][:2]))
                for number, job in enumerate(jobs, 1)]
        result, _ = eight.answers(design, out, {"captures": rows, "pages": {}})
        self.assertEqual("same", result["pages"][18114]["announced"])
        self.assertEqual(1, result["pages"][18114]["countedOfOurs"])
        self.assertFalse(result["A11-1012#1"]["passes"])
        self.assertFalse(result["A11-1013#1"]["passes"])

    def test_a_capture_that_failed_is_not_read(self):
        design, sources, ours = run(self.root)
        failed = os.path.join(sources[1], ours[0], "manifest.json")
        manifest = json.loads(read(failed))
        manifest["captures"][0]["status"] = "failed"
        with open(failed, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle)
        out = os.path.join(self.root, "joined")
        eight.join(design, sources, ours, out)
        judged = {"captures": [{"job": job, "state": "failed" if job == ours[0] else "counted", "page": "%d" % port,
                                "backend": backend, "box": "joined", "pass": 1, "seconds": 1}
                               for port in PORTS for job, backend in
                               [(j, "guidepup") for j in design["pages"][PORTS.index(port)]["guidepupJobs"]]
                               + [(j, "own") for j in ours[2 * PORTS.index(port):][:2]]], "pages": {}}
        result, _ = eight.answers(design, out, judged)
        self.assertEqual([ours[1]], result["pages"][PORTS[0]]["jobs"]["own"])


if __name__ == "__main__":
    unittest.main()
