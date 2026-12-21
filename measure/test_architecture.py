"""Tests for A11-800's architecture review: the buffer comparison, the probe's pure parts, the 20 misses and the document."""

import importlib.util
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


buffer_compare = load("buffer_compare", os.path.join(HERE, "architecture", "buffer_compare.py"))
probe_core = load("probe_core", os.path.join(HERE, "architecture", "buffer_probe", "addon", "globalPlugins", "bufferProbe", "probe_core.py"))
inventory = load("inventory", os.path.join(HERE, "architecture", "inventory.py"))


def raw(*strings):
    return repr(list(strings))


class Field:
    def __init__(self, command, field=None):
        self.command, self.field = command, field


class ClassifyTests(unittest.TestCase):
    def keys(self, *items):
        return buffer_compare.utterance_keys([raw(i) for i in items])

    def test_identical_lists_are_all_equal(self):
        a = self.keys("heading", "text", "link")
        self.assertEqual(buffer_compare.classify(a, a), {"equal": 3, "changed": 0, "missing": 0, "extra": 0})

    def test_a_line_that_reads_differently_is_changed(self):
        result = buffer_compare.classify(self.keys("a", "b", "c"), self.keys("a", "B", "c"))
        self.assertEqual(result, {"equal": 2, "changed": 1, "missing": 0, "extra": 0})

    def test_a_line_only_the_walk_said_is_missing_from_the_one_go_read(self):
        result = buffer_compare.classify(self.keys("a", "b", "c"), self.keys("a", "c"))
        self.assertEqual(result, {"equal": 2, "changed": 0, "missing": 1, "extra": 0})

    def test_a_line_only_the_one_go_read_has_is_extra(self):
        result = buffer_compare.classify(self.keys("a", "c"), self.keys("a", "b", "c"))
        self.assertEqual(result, {"equal": 2, "changed": 0, "missing": 0, "extra": 1})

    def test_a_replacement_of_unequal_length_counts_the_remainder_as_missing_or_extra(self):
        result = buffer_compare.classify(self.keys("a", "x", "y", "z"), self.keys("a", "p"))
        self.assertEqual(result, {"equal": 1, "changed": 1, "missing": 2, "extra": 0})

    def test_language_commands_and_empty_strings_do_not_make_a_difference(self):
        with_commands = "['', LangChangeCommand('en'), 'heading', '']"
        self.assertEqual(buffer_compare.utterance_keys([with_commands]), buffer_compare.utterance_keys(["['heading']"]))

    def test_an_utterance_with_nothing_in_it_is_not_counted(self):
        self.assertEqual(buffer_compare.utterance_keys(["['']", "[]"]), [])


class SummariseTests(unittest.TestCase):
    def results(self, **overrides):
        run = {
            "page": "plain", "run": 1,
            "buffer": {"lines": [[raw("a")], [raw("b")]], "mainThreadRunMs": 120.0, "timings": {"wholeBufferFieldsMs": 30.0, "speechForAllLinesMs": 80.0}},
            "walk": {"utterances": [raw("a"), raw("b")]}, "walkWallMs": 9000, "bufferAfter": {"lines": [[raw("a")], [raw("b")], [raw("c")]]},
        }
        run.update(overrides)
        return {"runs": [run]}

    def test_a_run_is_a_row_with_its_times(self):
        row = buffer_compare.summarise(self.results())["plain"]["rows"][0]
        self.assertEqual((row["equal"], row["lines"], row["walkWallMs"], row["linesAfterWalk"]), (2, 2, 9000, 3))
        self.assertTrue(row["passesNvdaFrozenLimit"])

    def test_a_read_over_half_a_second_does_not_pass_the_frozen_limit(self):
        slow = self.results()
        slow["runs"][0]["buffer"]["mainThreadRunMs"] = 612.0
        self.assertFalse(buffer_compare.summarise(slow)["plain"]["rows"][0]["passesNvdaFrozenLimit"])

    def test_a_run_that_raised_is_counted_and_left_out_of_the_medians(self):
        mixed = self.results()
        mixed["runs"].append({"page": "plain", "run": 2, "error": "boom"})
        page = buffer_compare.summarise(mixed)["plain"]
        self.assertEqual((len(page["rows"]), page["errors"]), (1, 1))


class ProbeCoreTests(unittest.TestCase):
    def test_fields_are_counted_and_listed_by_role(self):
        items = [
            Field("controlStart", {"role": "heading", "name": "Hi", "level": 2, "states": []}),
            "Hello",
            Field("controlEnd"),
            Field("formatChange", {}),
            Field("controlStart", {"role": "link", "name": None, "states": ["LINKED"]}),
            "go",
        ]
        summary = probe_core.summarise_fields(items)
        self.assertEqual((summary["textRuns"], summary["textChars"], summary["controlStarts"], summary["formatChanges"]), (2, 7, 2, 1))
        self.assertEqual(summary["roles"], {"heading": 1, "link": 1})
        self.assertEqual(summary["controls"][0]["level"], 2)

    def test_a_sequence_is_written_in_the_form_the_log_uses(self):
        self.assertEqual(probe_core.sequence_repr(["a", "b"]), "['a', 'b']")

    def test_the_probe_sources_compile(self):
        folder = os.path.join(HERE, "architecture", "buffer_probe", "addon", "globalPlugins", "bufferProbe")
        for name in ("__init__.py", "probe_core.py"):
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                compile(handle.read(), name, "exec")


class InventoryTests(unittest.TestCase):
    def test_the_recorded_inventory_is_internally_consistent(self):
        with open(os.path.join(HERE, "results", "architecture_calls.json"), encoding="utf-8") as handle:
            calls = json.load(handle)
        self.assertEqual(calls["nvdaCallTotal"], sum(calls["nvdaCallsByMethod"].values()))
        self.assertEqual(calls["nvdaCallTotal"], sum(calls["nvdaCallsByFile"].values()))
        self.assertRegex(calls["sha"], r"^[0-9a-f]{40}$")

    def test_a_call_named_in_a_comment_is_not_counted(self):
        lines = inventory.code_lines("// nvda.press('x')\n * nvda.stop()\nawait nvda.press('Tab');")
        self.assertEqual(sum(len(inventory.CALL.findall(line)) for line in lines), 1)


if __name__ == "__main__":
    unittest.main()
