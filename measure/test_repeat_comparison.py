"""repeat_comparison.py on hand-written fleet jobs, and its void rule on the stored captures of earlier runs."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

import repeat_comparison

PAGE = "http://pages.test:18117/"
FRESH = {"event": "nvdaStart", "ok": True, "reused": False}
REUSED = {"event": "nvdaStart", "ok": True, "reused": True, "captures": 2}
ADOPTED = {"event": "nvdaStart", "ok": True, "adopted": True}
BARE = {"event": "headingFromTop", "kind": "before", "firstLink": {"read": True, "link": None}}
STAYED_EMPTY = {"event": "keyboardReturn", "reload": {"reloaded": True, "stayedEmpty": True}}


def job(root, number, backend, box, links=("Home, link",), heading="News", marks=(FRESH,), status="done", page=PAGE, seconds=100, error=None):
    folder = os.path.join(root, "fj-%03d" % number)
    os.makedirs(folder)
    capture = {"environment": {"screenReaderBackend": backend, "workerCode": "abc"}, "diagnostics": list(marks),
               "structure": {"links": list(links)}, "interaction": {"routeChange": {"headingAfter": heading}}}
    with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
        json.dump({"capture": capture}, handle)
    entry = {"page": page, "box": box, "file": "p.json", "status": status, "httpStatus": 200, "error": error,
             "startedAt": "2026-12-24T10:00:00.000Z", "finishedAt": "2026-12-24T10:%02d:%02d.000Z" % divmod(seconds, 60)}
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump({"job": "fj-%03d" % number, "submittedAt": "2026-12-24T10:00:%06.3f" % (number / 1000),
                   "body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)


def captures_of(specs):
    if not specs:
        return []
    with tempfile.TemporaryDirectory() as root:
        for number, spec in enumerate(specs):
            job(root, number, **spec)
        return repeat_comparison.read_jobs(root)


def one(backend, box, **more):
    return {"backend": backend, "box": box, **more}


def run(theirs=("News",) * 4, ours=("News",) * 4, boxes=("a", "b")):
    """Guidepup's four then ours on each box, the headings as given (a string of letters works)."""
    return [one(backend, box, heading=heading) for box in boxes
            for backend, headings in (("guidepup", theirs), ("own", ours)) for heading in headings]


def measure(specs, earlier=(), boxes=2, passes=4):
    return repeat_comparison.report(captures_of(specs), captures_of(list(earlier)), 1, boxes, passes)


def field(result, name="interaction.routeChange.headingAfter"):
    return result["pages"]["18117"]["fields"][name]


class Permutation(unittest.TestCase):
    def p(self, first, second):
        return repeat_comparison.permutation_test([(list(box[:4]), list(box[4:])) for box in (first, second)])

    def test_all_equal(self):
        self.assertEqual(self.p("AAAAAAAA", "AAAAAAAA"), (4900, 4900))

    def test_both_alternating_alike(self):
        self.assertEqual(self.p("ABABABAB", "ABABABAB"), (4900, 4900))

    def test_apart_on_both_boxes(self):
        self.assertEqual(self.p("AAAABBBB", "AAAABBBB"), (4, 4900))

    def test_apart_on_one_box(self):
        self.assertEqual(self.p("AAAABBBB", "AAAAAAAA"), (140, 4900))

    def test_three_of_four_apart_on_one_box(self):
        self.assertEqual(self.p("AAAAABBB", "AAAAAAAA"), (350, 4900))

    def test_labels_are_swapped_within_a_box_and_never_across(self):
        # Across boxes, four A and four B of each backend would look alike.
        self.assertEqual(self.p("AAAABBBB", "BBBBAAAA"), (4, 4900))


class Rule(unittest.TestCase):
    def test_the_same_values_match_and_no_field_varied(self):
        result, _ = measure(run())
        self.assertEqual((result["verdict"], result["incomplete"]), ("match", False))
        self.assertEqual((result["pages"]["18117"]["fields"], result["pages"]["18117"]["fieldsAlike"]), ({}, 2))

    def test_more_different_than_guidepup_from_itself_is_no_match(self):
        specs = run("AAAA", "BBBB", boxes=("a",)) + run("AAAA", "AAAA", boxes=("b",))
        row = field(measure(specs, earlier=[one("guidepup", "c", heading="B")])[0])
        self.assertEqual((row["p"], row["decidedBy"], row["result"]), (0.0286, ["moreDifferent"], "no match"))
        self.assertEqual((row["guidepupPairs"], row["ownPairs"]), ([0, 12], [16, 32]))

    def test_a_difference_chance_gives_is_a_match(self):
        specs = run("AAAA", "ABBB", boxes=("a",)) + run("AAAA", "AAAA", boxes=("b",))
        result, _ = measure(specs, earlier=[one("guidepup", "c", heading="B")])
        self.assertEqual((field(result)["p"], field(result)["result"], result["verdict"]), (0.0714, "match", "match"))

    def test_a_value_guidepup_never_gave_is_new(self):
        result, detail = measure(run(ours=["News"] * 3 + ["Sport"]))
        self.assertEqual((field(result)["new"], field(result)["decidedBy"], result["verdict"]), (1, ["new"], "no match"))
        self.assertEqual(detail["fields"]["18117"]["interaction.routeChange.headingAfter"]["new"], ['"Sport"'])

    def test_a_value_only_an_earlier_run_gave_is_not_new(self):
        result, _ = measure(run(ours=["News"] * 3 + ["Sport"]), earlier=[one("guidepup", "c", heading="Sport")])
        self.assertEqual((field(result)["new"], result["verdict"]), (0, "match"))

    def test_an_earlier_void_capture_one_of_ours_and_an_earlier_empty_value_license_nothing(self):
        for heading, earlier in (("Sport", one("guidepup", "c", heading="Sport", marks=[REUSED])),
                                 ("Sport", one("own", "c", heading="Sport")),
                                 ("", one("guidepup", "c", heading="")),
                                 (None, one("guidepup", "c", heading=None))):
            result, _ = measure(run(ours=["News"] * 3 + [heading]), earlier=[earlier])
            self.assertEqual(field(result)["new"], 1, (heading, earlier))

    def test_a_value_ours_never_gave_is_missing_however_high_p_is(self):
        result, _ = measure(run(["News"] * 3 + ["Sport"], ["News"] * 4, boxes=("a",)) + run(boxes=("b",)))
        row = field(result)
        self.assertEqual((row["missing"], row["decidedBy"], result["verdict"]), (1, ["missing"], "no match"))
        self.assertGreater(row["p"], 0.5)

    def test_null_and_empty_from_guidepup_are_never_missing(self):
        for empty in ("", None):
            result, _ = measure(run(["News", "News", "News", empty], ["News"] * 4))
            self.assertEqual((field(result)["missing"], field(result)["result"]), (0, "match"))

    def test_a_list_is_compared_whole_and_its_items_are_its_values(self):
        specs = run()
        specs[4] = {**specs[4], "links": ("Home, link", "Home, link")}
        row = field(measure(specs)[0], "structure.links")
        self.assertEqual((row["new"], row["missing"], row["ownPairs"]), (0, 0, [4, 32]))


class Places(unittest.TestCase):
    def states(self, result, backend="own", box="a"):
        return [(row["pass"], row["secondTry"], row["state"]) for row in result["captures"]
                if (row["backend"], row["box"]) == (backend, box) and row["pass"] == 1]

    def with_first_of_ours(self, **change):
        specs = run()
        specs[4] = {**specs[4], **change}
        return specs

    def test_a_reused_or_adopted_nvda_or_no_start_mark_is_void(self):
        for marks in ([REUSED], [ADOPTED], [], [FRESH, REUSED]):
            result, _ = measure(self.with_first_of_ours(marks=marks))
            self.assertEqual(self.states(result), [(1, False, "void")], marks)
            self.assertEqual((result["verdict"], result["incomplete"]), ("no match", True))

    def test_a_failed_start_beside_a_fresh_one_is_not_void(self):
        result, _ = measure(self.with_first_of_ours(marks=[{"event": "nvdaStart", "ok": False}, FRESH]))
        self.assertFalse(result["incomplete"])

    def test_a_second_try_takes_the_empty_place_of_either_kind(self):
        for change, state in (({"marks": [REUSED]}, "void"), ({"status": "failed"}, "failed")):
            result, _ = measure(self.with_first_of_ours(**change) + [one("own", "a")])
            self.assertEqual(self.states(result), [(1, False, state), (1, True, "counted")])
            self.assertEqual((result["verdict"], result["incomplete"]), ("match", False))

    def test_a_second_try_that_fails_too_leaves_the_run_incomplete(self):
        result, _ = measure(self.with_first_of_ours(status="failed") + [one("own", "a", status="failed")])
        self.assertEqual(self.states(result), [(1, False, "failed"), (1, True, "failed")])
        self.assertEqual((result["verdict"], result["incomplete"]), ("no match", True))

    def test_a_bare_or_empty_page_counts_as_it_is(self):
        for mark in (BARE, STAYED_EMPTY):
            result, _ = measure(self.with_first_of_ours(marks=[FRESH, mark]))
            self.assertEqual(self.states(result), [(1, False, "counted")])
            self.assertEqual(result["emptyPages"], {"guidepup": 0, "own": 1})
            with self.assertRaisesRegex(ValueError, "5 captures of 18117 on a with own; keep 4"):
                measure(self.with_first_of_ours(marks=[FRESH, mark]) + [one("own", "a")])

    def test_an_empty_page_the_worker_ended_with_an_error_gets_no_second_try(self):
        specs = self.with_first_of_ours(status="failed", marks=[FRESH, STAYED_EMPTY])
        self.assertTrue(measure(specs)[0]["incomplete"])
        with self.assertRaisesRegex(ValueError, "keep 4"):
            measure(specs + [one("own", "a")])

    def test_more_captures_than_the_passes_are_refused(self):
        with self.assertRaisesRegex(ValueError, "5 captures of 18117 on a with own; keep 4"):
            measure(run() + [one("own", "a")])

    def test_a_page_the_run_never_reached_is_incomplete(self):
        result = repeat_comparison.report(captures_of(run()), [], 2, 2, 4)[0]
        self.assertEqual((result["verdict"], result["incomplete"]), ("no match", True))

    def test_a_page_with_an_empty_place_is_no_match_though_its_fields_agree(self):
        for specs in ([{**spec, "status": "failed"} if spec["backend"] == "own" else spec for spec in run()],
                      [{**spec, "status": "failed"} for spec in run()]):
            page = measure(specs)[0]["pages"]["18117"]
            self.assertEqual((page["incomplete"], page["result"]), (True, "no match"))

    def test_the_figures_name_each_capture_and_hold_no_page_text_or_address(self):
        specs = run(ours=["News"] * 3 + ["Secret heading"])
        specs[0] = {**specs[0], "status": "failed", "error": "Secret title at %s" % PAGE}
        result, detail = measure(specs + [one("guidepup", "a")])
        self.assertIn("Secret title", detail["failures"]["fj-000"])
        written = json.dumps(result)
        for text in ("Secret heading", "News", "Home, link", "Secret title", "pages.test"):
            self.assertNotIn(text, written)
        self.assertEqual({row["job"] for row in result["captures"]}, {"fj-%03d" % number for number in range(17)})
        self.assertEqual({(row["nvdaFresh"], row["workerCode"]) for row in result["captures"]}, {(True, "abc")})

    def test_the_saving_is_over_counted_pairs(self):
        specs = [{**spec, "seconds": 80 if spec["backend"] == "own" else 100} for spec in run()]
        self.assertEqual(measure(specs)[0]["saving"]["overall"], 0.2)
        specs[4] = {**specs[4], "seconds": 500, "marks": [REUSED]}
        saving = measure(specs)[0]["saving"]
        self.assertEqual((saving["overall"], saving["pairs"]), (0.2, 7))


class Command(unittest.TestCase):
    def test_it_writes_figures_and_detail_from_job_folders(self):
        with tempfile.TemporaryDirectory() as root:
            jobs, earlier, out, detail = (os.path.join(root, name) for name in ("jobs", "earlier", "out.json", "detail.json"))
            for number, spec in enumerate(run()):
                job(jobs, number, **spec)
            job(earlier, 0, "guidepup", "c")
            repeat_comparison.main(["--jobs", jobs, "--earlier", earlier, "--pages", "1", "--boxes", "2", "--passes", "4",
                                    "--out", out, "--detail", detail])
            with open(out, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["verdict"], "match")
            self.assertTrue(os.path.isfile(detail))

    def test_a_job_that_never_started_is_named_and_takes_no_place(self):
        with tempfile.TemporaryDirectory() as root:
            jobs, out = os.path.join(root, "jobs"), os.path.join(root, "out.json")
            for number, spec in enumerate(run()):
                job(jobs, number, **spec)
            os.makedirs(os.path.join(jobs, "fj-gone"))
            with open(os.path.join(jobs, "fj-gone", "manifest.json"), "w", encoding="utf-8") as handle:
                json.dump({"job": "fj-gone", "submittedAt": "2026-12-24T09:00:00.000Z", "body": {"screenReaderBackend": "own"},
                           "pages": [PAGE], "boxes": [], "captures": []}, handle)
            repeat_comparison.main(["--jobs", jobs, "--earlier", jobs, "--pages", "1", "--boxes", "2", "--passes", "4", "--out", out])
            with open(out, encoding="utf-8") as handle:
                written = json.load(handle)
        self.assertEqual(written["unstartedJobs"], [{"job": "fj-gone", "backend": "own", "pages": ["18117"]}])
        self.assertEqual((written["verdict"], len(written["captures"])), ("match", 16))

    def test_it_starts_as_its_docstring_says_it_is_run(self):
        script = os.path.abspath(repeat_comparison.__file__)
        finished = subprocess.run([sys.executable, "-I", script, "--help"], capture_output=True, text=True, cwd="/")
        self.assertEqual(finished.returncode, 0, finished.stderr)

    def test_a_folder_with_no_job_is_refused(self):
        with tempfile.TemporaryDirectory() as root, self.assertRaisesRegex(ValueError, "no job in"):
            repeat_comparison.read_jobs(root)


KEPT = os.path.expanduser("~/.local/share/a11ign")


@unittest.skipUnless(os.path.isdir(os.path.join(KEPT, "a11-939-comparison")) and os.path.isdir(os.path.join(KEPT, "a11-943-captures")),
                     "the stored captures of the third and fourth comparisons and of A11-943 are on the agents host only")
class StoredCaptures(unittest.TestCase):
    def void(self, folder):
        captures = repeat_comparison.read_jobs(os.path.join(KEPT, folder))
        return [(one["page"], one["box"].removeprefix("a11y-worker-"), one["backend"]) for one in captures
                if repeat_comparison.state_of(one) == "void"]

    def test_the_third_comparisons_first_guidepup_captures_on_two_boxes(self):
        self.assertEqual(self.void("a11-939-comparison/third"), [("18174", "14", "guidepup"), ("18182", "7", "guidepup")])

    def test_the_fourth_comparisons_same_two_places_and_both_second_tries(self):
        self.assertEqual(self.void("a11-939-comparison/cmp"), [("18174", "14", "guidepup"), ("18182", "7", "guidepup"),
                                                             ("18182", "7", "own"), ("18182", "7", "own")])

    def test_the_second_and_third_of_each_backend_in_a11_943s_six(self):
        six = [one for one in repeat_comparison.read_jobs(os.path.join(KEPT, "a11-943-captures")) if one["page"] == "18182"]
        self.assertEqual([(one["backend"], repeat_comparison.state_of(one)) for one in six],
                         [(backend, state) for backend in ("own", "guidepup") for state in ("counted", "void", "void")])


if __name__ == "__main__":
    unittest.main()
