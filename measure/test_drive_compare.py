"""drive_compare.py on hand-written lists, steps and keys: the difference counts, the parts of a plan, and late utterances by page."""

import unittest

import compare
import drive_compare as dc
import report


def step(key, *texts):
    return {"g": key, "t": 0.0, "u": [{"p": t, "t": 0.0} for t in texts]}


class Lists(unittest.TestCase):
    def test_equal_changed_missing_and_extra_are_counted_separately(self):
        record = ["Home, link", "About us, link", "Contact the team, link", "Privacy, link"]
        rebuilt = ["Home, link", "About us, links", "Press, link", "Contact the team, link"]
        row = dc.list_difference(rebuilt, record)
        self.assertEqual((row["equal"], row["changed"], row["missing"], row["extra"]), (2, 1, 1, 1))
        self.assertEqual((row["record"], row["rebuilt"]), (4, 4))

    def test_identical_lists_are_all_equal(self):
        row = dc.list_difference(["a b", "c d"], ["a b", "c d"])
        self.assertEqual((row["equal"], row["changed"], row["missing"], row["extra"]), (2, 0, 0, 0))

    def test_the_end_of_a_sweep_and_a_silent_step_are_not_entries(self):
        steps = [step("h", "One, heading"), step("h", "Two, heading"), step("h", "no next heading"), step("h")]
        self.assertEqual(dc.first_texts(steps, {"h"}), ["One, heading", "Two, heading"])

    def test_utterances_after_the_first_are_counted_apart_because_guidepup_keeps_none_of_them(self):
        steps = [step("tab", "a"), step("tab", "b", "c", "d"), step("tab", "e", "f"), step("h", "x", "y")]
        self.assertEqual(dc.later_utterances(steps, {"tab"}), (2, 3))

    def test_a_sweep_is_read_in_the_direction_that_fits(self):
        steps = [step("shift+h", "Two, heading"), step("shift+h", "One, heading")]
        row, direction = dc.best_direction(steps, "h", ["Two, heading", "One, heading"])
        self.assertEqual((direction, row["equal"]), ("backward", 2))

    def test_the_rebuilt_lists_cover_the_read_through_the_focus_order_and_every_structure_list(self):
        record = {"capture": {"transcript": ["a b"], "interaction": {"focusOrder": ["c d"]},
                              **{"structure": {"headings": [], "links": [], "landmarks": [], "formFields": [], "graphics": [], "lists": [], "tableCells": [], "frames": []}}}}
        rows = dc.rebuilt_lists([step("downArrow", "a b"), step("NVDA+tab", "c d")], record)
        self.assertEqual(set(rows), {"transcript", "interaction.focusOrder", *dc.SWEEP_KEYS})
        self.assertEqual((rows["transcript"]["equal"], rows["interaction.focusOrder"]["equal"]), (1, 1))


class Parts(unittest.TestCase):
    def test_a_page_splits_into_read_through_letter_sweeps_and_tab_walk_each_from_its_anchor(self):
        keys = ["NVDA+upArrow", "escape", "control+home"] + ["downArrow"] * 3 + ["escape", "control+home", "h", "h", "shift+h", "escape", "control+home", "k", "k"] + ["tab", "NVDA+tab", "tab", "NVDA+tab"]
        parts = dc.split_parts(keys)
        self.assertEqual([p["name"] for p in parts], ["read-through", "letters-h", "letters-k", "tab-walk"])
        self.assertEqual(parts[0]["keys"][:3], ["NVDA+upArrow", "escape", "control+home"])
        self.assertEqual(parts[1]["keys"], ["escape", "control+home", "h", "h", "shift+h"])
        self.assertEqual(parts[3]["keys"], ["tab", "NVDA+tab", "tab", "NVDA+tab"])
        self.assertEqual([k for p in parts for k in p["keys"]], keys)  # nothing is dropped or reordered

    def test_a_letter_swept_twice_gets_two_parts_with_distinct_names(self):
        parts = dc.split_parts(["h", "k", "h"])
        self.assertEqual([p["name"] for p in parts], ["letters-h", "letters-k", "letters-h-2"])

    def test_keys_that_belong_to_no_kind_at_the_end_stay_with_the_last_part(self):
        parts = dc.split_parts(["tab", "escape"])
        self.assertEqual(parts[0]["keys"], ["tab", "escape"])

    def test_shift_tab_is_part_of_the_tab_walk_and_a_chord_with_shift_and_a_letter_is_a_letter(self):
        self.assertEqual(dc.key_class("shift+tab"), ("tabwalk", "tab"))
        self.assertEqual(dc.key_class("shift+H"), ("letter", "h"))
        self.assertEqual(dc.key_class("control+home"), (None, None))


def hello(wall=1766318400.0):
    return {"v": 1, "seq": 1, "t": 1000.0, "type": "hello", "nvda": "2026.1.1", "wallClock": wall}


def ev(seq, t, kind, **fields):
    return {"v": 1, "seq": seq, "t": 1000.0 + t, "type": kind, **fields}


class Late(unittest.TestCase):
    def session(self):
        """Two Tab steps 10 s apart. The first has a speech 300 ms after `settled`, which a 250 ms window misses."""
        return [hello(),
                ev(2, 0, "gesture", key="tab", isModifier=False, commandId=None), ev(3, 10, "speech", raw="['a']", text="a", source={}),
                ev(4, 20, "settled", after=2), ev(5, 320, "speech", raw="['b']", text="b", source={}),
                ev(6, 10000, "gesture", key="tab", isModifier=False, commandId=None), ev(7, 10010, "speech", raw="['c']", text="c", source={}),
                ev(8, 10020, "settled", after=6)]

    def test_a_late_utterance_belongs_to_the_page_whose_capture_holds_its_step(self):
        session = self.session()
        origin = compare.stream_time_of_day(session)(session[1])
        caps = [{"page": "18182", "status": "done", "start": origin - 1, "end": origin + 5, "record": None},
                {"page": "18117", "status": "done", "start": origin + 8, "end": origin + 15, "record": None}]
        late, outside = dc.late_by_page(caps, [session])
        self.assertEqual((late, outside), ({"18182": {"tab": 1}}, {}))

    def test_a_late_utterance_outside_every_capture_is_counted_apart_never_dropped(self):
        session = self.session()
        origin = compare.stream_time_of_day(session)(session[1])
        caps = [{"page": "18117", "status": "done", "start": origin + 8, "end": origin + 15, "record": None}]
        late, outside = dc.late_by_page(caps, [session])
        self.assertEqual((late, outside), ({}, {"tab": 1}))

    def test_the_window_decides_what_is_late(self):
        session = self.session()
        steps = report.steps_of(session)
        self.assertEqual(len(report.idle_with_window(steps[0], 250)[1]), 1)
        self.assertEqual(len(report.idle_with_window(steps[0], 500)[1]), 0)




class HoldSummaries(unittest.TestCase):
    """The summaries of a hold's own records, on hand-written JSON lines."""

    def write(self, name, rows):
        import json, os, tempfile  # noqa: E401
        folder = getattr(self, "folder", None) or tempfile.mkdtemp()
        self.folder = folder
        with open(os.path.join(folder, name), "w") as handle:
            handle.write("".join(json.dumps(r) + "\n" for r in rows))
        return {"14": folder}

    def test_cancel_trials_are_counted_per_key_and_way_with_the_order_of_cancel_and_speech(self):
        trial = lambda way, cancelled, before, ms: {"kind": "cancelTrial", "key": "tab", "way": way, "trial": 1, "cancelled": cancelled, "cancelMs": ms, "beforeNewSpeech": before}  # noqa: E731
        results = self.write("cancel.cancel.jsonl", [trial("client", True, True, 2.0), trial("client", True, False, 4.0), trial("none", False, None, None)])
        out = dc.hold_cancel(results)["14"]
        self.assertEqual((out["tab/client"]["trials"], out["tab/client"]["cancelled"], out["tab/client"]["before_new_speech"], out["tab/client"]["after_new_speech"]), (2, 2, 1, 1))
        self.assertEqual(out["tab/client"]["cancel_ms"]["median"], 3.0)
        self.assertEqual((out["tab/none"]["cancelled"], out["tab/none"]["trials"]), (0, 1))

    def test_late_utterances_are_counted_per_page_and_key_with_how_late_they_were(self):
        step = lambda key, late: {"kind": "step", "key": key, "late": [{"text": "x", "afterIdleMs": ms} for ms in late]}  # noqa: E731
        results = self.write("pause-18146.pause.jsonl", [step("tab", [120.5, 300.0]), step("tab", []), step("downArrow", [])])
        out = dc.hold_late(results)["18146@14"]
        self.assertEqual((out["steps"], out["late_utterances"]), (3, 2))
        self.assertEqual((out["by_key"]["tab"]["steps_with_late"], out["by_key"]["tab"]["late_utterances"]), (1, 2))
        self.assertEqual(out["by_key"]["tab"]["after_idle_ms"]["max"], 300.0)
        self.assertEqual(out["by_key"]["downArrow"]["late_utterances"], 0)

    def test_faults_are_counted_by_outcome_with_the_check_that_found_them_and_the_seconds(self):
        row = lambda fault, outcome, via, seconds, recovered: {"kind": "faultResult", "fault": fault, "trial": 1, "outcome": outcome, "via": via, "secondsToDetect": seconds, "recoveredMs": recovered}  # noqa: E731
        results = self.write("faults.faults.jsonl", [row("cut", "detected", "closed socket", 0.01, 300), row("cut", "detected", "closed socket", 0.03, 320),
                                                     row("suspend-on-gesture", "silent", None, None, 400), row("suspend-on-gesture", "no-effect", None, None, None)])
        out = dc.hold_faults(results)["14"]
        self.assertEqual((out["cut"]["detected"], out["cut"]["via"]), (2, {"closed socket": 2}))
        self.assertEqual(out["cut"]["seconds_to_detect"]["max"], 0.03)
        self.assertEqual((out["suspend-on-gesture"]["silent"], out["suspend-on-gesture"]["no_effect"], out["suspend-on-gesture"]["never_recovered"]), (1, 1, 1))

    def test_a_replay_is_compared_with_the_capture_it_was_planned_from(self):
        import json, os, tempfile  # noqa: E401
        folder = tempfile.mkdtemp()
        rows = [{"kind": "step", "part": "read-through", "key": "downArrow", "utterances": [t], "durationMs": 300} for t in ("One one", "Two two")]
        with open(os.path.join(folder, "replay-18117.replay.jsonl"), "w") as handle:
            handle.write("".join(json.dumps(r) + "\n" for r in rows))
        plans = tempfile.mkdtemp()
        with open(os.path.join(plans, "plan-18117.json"), "w") as handle:
            json.dump({"page": "18117", "box": "16", "parts": [{"name": "read-through", "keys": ["downArrow", "downArrow"]}]}, handle)
        record = {"capture": {"transcript": ["One one", "Two two"], "interaction": {"focusOrder": []},
                              "structure": {"headings": [], "links": [], "landmarks": [], "formFields": [], "graphics": [], "lists": [], "tableCells": [], "frames": []}}}
        original = dc.report.captures_by_box
        dc.report.captures_by_box = lambda jobs: {"a11y-worker-16": [{"page": "18117", "record": record}]}
        try:
            out = dc.hold_lists({"14": folder}, "unused", plans)["18117@14"]
        finally:
            dc.report.captures_by_box = original
        self.assertEqual(out["read_through"], {"matched": 2, "of": 2, "steps": 2})
        self.assertEqual((out["steps_run"], out["steps_planned"], out["lists"]["transcript"]["equal"]), (2, 2, 2))
        self.assertEqual(out["step_ms_by_key"]["downArrow"]["median"], 300)


class Recheck(unittest.TestCase):
    """The add-on's own record decides what a trial the client did not report as an error really was."""

    def events(self, *rows):
        return [(t, {"type": kind, **extra}) for t, kind, extra in rows]

    def test_a_step_that_finished_before_the_fault_landed_is_not_a_silent_fault(self):
        events = self.events((1000, "gesture", {"key": "tab"}), (1120, "speech", {}), (1380, "idle", {}), (1400, "gesture", {"key": "tab"}))
        self.assertEqual(dc.recheck_undetected(events, 1001), "finished before the fault")

    def test_speech_more_than_a_second_after_the_idle_is_a_cut_off_step_that_looked_complete(self):
        events = self.events((1000, "gesture", {"key": "tab"}), (1000, "speech", {}), (1260, "idle", {}), (16500, "speech", {}), (16700, "idle", {}))
        self.assertEqual(dc.recheck_undetected(events, 1000), "cut off")

    def test_a_modifier_is_not_the_step_and_a_missing_step_is_unknown(self):
        events = self.events((900, "gesture", {"key": "control", "isModifier": True}), (1000, "gesture", {"key": "tab"}), (1100, "speech", {}), (1360, "idle", {}))
        self.assertEqual(dc.recheck_undetected(events, 1000), "finished before the fault")
        self.assertEqual(dc.recheck_undetected([], 1000), "unknown")

    def test_a_restart_gives_each_session_its_own_wall_clock_base(self):
        import json, os, tempfile  # noqa: E401
        path = os.path.join(tempfile.mkdtemp(), "a11-799-stream.jsonl")
        rows = [{"type": "hello", "t": 100.0, "wallClock": 1000.0}, {"type": "speech", "t": 600.0}, {"type": "hello", "t": 5.0, "wallClock": 1010.0}, {"type": "speech", "t": 505.0}]
        with open(path, "w") as handle:
            handle.write("".join(json.dumps(r) + "\n" for r in rows) + '{"type": "spee')  # a half line at the end
        walls = [w for w, _ in dc.stream_on_wall_clock(path)]
        self.assertEqual(walls, [1000000.0, 1000500.0, 1010000.0, 1010500.0])


class Merge(unittest.TestCase):
    def test_a_read_through_that_stopped_short_is_taken_from_the_rerun(self):
        step = lambda part, n: {"kind": "step", "part": part, "key": "x%d" % n}  # noqa: E731
        first = [step("read-through", 0), step("tab-walk", 1)]
        again = [step("read-through", 0), step("read-through", 1), step("read-through", 2)]
        rows, have = dc.merge_read_through(first, again)
        self.assertEqual(have, {"first_run": 1, "rerun": 3})
        self.assertEqual([r["part"] for r in rows], ["tab-walk", "read-through", "read-through", "read-through"])

    def test_a_complete_first_read_through_is_kept(self):
        step = lambda part: {"kind": "step", "part": part, "key": "x"}  # noqa: E731
        first = [step("read-through")] * 3
        rows, have = dc.merge_read_through(first, [step("read-through")] * 3)
        self.assertEqual((rows, have["first_run"]), (first, 3))


class Robust(unittest.TestCase):
    def test_a_half_written_last_line_is_skipped(self):
        import os, tempfile  # noqa: E401
        path = os.path.join(tempfile.mkdtemp(), "x.jsonl")
        with open(path, "w") as handle:
            handle.write('{"kind": "step"}\n{"kind": "ste')
        self.assertEqual(dc.read_jsonl(path), [{"kind": "step"}])

    def test_a_malformed_line_before_the_last_is_an_error_not_a_missing_record(self):
        import os, tempfile  # noqa: E401
        path = os.path.join(tempfile.mkdtemp(), "x.jsonl")
        with open(path, "w") as handle:
            handle.write('{"kind": "step"}\n{"kind": "ste\n{"kind": "step"}\n')
        with self.assertRaisesRegex(ValueError, "line 2 is not JSON"):
            dc.read_jsonl(path)

    def test_an_empty_results_folder_writes_nothing(self):
        import os, tempfile  # noqa: E401
        out = tempfile.mkdtemp()
        with self.assertRaises(SystemExit):
            dc.hold(tempfile.mkdtemp(), "unused", "unused", out)
        self.assertEqual(os.listdir(out), [])


if __name__ == "__main__":
    unittest.main()
