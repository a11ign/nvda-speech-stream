"""twenty_pages/together.py and choose_pages.py on made-up captures and pages (A11-966)."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "twenty_pages"))
import blank_line
import choose_pages
import recordings
import field_tables
import together

FRESH = {"event": "nvdaStart", "ok": True, "reused": False}
TIMED_OUT = {"event": "pageLoadTimedOut"}
NAME = "interaction.routeChange.headingAfter"
PORTS = [str(18000 + number) for number in range(20)]


def write_job(root, number, page, backend, box, heading, marks=(FRESH,), status="done"):
    folder = os.path.join(root, "fj-%04d" % number)
    os.makedirs(folder)
    capture = {"environment": {"screenReaderBackend": backend, "workerCode": "abc"}, "diagnostics": list(marks),
               "transcript": ["Home", "News"], "interaction": {"routeChange": {"headingAfter": heading}}}
    with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
        json.dump({"capture": capture}, handle)
    entry = {"page": "http://pages.test:%s/" % page, "box": box, "file": "p.json", "status": status, "httpStatus": 200,
             "error": None, "startedAt": "2026-12-25T10:00:00.000Z", "finishedAt": "2026-12-25T10:01:40.000Z"}
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump({"job": "fj-%04d" % number, "submittedAt": "2026-12-25T10:00:00.%06d" % number,
                   "body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)


def write_run(root, pages, boxes=("a",)):
    """`pages` is {port: (guidepup's headings, ours)}, a letter a capture, the same on each box."""
    number = 0
    for page, headings in pages.items():
        for box in boxes:
            for backend, letters in zip(("guidepup", "own"), headings):
                for letter in letters:
                    number += 1
                    write_job(root, number, page, backend, box, letter)


def run(pages, again=None, boxes=("a",), not_judged=()):
    with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
        write_run(first, pages)
        if again:
            write_run(second, again, boxes)
        return together.compare(first, second if again else None, not_judged, trials=2000)[0]


def twenty(**different):
    """Twenty pages that both backends read alike, but those named `p<index>`."""
    pages = {port: ("AAAA", "AAAA") for port in PORTS}
    pages.update({PORTS[int(key[1:])]: value for key, value in different.items()})
    return pages


class Together(unittest.TestCase):
    def test_no_difference_is_a_match(self):
        result = run(twenty())
        self.assertEqual((result["verdict"], result["decidedBy"], result["noMatchPages"]), ("match", [], []))
        self.assertEqual([row["p"] for row in result["together"].values()], [1.0, 1.0, 1.0])
        self.assertEqual(result["noMatchPagesExpectedByChance"], 0)

    def test_one_page_different_does_not_fail_the_whole(self):
        result = run(twenty(p0=("AAAA", "AAAB")))
        self.assertEqual((result["verdict"], result["noMatchPages"]), ("match", [PORTS[0]]))
        # B is in one capture of 8: every relabelling puts it on one side alone, so the page would fail whoever read it.
        self.assertEqual(result["pages"][PORTS[0]]["share"], 1.0)
        self.assertEqual(result["toCaptureAgain"], {"pages": [PORTS[0]], "capturesOfEachBackend": 8})
        self.assertEqual(result["notCapturedAgain"], [PORTS[0]])

    def test_a_difference_in_many_pages_is_found_by_the_whole(self):
        result = run(twenty(**{"p%d" % number: ("AAAA", "BBBB") for number in range(10)}))
        self.assertEqual(result["verdict"], "no match")
        self.assertEqual(result["decidedBy"], ["moreDifferent", "onlyOwn", "onlyGuidepup"])
        self.assertEqual(result["together"]["moreDifferent"]["observed"], 10.0)
        self.assertEqual(result["together"]["onlyOwn"]["observed"], 10)

    def test_a_page_with_more_captures_is_judged_on_all_of_them(self):
        with tempfile.TemporaryDirectory() as root:
            write_run(root, twenty(p0=("AAAAAA", "AAAAAB")))
            result = together.compare(root, trials=200, passes_by_page={PORTS[0]: 6})[0]
        page = result["pages"][PORTS[0]]
        self.assertEqual((page["incomplete"], page["fields"][NAME]["ownPairs"]), (False, [6, 36]))

    def test_a_page_short_of_its_own_count_is_an_empty_place(self):
        with tempfile.TemporaryDirectory() as root:
            write_run(root, twenty())
            result = together.compare(root, trials=200, passes_by_page={PORTS[0]: 6})[0]
        self.assertEqual(result["decidedBy"], ["emptyPlace"])

    def test_a_page_with_an_empty_place(self):
        result = run(twenty(p0=("AAAA", "AAA")))
        self.assertEqual((result["verdict"], result["decidedBy"]), ("no match", ["emptyPlace"]))

    def test_a_page_not_judged_leaves_the_whole_incomplete(self):
        result = run(twenty(), not_judged=[PORTS[3]])
        self.assertEqual(result["decidedBy"], ["emptyPlace"])

    def test_a_repeated_difference_fails_the_whole(self):
        page = ("AAAA", "BBBB")
        result = run(twenty(p0=page), again={PORTS[0]: page}, boxes=("a", "b"))
        self.assertEqual((result["decidedBy"], result["repeatedPages"]), (["repeated"], [PORTS[0]]))
        self.assertEqual(sorted({row["reason"] for row in result["pages"][PORTS[0]]["again"]["repeated"]}),
                         ["missing", "moreDifferent", "new"])

    def test_a_second_no_match_on_another_value_is_not_repeated(self):
        result = run(twenty(p0=("AAAA", "AAAB")), again={PORTS[0]: ("AAAA", "AAAC")}, boxes=("a", "b"))
        second = result["pages"][PORTS[0]]["again"]
        self.assertEqual((result["verdict"], second["result"], second["repeated"]), ("match", "no match", []))
        self.assertEqual([row["reason"] for row in second["couldBeChance"]], ["new"])

    def test_the_same_value_that_chance_would_often_put_there_is_not_repeated(self):
        # Seven pages fail, so 4 a side again. B in one of 4 of ours: half the relabellings would put it on ours alone.
        result = run(twenty(**{"p%d" % number: ("AAAA", "AAAB") for number in range(7)}), again={PORTS[0]: ("AAAA", "AAAB")})
        second = result["pages"][PORTS[0]]["again"]
        self.assertEqual((second["repeated"], second["couldBeChance"][0]["share"]), ([], 0.5))

    def test_a_second_run_of_too_few_captures_is_an_empty_place(self):
        result = run(twenty(p0=("AAAA", "BBBB")), again={PORTS[0]: ("AAAA", "BBBB")})
        self.assertIn("emptyPlace", result["decidedBy"])

    def test_a_moving_pages_six_a_side_may_be_three_on_each_of_two_boxes(self):
        # Seven pages fail, so the rule asks 4 a side, and the moving one its 6.
        pages = twenty(**{"p%d" % number: ("AAAA", "AAAB") for number in range(1, 7)}, p0=("AAAAAA", "BBBBBB"))
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            write_run(first, pages)
            write_run(second, {PORTS[0]: ("AAA", "BBB")}, ("a", "b"))
            result = together.compare(first, second, trials=200, passes_by_page={PORTS[0]: 6})[0]
        again = result["pages"][PORTS[0]]["again"]
        self.assertEqual((again["incomplete"], again["boxes"], result["decidedBy"][-1]), (False, ["a", "b"], "repeated"))

    def test_a_page_not_judged_is_not_judged_again(self):
        page = ("AAAA", "BBBB")
        result = run(twenty(p0=page), again={PORTS[0]: page}, boxes=("a", "b"), not_judged=[PORTS[0]])
        self.assertEqual((result["repeatedPages"], result["decidedBy"]), ([], ["emptyPlace"]))

    def test_voids_and_failures_are_counted_by_backend(self):
        with tempfile.TemporaryDirectory() as root:
            write_run(root, twenty())
            write_job(root, 900, PORTS[0], "own", "b", "A", status="failed")
            result = together.compare(root, trials=10)[0]
        self.assertEqual(result["voidsAndFailures"], {"guidepup": {"void": 0, "failed": 0}, "own": {"void": 0, "failed": 1}})


class Again(unittest.TestCase):
    def test_eight_a_side_up_to_six_pages_then_four(self):
        shares = {str(number): number / 100 for number in range(20)}
        self.assertEqual(together.captured_again(list(shares)[:6], shares)[1], 8)
        self.assertEqual(together.captured_again(list(shares)[:7], shares)[1], 4)

    def test_over_twelve_the_lowest_shares_are_captured(self):
        shares = {str(number): (20 - number) / 100 for number in range(13)}
        pages, _ = together.captured_again(list(shares), shares)
        self.assertEqual((len(pages), "0" in pages), (12, False))


class Marks(unittest.TestCase):
    def test_a_page_that_never_loaded_is_recorded_for_that_capture(self):
        with tempfile.TemporaryDirectory() as root:
            write_job(root, 1, "18000", "guidepup", "a", "A", marks=(FRESH, TIMED_OUT))
            write_job(root, 2, "18000", "own", "a", "A")
            rows = together.capture_marks(root)
        self.assertEqual([(row["backend"], row["pageLoadTimedOut"]) for row in rows], [("guidepup", True), ("own", False)])

    def test_a_capture_that_never_started_names_no_box(self):
        with tempfile.TemporaryDirectory() as root:
            write_job(root, 1, "18000", "own", "a", "A", status="failed")
            path = os.path.join(root, "fj-0001", "manifest.json")
            with open(path, encoding="utf-8") as handle:
                manifest = json.load(handle)
            del manifest["captures"][0]["box"], manifest["captures"][0]["file"]
            manifest["boxes"] = [{"name": "a"}]
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(manifest, handle)
            self.assertEqual([row["box"] for row in together.capture_marks(root)], ["a"])


class Choose(unittest.TestCase):
    def page(self, port, category, changed=(), broken=False):
        frames = [{"visible": True, "empty": True, "onlyError": False}] if broken else []
        return {"port": port, "category": category, "loaded": True, "changedAfterTheFirstSecond": list(changed), "frameFailures": frames}

    def pool(self):
        kinds = choose_pages.KINDS
        return ([self.page(19000 + n, kinds[n % 5], broken=True) for n in range(5)]
                + [self.page(19100 + n, kinds[n % 5], changed=[3]) for n in range(10)]
                + [self.page(19200 + n, kinds[n % 5]) for n in range(30)])

    def test_the_groups_and_the_spread_of_the_rest(self):
        broken, movers, reserves, further, rest = choose_pages.choose(self.pool())
        self.assertEqual([len(group) for group in (broken, movers, reserves, further, rest)], [5, 5, 3, 2, 10])
        self.assertFalse({page["port"] for page in rest} & {page["port"] for page in broken + movers + reserves})
        kinds = [page["category"] for page in broken + movers + rest]
        self.assertEqual({kind: kinds.count(kind) for kind in choose_pages.KINDS}, dict.fromkeys(choose_pages.KINDS, 4))

    def test_the_moving_pages_go_to_the_boxes_that_start_late(self):
        broken, movers, _, _, rest = choose_pages.choose(self.pool())
        placed = choose_pages.boxes_of(broken, movers, rest)
        self.assertTrue({placed[page["port"]][0] for page in movers} <= set(choose_pages.BOXES_LATER))
        boxes = [box for box, _ in placed.values()]
        self.assertEqual({box: boxes.count(box) for box in boxes},
                         {**dict.fromkeys(choose_pages.BOXES_FIRST, 3), **dict.fromkeys(choose_pages.BOXES_LATER, 2)})


def read_record(around_by_line, repeated=0):
    """A recording of a read of 60 lines, with `around` records on the speech of the lines named."""
    steps = [{"key": "downarrow", "utterances": [{"from": {"buffer": {
        "around": around_by_line.get(line, []), "aroundCounts": {"repeated": repeated if line == 1 else 0, "unchanged": 5}}}}]}
        for line in range(60)]
    return {"steps": [{"key": "nvda+t", "utterances": []}] + steps}


class Recordings(unittest.TestCase):
    def test_a_change_of_the_text_during_the_read_counts(self):
        self.assertEqual(recordings.text_changes(read_record({3: [{"t": 1}]}, repeated=2)), 3)

    def test_an_update_that_leaves_the_text_the_same_does_not(self):
        self.assertEqual(recordings.text_changes(read_record({})), 0)

    def test_a_change_after_the_50th_line_is_not_in_the_read(self):
        self.assertEqual(recordings.text_changes(read_record({55: [{"t": 1}]})), 0)

    def test_a_read_that_found_no_buffer_says_nothing(self):
        self.assertIsNone(recordings.text_changes({"steps": [{"key": "downarrow", "utterances": [{"from": {}}]}]}))


class BlankLine(unittest.TestCase):
    def test_a_is_a_character_the_frame_gains_just_after_its_document(self):
        frame = {"at": 373, "end": 374}
        change = {"removed": "", "inserted": " ", "offset": 374}
        self.assertTrue(blank_line.is_a(change, frame))
        self.assertFalse(blank_line.is_a({**change, "offset": 998}, frame))

    def test_b_is_a_change_that_brings_the_button_by_node_id(self):
        snapshot = {"controls": [{"docHandle": 1, "node": 1, "id": None}]}
        change = {"controls": [{"docHandle": 1, "node": 1, "id": None}, {"docHandle": 1, "node": 2, "id": "pagetop"}]}
        self.assertEqual([one["node"] for one in blank_line.is_b(change, snapshot)], [2])
        self.assertEqual(blank_line.is_b({"controls": change["controls"][:1]}, snapshot), [])

    def test_the_answer_counts_the_captures_the_question_holds_for(self):
        def row(blank, first):
            return {"backend": "own", "blankLine": blank, "recording": {"a": first and {"beforeLeavingPress": True}}}
        self.assertEqual(blank_line.answer([row(25, True), row(None, False), row(25, False)])["blankExactlyWhenAComesFirst"], 2)


class FieldTables(unittest.TestCase):
    def test_a_value_is_quoted_whole_when_short_and_by_its_first_words_and_length_when_long(self):
        self.assertEqual(field_tables.quoted("blank"), "“blank”")
        self.assertEqual(field_tables.quoted("a" * 100), "“%s…” (100 characters)" % ("a" * field_tables.QUOTE))

    def test_a_list_value_is_described_by_what_it_adds_and_leaves_out(self):
        self.assertEqual(field_tables.described(["a", "new"], ["a", "gone"]), "+ “new”; − “gone”")
        self.assertEqual(field_tables.described(["b", "a"], ["a", "b"]), "the same items in another order")

    def test_each_stacks_values_are_counted_and_guidepup_differing_from_itself_is_said(self):
        captures = [{"backend": backend, "parts": {"f": value}, "timedOut": False}
                    for backend, value in (("guidepup", "x"), ("own", "y"), ("guidepup", "x"), ("own", "x"))]
        table = field_tables.field_table("f", (captures, []))
        self.assertIn("| V0 | 2 | 1 | 0 | 0 | “x” |", table)
        self.assertIn("| V1 | 0 | 1 | 0 | 0 | “y” |", table)
        self.assertIn("guidepup differs from itself: **no**", table)

    def test_a_deciding_field_without_a_cause_stops_the_tables(self):
        with self.assertRaises(ValueError):
            field_tables.cause_of({}, "18102", "transcript")

    def test_every_value_only_one_stack_gave_is_listed_by_page_field_and_side(self):
        fields = {"18102": {"transcript": {"new": ['"ours line"'], "missing": []}}}
        listed = field_tables.only_one_stack({"first": {"fields": fields}, "again": {}})
        self.assertIn("- 18102 `transcript`, only ours (1): “ours line”", listed)
        self.assertNotIn("only guidepup", listed)


if __name__ == "__main__":
    unittest.main()
