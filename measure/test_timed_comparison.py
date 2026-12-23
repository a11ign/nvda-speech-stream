"""timed_comparison.py on hand-written fleet jobs."""

import json
import os
import tempfile
import unittest

import timed_comparison

PAGE = "http://10.0.0.1:18117/"
OTHER = "http://10.0.0.1:18103/"


def job(root, name, backend, box, seconds, links=("Home, link",), status="done", page=PAGE, said=None, cut_short=False, record=None, marks=()):
    folder = os.path.join(root, name)
    os.makedirs(folder)
    capture = {"environment": {"screenReaderBackend": said or backend}, "transcript": ["one"], "diagnostics": [{"atMs": seconds}, *marks],
               "structure": {"links": list(links)}, "interaction": {"focusEvents": {"events": seconds}, "routeChange": {"atMs": seconds}, "formChanges": [{"baselineWaitedMs": seconds}]},
               "observed": {"links": {"complete": not cut_short}}}
    with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
        json.dump({"capture": capture if record is None else record}, handle)
    entry = {"page": page, "box": box, "file": "p.json", "status": status, "httpStatus": 200, "error": None,
             "startedAt": "2026-12-22T10:00:00.000Z", "finishedAt": "2026-12-22T10:%02d:%02d.000Z" % divmod(seconds, 60)}
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump({"body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)


def measure(*jobs, pages=1, boxes=2):
    with tempfile.TemporaryDirectory() as root:
        for index, spec in enumerate(jobs):
            job(root, "fj-%d" % index, **spec)
        return timed_comparison.report(timed_comparison.load_captures(root), pages, boxes)


def one(backend, box, seconds, **more):
    return {"backend": backend, "box": box, "seconds": seconds, **more}


def both(box, theirs, ours):
    return [one("guidepup", box, theirs), one("own", box, ours)]


class Saving(unittest.TestCase):
    def test_it_is_of_the_totals_over_pairs_where_both_finished(self):
        result, _ = measure(one("guidepup", "a", 100), one("own", "a", 80), one("guidepup", "b", 300), one("own", "b", 270),
                            one("guidepup", "c", 500), one("own", "c", 10, status="failed"))
        self.assertEqual(result["saving"]["overall"], 0.125)
        self.assertEqual(result["saving"]["perBox"], {"a": 0.2, "b": 0.1})
        self.assertEqual(result["saving"]["pairs"], 2)
        self.assertEqual([(row["box"], row["backend"]) for row in result["failed"]], [("c", "own")])
        self.assertFalse(result["savesEnough"])

    def test_fifteen_percent_on_every_expected_pair_is_enough(self):
        self.assertTrue(measure(*both("a", 100, 85), *both("b", 100, 85))[0]["savesEnough"])

    def test_a_saving_over_fewer_pairs_than_asked_for_is_not_a_pass(self):
        for jobs in (both("a", 100, 50), [*both("a", 100, 50), one("guidepup", "b", 100)]):
            self.assertFalse(measure(*jobs)[0]["savesEnough"])
        self.assertFalse(measure(*both("a", 100, 50), *both("b", 100, 50), pages=2)[0]["savesEnough"])

    def test_the_right_totals_on_the_wrong_boxes_are_not_a_pass(self):
        lopsided = [*both("a", 100, 50), *both("b", 100, 50), *both("c", 100, 50),
                    one("guidepup", "a", 100, page=OTHER), one("own", "a", 50, page=OTHER)]
        self.assertFalse(measure(*lopsided, pages=2)[0]["savesEnough"])
        elsewhere = [*both("a", 100, 50), *both("b", 100, 50), one("guidepup", "a", 100, page=OTHER),
                     one("own", "a", 50, page=OTHER), one("guidepup", "c", 100, page=OTHER), one("own", "c", 50, page=OTHER)]
        self.assertFalse(measure(*elsewhere, pages=2)[0]["savesEnough"])

    def test_a_walk_only_ours_cut_short_is_not_a_saving(self):
        result, _ = measure(*both("a", 100, 50), one("guidepup", "b", 100), one("own", "b", 50, cut_short=True))
        self.assertEqual(result["cutShortOnlyOwn"], [{"page": "18117", "box": "b", "channels": ["links"]}])
        self.assertFalse(result["savesEnough"])

    def test_a_failed_capture_whose_record_is_only_an_error_is_listed_without_its_address(self):
        result, _ = measure(one("guidepup", "a", 100), one("own", "a", 5, status="failed", record={"error": "no answer from http://10.0.0.1:18117/ (10.0.0.9)"}))
        self.assertEqual([row["failure"] for row in result["failed"]], ["no answer from <url> (<address>)"])

    def test_nothing_paired_saves_nothing(self):
        result, _ = measure(one("guidepup", "a", 100))
        self.assertIsNone(result["saving"]["overall"])
        self.assertFalse(result["savesEnough"])

    def test_no_address_is_written(self):
        for page in (PAGE, "http://10.0.0.1/a"):
            result, _ = measure(one("guidepup", "a", 100, page=page), one("own", "a", 90, page=page, links=()))
            self.assertNotIn("10.0.0.1", json.dumps(result))

    def test_a_record_by_the_other_backend_is_refused(self):
        with self.assertRaisesRegex(ValueError, "asked for 'own' and its record says 'guidepup'"):
            measure(one("own", "a", 90, said="guidepup"))


class Lists(unittest.TestCase):
    def test_a_difference_guidepups_boxes_do_not_show_is_beyond_noise(self):
        result, detail = measure(one("guidepup", "a", 100), one("own", "a", 80, links=("Away, link",)),
                                 one("guidepup", "b", 100), one("own", "b", 80))
        self.assertEqual([(row["box"], row["list"], row["beyondNoise"]) for row in result["differences"]], [("a", "structure.links", True)])
        self.assertEqual((detail[0]["onlyGuidepup"], detail[0]["onlyOwn"]), (["Home, link"], ["Away, link"]))

    def test_a_list_guidepups_own_boxes_disagree_on_is_noise(self):
        result, _ = measure(one("guidepup", "a", 100), one("own", "a", 80, links=("Else, link",)),
                            one("guidepup", "b", 100, links=("Else, link",)), one("own", "b", 80, links=("Else, link",)))
        self.assertEqual([row["beyondNoise"] for row in result["differences"]], [False])

    def test_with_one_box_no_difference_can_be_put_down_to_noise(self):
        result, _ = measure(one("guidepup", "a", 100), one("own", "a", 80, links=()))
        self.assertEqual([row["beyondNoise"] for row in result["differences"]], [True])

    def test_noise_excuses_only_the_items_guidepups_boxes_disagree_on(self):
        result, _ = measure(one("guidepup", "a", 100, links=("Home", "Ad one")), one("own", "a", 80, links=("Away", "Ad one")),
                            one("guidepup", "b", 100, links=("Home", "Ad two")), one("own", "b", 80, links=("Home", "Ad two")))
        self.assertEqual([(row["box"], row["beyondNoise"]) for row in result["differences"]], [("a", True)])

    def test_timings_and_the_object_mark_are_not_differences(self):
        result, _ = measure(one("guidepup", "a", 100, links=("Home, link, \ufffc",)), one("own", "a", 80))
        self.assertEqual(result["differences"], [])


def settled(shape="26/220/22/10", tabbable=266):
    return [{"event": "pageSettled", "shape": shape}, {"event": "tabbableAtLoad", "count": tabbable}]


def circumstances(their_marks, our_marks):
    result, _ = measure(one("guidepup", "a", 100, marks=their_marks), one("own", "a", 80, links=(), marks=our_marks))
    row, = result["differences"]
    return row["pageDiffered"], row["pageState"], row["cutOnOneSide"]


class Circumstances(unittest.TestCase):
    def test_a_page_that_came_up_in_another_state_is_said_on_the_difference(self):
        differed, state, cut = circumstances(settled(), settled(shape="26/217/22/10", tabbable=265))
        self.assertTrue(differed)
        self.assertEqual(state, {"guidepup": {"shape": "26/220/22/10", "tabbableAtLoad": 266},
                                 "own": {"shape": "26/217/22/10", "tabbableAtLoad": 265}})
        self.assertEqual(cut, [])
        self.assertTrue(circumstances(settled(), settled(shape="26/217/22/10"))[0])
        self.assertTrue(circumstances(settled(), settled(tabbable=265))[0])
        self.assertEqual(circumstances(settled(), settled()), (False, None, []))

    def test_a_probe_a_deadline_skipped_or_cut_on_one_side_only_is_named(self):
        theirs = [*settled(), {"event": "routeChange", "skipped": "deadline"}, {"event": "formFill", "stopped": "deadline"},
                  {"event": "focusContext", "skipped": "deadline"}]
        ours = [*settled(), {"event": "focusContext", "skipped": "deadline"}]
        self.assertEqual(circumstances(theirs, ours)[2], ["formFill", "routeChange"])
        self.assertEqual(circumstances(ours, theirs)[2], ["formFill", "routeChange"])

    def test_a_reveal_walk_with_no_tab_on_a_page_with_tabbable_elements_was_cut(self):
        no_tab = {"event": "focusReveal", "tabs": 0}
        walked = {"event": "focusReveal", "tabs": 8}
        self.assertEqual(circumstances([*settled(), no_tab], [*settled(), walked])[2], ["focusReveal"])
        self.assertEqual(circumstances([*settled(tabbable=0), no_tab], [*settled(tabbable=0), walked])[2], [])

    def test_the_page_state_is_the_first_load_not_a_later_reloads(self):
        reloaded = [*settled(), *settled(shape="1/2/3/4", tabbable=5)]
        self.assertEqual(circumstances(settled(), reloaded), (False, None, []))

    def test_a_deadline_is_read_from_every_field_that_records_one(self):
        cuts = [{"event": "sweep", "type": "link", "nextStop": "deadline"}, {"event": "sweep", "type": "heading", "prevStop": "deadline"},
                {"event": "focusOrder", "stop": "deadline"}, {"event": "readThrough", "stopReason": "deadline"},
                {"event": "configuredForm", "why": "deadline"}]
        self.assertEqual(circumstances([*settled(), *cuts], settled())[2],
                         ["configuredForm", "focusOrder", "readThrough", "sweep:heading", "sweep:link"])


if __name__ == "__main__":
    unittest.main()
