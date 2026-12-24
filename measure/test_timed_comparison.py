"""timed_comparison.py on hand-written fleet jobs."""

import json
import os
import tempfile
import unittest

import timed_comparison

PAGE = "http://10.0.0.1:18117/"
OTHER = "http://10.0.0.1:18103/"


def job(root, name, backend, box, seconds, code="f95256a10655248c", links=("Home, link",), status="done", page=PAGE, said=None, cut_short=False, record=None, marks=(), route=None, start=0, stop=None):
    folder = os.path.join(root, name)
    os.makedirs(folder)
    capture = {"environment": {"screenReaderBackend": said or backend, "workerCode": code}, "transcript": ["one"], "diagnostics": [{"atMs": seconds}, *marks],
               "structure": {"links": list(links)}, "interaction": {"focusEvents": {"events": seconds}, "routeChange": {"atMs": seconds, **(route or {})}, "formChanges": [{"baselineWaitedMs": seconds}]},
               "observed": {"links": {"complete": not cut_short, **({"stop": {"prev": stop, "next": "exhausted"}} if stop else {})}}}
    with open(os.path.join(folder, "p.json"), "w", encoding="utf-8") as handle:
        json.dump({"capture": capture if record is None else record}, handle)
    entry = {"page": page, "box": box, "file": "p.json", "status": status, "httpStatus": 200, "error": None,
             "startedAt": "2026-12-22T%02d:00:00.000Z" % (10 + start), "finishedAt": "2026-12-22T%02d:%02d:%02d.000Z" % (10 + start, *divmod(seconds, 60))}
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump({"body": {"screenReaderBackend": backend}, "captures": [entry]}, handle)


def measure(*jobs, pages=1, boxes=2, passes=1, void_bare=False):
    with tempfile.TemporaryDirectory() as root:
        for index, spec in enumerate(jobs):
            job(root, "fj-%d" % index, **spec)
        captures, voids = timed_comparison.load_captures(root, passes, void_bare)
        return timed_comparison.report(captures, pages, boxes, passes, voids)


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

    def test_two_pages_on_two_sets_of_boxes_count(self):
        apart = [*both("a", 100, 50), *both("b", 100, 50), one("guidepup", "c", 100, page=OTHER), one("own", "c", 50, page=OTHER),
                 one("guidepup", "d", 100, page=OTHER), one("own", "d", 50, page=OTHER)]
        self.assertTrue(measure(*apart, pages=2)[0]["savesEnough"])

    def test_a_walk_only_ours_cut_short_is_not_a_saving(self):
        result, _ = measure(*both("a", 100, 50), one("guidepup", "b", 100), one("own", "b", 50, cut_short=True))
        self.assertEqual(result["cutShortOnlyOwn"], [{"page": "18117", "box": "b", "pass": 1, "channels": ["links"]}])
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


def twice(their_first, their_second, our_first, our_second):
    """Two passes of each backend on one box: each argument is what `job` takes for one capture."""
    return measure(one("guidepup", "a", 100, start=0, **their_first), one("guidepup", "a", 100, start=1, **their_second),
                   one("own", "a", 80, start=0, **our_first), one("own", "a", 80, start=1, **our_second), boxes=1, passes=2)[0]


def reasons(result, name="structure.links"):
    return [(row["pass"], row["reason"]) for row in result["differences"] if row["list"] == name]


class Passes(unittest.TestCase):
    def test_two_captures_of_a_page_box_and_backend_are_passes_in_order_of_start(self):
        result = twice({}, {"links": ("Ad",)}, {}, {})
        self.assertEqual((result["saving"]["pairs"], result["expectedPairs"]), (2, 2))
        self.assertEqual([row["pass"] for row in result["differences"]], [2])
        self.assertTrue(result["savesEnough"])

    def test_more_captures_than_passes_are_refused(self):
        with self.assertRaisesRegex(ValueError, "2 captures of 18117 on a with own; keep 1"):
            measure(one("own", "a", 90), one("own", "a", 90, start=1))


class Reasons(unittest.TestCase):
    AWAY = {"links": ("Away, link",)}

    def test_a_difference_with_no_cause_has_no_reason(self):
        self.assertEqual(reasons(twice({}, {}, self.AWAY, {})), [(1, None)])

    def test_guidepups_own_two_captures_differing_in_the_item_is_a_reason(self):
        self.assertEqual(reasons(twice({}, self.AWAY, {}, {})), [(2, "guidepupDiffers")])
        self.assertEqual(reasons(twice({}, self.AWAY, {"links": ("Third, link",)}, self.AWAY)), [(1, None)])

    def test_guidepups_order_alone_differing_excuses_a_difference_of_order(self):
        forward, back = {"links": ("A", "B")}, {"links": ("B", "A")}
        self.assertEqual(reasons(twice(forward, back, forward, forward)), [(2, "guidepupDiffers")])

    def test_another_boxes_guidepup_is_not_this_boxes_own(self):
        result, _ = measure(one("guidepup", "a", 100), one("own", "a", 80, **self.AWAY),
                            one("guidepup", "b", 100, **self.AWAY), one("own", "b", 80, **self.AWAY))
        self.assertEqual(reasons(result), [(1, None)])

    def test_a_probe_guidepups_deadline_skipped_is_cut_for_its_fields_and_not_the_other_way(self):
        skipped = {"marks": [{"event": "routeChange", "skipped": "deadline"}]}
        ran = {"route": {"headingAfter": "News"}}
        self.assertEqual(reasons(twice(skipped, skipped, ran, ran), "interaction.routeChange.headingAfter"),
                         [(1, "guidepupCut"), (2, "guidepupCut")])
        theirs = {"route": {"headingAfter": "News"}}
        ours = {"route": {"headingAfter": "Other"}, **skipped}
        self.assertEqual(reasons(twice(theirs, theirs, ours, ours), "interaction.routeChange.headingAfter"), [(1, None), (2, None)])

    def test_a_spent_activation_budget_cuts_guidepup_when_it_skipped_more_than_ours(self):
        def spent(skipped):
            return {"marks": [{"event": "activationBudget", "exhausted": True, "skipped": skipped}]}

        def row(their_marks, our_marks):
            result, _ = measure(one("guidepup", "a", 100, record=state([], their_marks)), one("own", "a", 80, record=state(["x"], our_marks)))
            return next(row["reason"] for row in result["differences"] if row["list"] == "interaction.stateChanges")

        def state(changes, extra):
            return {"environment": {"screenReaderBackend": "guidepup" if not changes else "own"},
                    "interaction": {"stateChanges": changes}, "diagnostics": extra.get("marks", [])}

        self.assertEqual(row(spent(22), {}), "guidepupCut")
        self.assertEqual(row(spent(22), spent(3)), "guidepupCut")
        self.assertIsNone(row(spent(3), spent(3)))

    def test_a_budget_both_spent_does_not_hide_a_probe_only_guidepup_lost(self):
        spent = {"event": "activationBudget", "exhausted": True, "skipped": 3}
        theirs = {"capture": {"environment": {"screenReaderBackend": "guidepup"}, "interaction": {"formChanges": []},
                              "diagnostics": [spent, {"event": "routeChange", "skipped": "deadline"}]}}
        ours = {"capture": {"environment": {"screenReaderBackend": "own"}, "interaction": {"formChanges": ["route"]}, "diagnostics": [spent]}}
        result, _ = measure(one("guidepup", "a", 100, record=theirs["capture"]), one("own", "a", 80, record=ours["capture"]))
        self.assertEqual(reasons(result, "interaction.formChanges"), [(1, "guidepupCut")])

    def test_a_sweep_budget_that_ended_guidepups_list_is_a_cut(self):
        self.assertEqual(reasons(twice({"links": (), "stop": "budget"}, {"links": (), "stop": "budget"}, {}, {})),
                         [(1, "guidepupCut"), (2, "guidepupCut")])

    def test_pages_whose_own_marks_differ_changed(self):
        def linked(name):
            return {"event": "headingFromTop", "kind": "after", "firstLink": {"read": True, "link": {"name": name}}}

        moved = {**self.AWAY, "marks": settled(tabbable=265)}
        self.assertEqual(reasons(twice({"marks": settled()}, {"marks": settled()}, moved, moved)),
                         [(1, "pageChanged"), (2, "pageChanged")])
        theirs, ours = {"marks": [linked("Home")]}, {**self.AWAY, "marks": [linked("Skip")]}
        self.assertEqual(reasons(twice(theirs, theirs, ours, ours)), [(1, "pageChanged"), (2, "pageChanged")])
        unread = {**self.AWAY, "marks": [{"event": "headingFromTop", "kind": "after", "firstLink": {"read": False}}]}
        self.assertEqual(reasons(twice(theirs, theirs, unread, unread)), [(1, None), (2, None)])


class Fewer(unittest.TestCase):
    def fewer(self, theirs, ours):
        return [row["fewerOwn"] for row in twice(theirs, theirs, ours, ours)["differences"] if row["list"] == "structure.links"]

    def test_fewer_items_on_a_list_both_finished_is_flagged_whatever_the_reason(self):
        changed = {"links": ("A",), "marks": settled(tabbable=265)}
        self.assertEqual(self.fewer({"links": ("A", "B"), "marks": settled()}, changed), [True, True])

    def test_a_list_either_side_did_not_finish_is_not_flagged(self):
        self.assertEqual(self.fewer({"links": ("A", "B")}, {"links": ("A",), "cut_short": True}), [False, False])
        self.assertEqual(self.fewer({"links": ("A", "B"), "stop": "budget"}, {"links": ("A",)}), [False, False])


class Fields(unittest.TestCase):
    def test_a_probes_dictionary_is_compared_field_by_field(self):
        result = twice({"route": {"headingAfter": "A", "control": "x"}}, {"route": {"headingAfter": "A", "control": "x"}},
                       {"route": {"headingAfter": "B", "control": "x"}}, {"route": {"headingAfter": "A", "control": "x"}})
        self.assertEqual([(row["pass"], row["list"]) for row in result["differences"]], [(1, "interaction.routeChange.headingAfter")])


class LostHeading(unittest.TestCase):
    """Worker 0.30.9 recorded "" for guidepup's heading and kept what was said in the mark (A11-933)."""
    ROW = "interaction.routeChange.headingAfter"

    def row(self, top, ours, heading=""):
        mark = {"event": "headingFromTop", "kind": "after", "top": top, "heading": heading}
        result = measure(one("guidepup", "a", 100, route={"headingAfter": heading}, marks=[mark]),
                         one("own", "a", 80, route={"headingAfter": ours}), boxes=1)[0]
        return next(row for row in result["differences"] if row["list"] == self.ROW)

    def test_it_is_read_from_the_last_thing_the_mark_heard_and_sets_no_reason(self):
        row = self.row("link | News, heading, level 2", "News, heading, level 2")
        self.assertEqual((row["heardSame"], row["reason"]), (True, None))

    def test_another_heading_is_not_the_same(self):
        self.assertFalse(self.row("link | News, heading, level 2", "Home, heading, level 1")["heardSame"])

    def test_nothing_is_read_when_the_mark_cannot_say_what_h_said(self):
        for top, heading in (("News, heading, level 2", ""), ("link | link", ""), ("link | News, heading", "Other, heading")):
            self.assertNotIn("heardSame", self.row(top, "News, heading", heading))


class ReviewFindings(unittest.TestCase):
    def test_guidepups_runs_differing_in_items_do_not_excuse_an_order(self):
        result = twice({"links": ("A", "B")}, {"links": ("A", "B", "C")}, {"links": ("B", "A")}, {"links": ("A", "B", "C")})
        self.assertEqual(reasons(result), [(1, None)])

    def test_a_guidepup_capture_counts_though_ours_of_that_pass_failed(self):
        result = twice({"links": ("A",)}, {"links": ("B",)}, {"links": ("B",)}, {"status": "failed"})
        self.assertEqual(reasons(result), [(1, "guidepupDiffers")])

    def test_each_probe_with_a_deadline_mark_cuts_its_list(self):
        for probe in ("typedFeedback", "arrowNavigation", "dialogEscape"):
            cut = timed_comparison.cut_lists({"diagnostics": [{"event": probe, "skipped": "deadline"}]})
            self.assertIn("interaction." + probe, cut)
        self.assertIn("interaction.stateChanges", timed_comparison.cut_lists({"diagnostics": [{"event": "pressWalk", "stop": "deadline"}]}))

    def test_only_the_release_that_lost_headings_is_read_for_them(self):
        mark = {"event": "headingFromTop", "kind": "after", "top": "link | News, heading", "heading": ""}
        result = measure(one("guidepup", "a", 100, route={"headingAfter": ""}, marks=[mark], code="other"),
                         one("own", "a", 80, route={"headingAfter": "News, heading"}), boxes=1)[0]
        self.assertTrue(all("heardSame" not in row for row in result["differences"]))


def probed(kind="before", read=True, link=None):
    return {"marks": [{"event": "headingFromTop", "kind": kind, "firstLink": {"read": read, "link": link}}]}


def run(backend, start, **more):
    return one(backend, "a", 100 if backend == "guidepup" else 80, start=start, **more)


def voided(*jobs, void_bare=True):
    return measure(*jobs, boxes=1, passes=2, void_bare=void_bare)[0]


def rows(result):
    return [(row["backend"], row["pass"], row["replaced"], row["replacementBare"]) for row in result["void"]["captures"]]


class VoidBare(unittest.TestCase):
    AD = {"links": ("Ad",)}
    PAIR = (run("own", 0), run("own", 1))

    def test_a_replacement_made_last_takes_the_pass_it_replaces_for_either_backend(self):
        for backend, other in (("guidepup", "own"), ("own", "guidepup")):
            result = voided(run(backend, 0, links=(), **probed()), run(backend, 1), run(backend, 2, **self.AD),
                            run(other, 0, **self.AD), run(other, 1))
            self.assertEqual(result["differences"], [], backend)
            self.assertEqual((result["saving"]["pairs"], result["captures"]), (2, 4))
            self.assertEqual(rows(result), [(backend, 1, True, False)])
            self.assertEqual(result["void"]["perBackend"], {backend: 1, other: 0})
            self.assertTrue(result["savesEnough"])

    def test_a_mark_after_the_change_voids_too(self):
        result = voided(run("guidepup", 0), run("guidepup", 1), run("own", 0, **probed("after")), run("own", 1), run("own", 2))
        self.assertEqual(rows(result), [("own", 1, True, False)])

    def test_both_passes_of_one_backend_are_replaced_in_order(self):
        result = voided(run("guidepup", 0, **probed()), run("guidepup", 1, **probed()), run("guidepup", 2, **self.AD),
                        run("guidepup", 3), run("own", 0, **self.AD), run("own", 1))
        self.assertEqual(result["differences"], [])
        self.assertEqual(rows(result), [("guidepup", 1, True, False), ("guidepup", 2, True, False)])

    def test_a_bare_replacement_counts(self):
        result = voided(run("guidepup", 0, **probed()), run("guidepup", 1), run("guidepup", 2, **probed()), *self.PAIR)
        self.assertEqual(rows(result), [("guidepup", 1, True, True)])
        self.assertEqual(result["saving"]["pairs"], 2)

    def test_a_void_capture_with_no_replacement_leaves_its_pass_out(self):
        result = voided(run("guidepup", 0, **probed()), run("guidepup", 1), *self.PAIR)
        self.assertEqual(rows(result), [("guidepup", 1, False, None)])
        self.assertEqual((result["saving"]["pairs"], result["captures"]), (1, 3))
        self.assertFalse(result["savesEnough"])

    def test_a_void_capture_is_not_one_of_guidepups_own_two(self):
        result = voided(run("guidepup", 0, links=("Bare",), **probed()), run("guidepup", 1), run("guidepup", 2),
                        run("own", 0, links=("Bare",)), run("own", 1))
        self.assertEqual(reasons(result), [(1, None)])

    def test_a_failed_read_is_not_void_and_a_third_capture_is_refused(self):
        with self.assertRaisesRegex(ValueError, "3 captures of 18117 on a with guidepup; keep 2"):
            voided(run("guidepup", 0, **probed(read=False)), run("guidepup", 1), run("guidepup", 2), *self.PAIR)

    def test_a_replacement_is_not_replaced(self):
        with self.assertRaisesRegex(ValueError, "keep 3"):
            voided(*(run("guidepup", start, **(probed() if start != 1 else {})) for start in range(4)), *self.PAIR)

    def test_a_replacement_that_never_started_leaves_the_order_as_it_was(self):
        with tempfile.TemporaryDirectory() as root:
            for index, spec in enumerate((run("guidepup", 0, **probed()), run("guidepup", 1), run("guidepup", 2, status="cancelled"))):
                job(root, "fj-%d" % index, **spec)
            path = os.path.join(root, "fj-2", "manifest.json")
            with open(path, encoding="utf-8") as handle:
                manifest = json.load(handle)
            del manifest["captures"][0]["startedAt"]
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(manifest, handle)
            captures, voids = timed_comparison.load_captures(root, 2, True)
        self.assertEqual([captures[("18117", "a", "guidepup", number)]["finished"] for number in (1, 2)], [False, True])
        self.assertTrue(voids[0]["replaced"])

    def test_an_original_that_never_started_keeps_its_pass(self):
        with tempfile.TemporaryDirectory() as root:
            for index, spec in enumerate((run("guidepup", 0, status="cancelled"), run("guidepup", 1, **probed()), run("guidepup", 2))):
                job(root, "fj-%d" % index, **spec)
            path = os.path.join(root, "fj-0", "manifest.json")
            with open(path, encoding="utf-8") as handle:
                manifest = json.load(handle)
            del manifest["captures"][0]["startedAt"]
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(manifest, handle)
            captures, voids = timed_comparison.load_captures(root, 2, True)
        self.assertEqual([captures[("18117", "a", "guidepup", number)]["finished"] for number in (1, 2)], [False, True])
        self.assertEqual([(row["pass"], row["replaced"]) for row in voids], [(2, True)])

    def test_a_failed_second_try_on_a_bare_page_is_said_to_be_bare(self):
        result = voided(run("guidepup", 0, **probed()), run("guidepup", 1), run("guidepup", 2, status="failed", **probed()), *self.PAIR)
        self.assertEqual(rows(result), [("guidepup", 1, True, True)])

    def test_without_the_flag_a_bare_capture_counts_and_nothing_says_void(self):
        result = voided(run("guidepup", 0, **probed()), run("guidepup", 1), *self.PAIR, void_bare=False)
        self.assertEqual(result["saving"]["pairs"], 2)
        self.assertNotIn("void", result)
        with self.assertRaisesRegex(ValueError, "keep 2"):
            voided(run("guidepup", 0, **probed()), run("guidepup", 1), run("guidepup", 2), *self.PAIR, void_bare=False)


if __name__ == "__main__":
    unittest.main()
