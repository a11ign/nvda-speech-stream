"""held_pages/announced_draws.py on made-up captures (A11-1035)."""

import collections
import itertools
import json
import os
import tempfile
import unittest
from fractions import Fraction

import test_held_pages_forty as forty_test

with forty_test.unittest.mock.patch.dict(forty_test.sys.modules, {"forty_pages": forty_test.forty}):
    draws = forty_test.load("announced_draws", "held_pages_announced")

GP, OWN = "guidepup", "own"
BOXES = ["a11y-worker-%d" % number for number in (6, 8, 9, 10, 11, 12, 13, 14, 15, 16)]
TIMED_OUT = "route ERROR route timed out after 5000ms"


def said(after, heard=None):
    return 'route "A link, link" -> %s' % json.dumps(after) + ("" if heard is None else " heard=%s" % json.dumps(heard))


def step(*phrases, **more):
    utterances = [{"phrase": phrase, "ms": ms, "from": {"how": "focus"}} for phrase, ms in phrases]
    return {"kind": "activation", "utterances": utterances, "cancels": 0, **more}


def capture(reader, announced="x", log=None, steps=(), box="a11y-worker-6", port=18114, finished=True):
    """(a capture as repeat_comparison reads it, its record)."""
    record = {"interaction": {"routeChange": {"announced": announced}},
              "diagnostics": [{"event": "ownNvdaRecord", "steps": list(steps)},
                              {"event": "interaction", "sweepLog": [said(announced or "")] if log is None else log}]}
    read = {"page": "%d" % port, "box": box, "backend": reader, "job": "fj-1", "finished": finished, "fresh": True,
            "holdVoidReasons": None, "workerCode": "c"}
    return read, record


def rows_of(values_of, causes={}):
    """Rows for `values_of(port, reader)`: eight values, one a box."""
    return [{"port": port, "box": BOXES[number], "reader": reader, "value": value,
             "cause": causes.get((port, reader, number))}
            for port in draws.PORTS for reader in draws.READERS
            for number, value in enumerate(values_of(port, reader))]


def held(served="h"):
    return {"comparedBuild": 1, "body": {"steps": 50},
            "pages": [{"port": port, "served": served, "url": "http://pages:%d/" % port} for port in draws.PORTS]}


SERVE = {"pages": [{"port": port, "served": "h"} for port in draws.PORTS]}


class Layout(unittest.TestCase):
    def check(self, count, breaks):
        pairs = draws.layout(BOXES[:count])
        self.assertEqual(len(pairs), 40)
        for port in draws.PORTS:
            mine = [pair for pair in pairs if pair["port"] == port]
            self.assertEqual(len({pair["box"] for pair in mine}), 8)
            self.assertEqual(sum(pair["first"] == GP for pair in mine), 4)
        loads = collections.Counter(pair["box"] for pair in pairs).values()
        self.assertLessEqual(max(loads) - min(loads), 1)
        queues = {box: sorted((pair["turn"], pair["first"], pair["port"]) for pair in pairs if pair["box"] == box)
                  for box in BOXES[:count]}
        self.assertEqual(sum(a[1] == b[1] for queue in queues.values() for a, b in zip(queue, queue[1:])), breaks)
        # Submitted round by round.
        self.assertEqual([pair["turn"] for pair in pairs], sorted(pair["turn"] for pair in pairs))
        return queues

    def test_ten_boxes(self):
        queues = self.check(10, 0)
        self.assertEqual({len(queue) for queue in queues.values()}, {4})
        # The page order is rotated from box to box.
        self.assertNotEqual([port for _, _, port in queues[BOXES[0]]], [port for _, _, port in queues[BOXES[5]]])

    def test_eight_boxes_break_the_turns_once(self):
        self.assertEqual({len(queue) for queue in self.check(8, 1).values()}, {5})

    def test_refused_box_lists(self):
        for boxes in (BOXES[:7], BOXES + ["a11y-worker-7"], BOXES[:7] + [BOXES[0]], BOXES[:7] + ["a11y-worker-5"]):
            with self.assertRaises(ValueError):
                draws.layout(boxes)


class Design(unittest.TestCase):
    def test_takes_the_pages_of_the_eight_page_design(self):
        found = draws.design(BOXES, SERVE, held())
        self.assertEqual((found["worker"], found["body"], len(found["pairs"])), ("0.30.25", {"steps": 50}, 40))
        self.assertEqual([row["port"] for row in found["pages"]], list(draws.PORTS))
        self.assertEqual(found["rule"], draws.RULE)

    def test_a_page_served_otherwise_is_refused(self):
        with self.assertRaisesRegex(ValueError, "18114"):
            draws.design(BOXES, SERVE, held("other"))


class Rows(unittest.TestCase):
    def row(self, *args, **kwargs):
        self.labels = draws.Labels()
        return draws.row_of(*capture(*args, **kwargs), self.labels)

    def test_no_page_text(self):
        labels = draws.Labels()
        long = "a page's name " * 10
        row = draws.row_of(*capture(OWN, long, steps=[step(("secret words", 3), (long, 5))]), labels)
        self.assertNotIn("name", json.dumps(row))
        self.assertNotIn("secret", json.dumps(row))
        self.assertEqual((row["value"], row["length"]), ("text A", len(long)))
        self.assertEqual(row["first"], {"value": "text B", "length": 12, "ms": 3, "how": "focus"})
        self.assertEqual(row["second"]["value"], "text A")

    def test_the_value_is_the_first_60_characters_and_each_page_has_its_own_names(self):
        labels = draws.Labels()
        self.assertEqual(labels.of(1, "a" * 60 + "b"), labels.of(1, "a" * 60 + "c"))
        self.assertNotEqual(labels.of(1, "a" * 59 + "b"), labels.of(1, "a" * 59 + "c"))
        self.assertEqual(labels.of(2, "other"), "text A")
        for kept in draws.KEPT:
            self.assertEqual(labels.of(1, kept), kept)

    def test_only_the_last_activation_is_the_route(self):
        row = self.row(OWN, "Loading page", steps=[step(("collapsed", 1)), step(("Loading page", 7)), {"kind": "tab"}])
        self.assertEqual((row["first"]["value"], row["first"]["ms"], row["second"]), ("Loading page", 7, None))

    def test_guidepup_gives_no_second_phrase_and_no_time(self):
        row = self.row(GP, "visited")
        self.assertEqual(row["first"], {"value": "visited", "ms": "not given", "how": "not given"})
        self.assertEqual((row["second"], row["endingEvent"]), ("not given", "not given"))

    def test_the_three_causes_of_an_empty_value(self):
        for log, cause in (([said("", "A link")], "left out"), ([said("")], "nothing heard"), ([TIMED_OUT], "timeout"),
                           (["route ERROR no NVDA"], "error"), (["route SECOND-WAIT-AFTER-OWN-STATE caught=false"], "not traced")):
            row = self.row(GP, "", log=log)
            self.assertEqual((row["value"], row["cause"]), ("", cause), log)
        self.assertIsNone(self.row(GP, "visited", log=[said("visited", "x")])["cause"])

    def test_a_timeout_leaves_no_route_step(self):
        row = self.row(OWN, "", log=[TIMED_OUT], steps=[step(("collapsed", 1))])
        self.assertEqual((row["value"], row["first"], row["endingEvent"]), ("", "not given", "not given"))

    def test_no_times_of_ours_where_the_route_was_not_measured(self):
        earlier = [step(("collapsed", 1))]
        for row in (self.row(OWN, "x", finished=False, steps=earlier), self.row(OWN, None, log=[], steps=earlier),
                    self.row(OWN, "", log=["route ERROR no NVDA"], steps=earlier)):
            self.assertEqual((row["first"], row["second"]), ("not given", "not given"))

    def test_no_value_from_a_void_or_failed_capture_or_a_skipped_probe(self):
        for row in (self.row(GP, "x", finished=False), self.row(GP, None, log=[])):
            self.assertIsNone(row["value"])
            self.assertIsNone(row["first"])


class Fisher(unittest.TestCase):
    def test_known_values(self):
        self.assertEqual(round(float(draws.fisher([8, 0], [2, 6])), 4), 0.0070)
        self.assertEqual(round(float(draws.fisher([8, 0], [3, 5])), 4), 0.0256)
        self.assertEqual(draws.fisher([4, 4], [4, 4]), 1)

    def test_three_values(self):
        # Rows of 2 over columns (2, 1, 1): C(4, 2) = 6 ways. The tables weigh 1 (2,0,0), 2 (1,1,0), 2 (1,0,1), 1 (0,1,1).
        self.assertEqual(draws.fisher([2, 0, 0], [0, 1, 1]), Fraction(2, 6))
        self.assertEqual(draws.fisher([1, 1, 0], [1, 0, 1]), 1)


class Pooled(unittest.TestCase):
    def test_against_a_full_listing(self):
        pages = {1: [("a", "b"), ("a", "b"), ("a", "a")], 2: [("c", "a"), ("b", "b")]}
        observed = sum(draws.statistic(pairs) for pairs in pages.values())
        flat = [(page, pair) for page, pairs in pages.items() for pair in pairs]
        listed = []
        for swaps in itertools.product((False, True), repeat=len(flat)):
            swapped = collections.defaultdict(list)
            for (page, pair), swap in zip(flat, swaps):
                swapped[page].append(pair[::-1] if swap else pair)
            listed.append(sum(draws.statistic(pairs) for pairs in swapped.values()))
        expected = Fraction(sum(value >= observed for value in listed), len(listed))
        self.assertEqual(draws.pooled(pages), (observed, expected))
        self.assertLess(expected, 1)

    def test_the_statistic(self):
        self.assertEqual(draws.statistic([("a", "b"), ("a", "a")]), Fraction(1, 3) + 1)


class Reading(unittest.TestCase):
    def test_alike(self):
        found = draws.reading(rows_of(lambda port, reader: ["a"] * 4 + ["b"] * 4))
        self.assertEqual((found["answer"], found["named"], found["tooFew"], found["pooled"]["pairs"]), ("same draw", [], [], 40))
        self.assertEqual(found["pages"][18114]["table"], {GP: {"a": 4, "b": 4}, OWN: {"a": 4, "b": 4}})
        self.assertEqual(found["pages"][18114]["selfDisagreement"][OWN], {"differ": 16, "of": 28})

    def test_one_page_below_is_named(self):
        def values(port, reader):
            return ["a"] * 2 + ["b"] * 6 if (port, reader) == (18122, OWN) else ["a"] * 8

        found = draws.reading(rows_of(values))
        self.assertEqual((found["answer"], found["named"]), ("differs", [18122]))
        self.assertNotIn("addsMost", found)

    def test_only_the_pooled_test_names_the_page_that_adds_most(self):
        def values(port, reader):
            if reader == OWN:
                return ["b"] * 5 + ["a"] * 3 if port == 18157 else ["b"] * 4 + ["a"] * 4
            return ["a"] * 8

        found = draws.reading(rows_of(values))
        self.assertEqual((found["answer"], found["named"], found["addsMost"]), ("differs", [], 18157))
        self.assertEqual(draws.answer_line(found, found), "`differs`, no single page below 0.01 (18157 adds most)")

    def test_the_limits_at_their_edges(self):
        same = rows_of(lambda port, reader: ["a"] * 8)

        def answer(pooled_p, page_p):
            with forty_test.unittest.mock.patch.object(draws, "pooled", return_value=(Fraction(0), pooled_p)), \
                    forty_test.unittest.mock.patch.object(draws, "fisher", return_value=page_p):
                return draws.reading(same)["answer"]

        self.assertEqual(answer(Fraction(51, 1000), Fraction(1, 100)), "same draw")
        self.assertEqual(answer(Fraction(5, 100), Fraction(1, 1)), "differs")
        self.assertEqual(answer(Fraction(1, 1), Fraction(99, 10000)), "differs")

    def test_the_line_says_when_the_second_reading_names_other_pages(self):
        first = {"answer": "differs", "named": [18114], "tooFew": []}
        self.assertEqual(draws.answer_line(first, {**first, "named": [18122]}),
                         "`differs` on 18114, and `differs` on 18122 without the timed-out activations")

    def test_a_missing_value_leaves_its_pair_out_of_the_pooled_test_only(self):
        def values(port, reader):
            return [None] + ["a"] * 7 if (port, reader) == (18114, OWN) else ["a"] * 8

        found = draws.reading(rows_of(values))
        self.assertEqual(found["pooled"]["pairs"], 39)
        self.assertEqual(found["pages"][18114]["table"], {GP: {"a": 8}, OWN: {"a": 7}})

    def test_too_few_below_six(self):
        def few(count):
            def values(port, reader):
                return ["a"] * count + [None] * (8 - count) if (port, reader) == (18176, GP) else ["a"] * 8

            return draws.reading(rows_of(values))

        self.assertEqual((few(6)["tooFew"], few(5)["tooFew"]), ([], [18176]))
        self.assertEqual(draws.answer_line(few(5), few(5)), "`same draw`; too few on 18176")

    def test_the_second_reading_takes_timeouts_out(self):
        def values(port, reader):
            return [""] * 6 + ["a"] * 2 if (port, reader) == (18114, GP) else ["a"] * 8

        rows = rows_of(values, {(18114, GP, number): "timeout" for number in range(6)})
        main_reading, second = draws.reading(rows), draws.reading(rows, without_timeouts=True)
        self.assertEqual((main_reading["named"], second["named"]), ([18114], []))
        self.assertEqual(draws.answer_line(main_reading, second),
                         "`differs` on 18114, and `same draw` without the timed-out activations (too few then on 18114)")
        all_out = rows_of(lambda port, reader: [""] * 8 if (port, reader) == (18114, GP) else ["a"] * 8,
                          {(18114, GP, number): "timeout" for number in range(8)})
        self.assertIn("(too few then on 18114)",
                      draws.answer_line(draws.reading(all_out), draws.reading(all_out, without_timeouts=True)))
        own = rows_of(values, {(18114, GP, number): "left out" for number in range(6)})
        self.assertEqual(draws.reading(own, without_timeouts=True), draws.reading(own))


class JobFolder(unittest.TestCase):
    """A folder of fetched jobs, and the design they are judged by. No tests of its own."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.number = 0
        self.design = {"ticket": "A11-1035", "worker": "0.30.25", "body": {"steps": 50}, "boxes": BOXES,
                       "pages": held()["pages"]}

    def job(self, reader, announced, box="a11y-worker-6", port=18114, worker="0.30.25", body=None, status="done",
            path="", code="c", pages=1):
        self.number += 1
        name = "fj-%03d" % self.number
        folder = os.path.join(self.root, name)
        os.makedirs(folder)
        _, record = capture(reader, announced, steps=[step((announced, 2))])
        record["environment"] = {"screenReaderBackend": reader, "workerCode": code}
        record["diagnostics"].append({"event": "nvdaStart", "ok": True, "reused": False})
        with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
            json.dump({"capture": record}, handle)
        url = "http://pages.test:%d/%s" % (port, path)
        entry = {"page": url, "box": box, "file": "p.json", "status": status, "httpStatus": 200, "error": None,
                 "startedAt": "2026-12-27T10:00:00.000Z", "finishedAt": "2026-12-27T10:05:00.000Z"}
        with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
            json.dump({"job": name, "submittedAt": "2026-12-27T10:00:%02d" % self.number, "pages": [url] * pages,
                       "boxes": [{"name": box}], "body": body or {"steps": 50, "screenReaderBackend": reader},
                       "trial": {"version": worker}, "captures": [entry]}, handle)
        return name

class OnePage(JobFolder):
    """A11-1041: the same design and rule on 18114 alone."""

    EIGHT = BOXES[1:9]

    def one_page(self):
        return draws.design(self.EIGHT, SERVE, held(), ticket="A11-1041", worker="0.30.28", trial_core="core",
                            ports=(18114,))

    def test_eight_pairs_on_eight_boxes_each_reader_first_in_four(self):
        found = self.one_page()
        self.assertEqual((found["ticket"], found["worker"], found["trialCore"]), ("A11-1041", "0.30.28", "core"))
        self.assertEqual([row["port"] for row in found["pages"]], [18114])
        self.assertEqual({pair["box"] for pair in found["pairs"]}, set(self.EIGHT))
        self.assertEqual([pair["port"] for pair in found["pairs"]], [18114] * 8)
        self.assertEqual(sorted(pair["first"] for pair in found["pairs"]), [GP] * 4 + [OWN] * 4)
        self.assertEqual(found["rule"], draws.RULE)

    def test_a_page_the_run_does_not_take_is_not_checked(self):
        serve = {"pages": [{"port": port, "served": "h" if port == 18114 else "other"} for port in draws.PORTS]}
        self.assertEqual(len(draws.design(self.EIGHT, serve, held(), ports=(18114,))["pairs"]), 8)

    def test_the_command_takes_the_runs_values(self):
        with forty_test.unittest.mock.patch.object(draws, "design", return_value={}) as made, \
                forty_test.unittest.mock.patch.object(draws.forty_pages, "read_json", return_value={}), \
                forty_test.unittest.mock.patch.object(draws.timed_comparison, "write_json"):
            draws.main(["design", "--boxes", "b", "--serve", "s", "--out", "o", "--ticket", "A11-1041", "--worker",
                        "0.30.28", "--trial-core", "core", "--ports", "18114"])
        self.assertEqual(made.call_args.kwargs,
                         {"ticket": "A11-1041", "worker": "0.30.28", "trial_core": "core", "ports": (18114,)})
        self.assertEqual(made.call_args.args[0], ["b"])

    def test_the_judge_reads_the_designs_pages_only(self):
        self.design = self.one_page()
        for box in self.EIGHT:
            for reader in draws.READERS:
                self.job(reader, "Loading page", box=box, worker="0.30.28", body={"steps": 50, "screenReaderBackend": reader})
        result, _ = draws.judge(self.design, self.root)
        self.assertEqual((result["ticket"], result["answer"]), ("A11-1041", "`same draw`"))
        self.assertEqual(list(result["reading"]["pages"]), [18114])
        self.assertEqual((result["reading"]["pooled"]["pairs"], result["withoutTimeouts"]["tooFew"]), (8, []))

    def test_a_page_that_is_not_the_first_of_the_five(self):
        self.assertEqual(len(draws.layout(self.EIGHT, (18176,))), 8)

    def test_the_boxes_of_a_page_outside_the_five_are_counted_too(self):
        self.design = {**self.one_page(), "boxes": BOXES, "pages": [{"port": 18128, "url": "http://pages:18128/"}]}
        for box in BOXES[:9]:
            self.job(GP, "a", box=box, port=18128, worker="0.30.28")
        with self.assertRaisesRegex(ValueError, "9 boxes"):
            draws.read_rows(self.design, self.root)

    def test_only_the_pooled_test_on_one_page(self):
        rows = [row for row in rows_of(lambda port, reader: ["a"] * 8) if row["port"] == 18114]
        with forty_test.unittest.mock.patch.object(draws, "pooled", return_value=(Fraction(0), Fraction(1, 100))):
            self.assertEqual(draws.reading(rows, ports=(18114,))["addsMost"], 18114)

    def test_one_page_below_is_named(self):
        rows = [row for row in rows_of(lambda port, reader: ["a"] * 8 if reader == GP else ["b"] * 6 + ["a"] * 2)
                if row["port"] == 18114]
        found = draws.reading(rows, ports=(18114,))
        self.assertEqual((found["answer"], found["named"]), ("differs", [18114]))


class Judge(JobFolder):
    def test_rows_and_detail(self):
        self.job(GP, "page words")
        self.job(OWN, "Loading page")
        result, detail = draws.judge(self.design, self.root)
        self.assertEqual([(row["reader"], row["value"], row["pass"]) for row in result["captures"]],
                         [(GP, "text A", 1), (OWN, "Loading page", 1)])
        self.assertNotIn("page words", json.dumps(result))
        self.assertEqual(detail, {18114: {"text A": "page words"}})

    def test_a_second_try_only_after_no_value(self):
        self.job(GP, "a", status="failed")
        self.job(GP, "a")
        rows, _ = draws.read_rows(self.design, self.root)
        self.assertEqual([(row["value"] is None, row["pass"]) for row in rows], [(True, 1), (False, 2)])
        self.job(GP, "a")
        with self.assertRaisesRegex(ValueError, "too many"):
            draws.read_rows(self.design, self.root)

    def test_no_second_try_after_a_value(self):
        self.job(GP, "a")
        self.job(GP, "a")
        with self.assertRaisesRegex(ValueError, "too many"):
            draws.read_rows(self.design, self.root)

    def test_no_third_try(self):
        for _ in range(3):
            self.job(GP, "a", status="failed")
        with self.assertRaisesRegex(ValueError, "too many"):
            draws.read_rows(self.design, self.root)

    def refused(self, words, *args, **kwargs):
        self.root = tempfile.mkdtemp()
        self.job(*args, **kwargs)
        with self.assertRaisesRegex(ValueError, words):
            draws.read_rows(self.design, self.root)

    def test_refusals(self):
        self.refused("body", GP, "a", body={"steps": 1, "screenReaderBackend": GP})
        self.refused("worker", GP, "a", worker="0.30.26")
        self.refused("box is not", GP, "a", box="a11y-worker-7")
        self.refused("page is not", GP, "a", port=18128)
        self.refused("page is not", GP, "a", path="other")
        self.refused("body", "other", "a")
        self.refused("one capture", GP, "a", pages=2)

    def test_one_worker_code_and_eight_boxes_a_page(self):
        self.job(GP, "a")
        self.job(OWN, "a", code="d")
        with self.assertRaisesRegex(ValueError, "worker code"):
            draws.read_rows(self.design, self.root)
        self.root = tempfile.mkdtemp()
        for box in BOXES[:8]:
            self.job(GP, "a", box=box)
        self.assertEqual(len(draws.read_rows(self.design, self.root)[0]), 8)
        self.job(GP, "a", box=BOXES[8])
        with self.assertRaisesRegex(ValueError, "9 boxes"):
            draws.read_rows(self.design, self.root)


if __name__ == "__main__":
    unittest.main()
