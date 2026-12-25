"""One page of the fifth comparison, compared again with eight captures of each backend on each box (A11-958).

    python3 -I measure/page_again.py --jobs DIR --earlier DIR [DIR] --before measure/results/fifth_comparison.json \\
        --out FILE [--detail FILE]
    python3 -I measure/page_again.py --table DIR [DIR ...] --out FILE

The rule is `repeat_comparison.py`'s, unchanged: its `report` judges the captures, and every part of it is that file's
own code but one. `permutation_test` there lists every relabelling, which with eight captures of each backend on two boxes
is 12870 x 12870 = 165636900. The statistic is a sum over boxes, so `tallied_permutation_test` counts the same
relabellings by tallying each box's values and combining the tallies. It replaces that one function while `report` runs.

--jobs holds this run's fetched fleet jobs and --earlier those of the third and fourth comparisons, as for
repeat_comparison.py. --before is the fifth comparison's committed result: its figures for this page are copied, not
recomputed. --out holds no page text and no address. --detail holds page text and is never committed.

--out also says how each capture's NVDA started (`starts`), and --table writes only that, for folders of stored captures:
  nvdaStartSeconds  the last `nvdaStart` mark less the mark before it, leaving out `rendererMemory`;
  restarts          successful `nvdaStart` marks beyond the first;
  english           whether the transcript's second line starts with "English, ";
  unaskedEnglish    ours only: a phrase no key caused, heard before the capture's first command had ended, named English.
"""

import argparse
import collections
import contextlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repeat_comparison
import timed_comparison

PAGES, BOXES, PASSES = 1, 2, 8
PAGE = "18182"
LANGUAGE = "English"


def tallied_permutation_test(boxes):
    """What `repeat_comparison.permutation_test` answers, without listing every combination of the boxes' relabellings."""
    (_, ours_total), (_, theirs_total) = repeat_comparison.pair_counts(boxes)
    if not ours_total or not theirs_total:
        return None

    def contribution(box):
        (ours_differ, _), (theirs_differ, _) = repeat_comparison.pair_counts([box])
        return ours_differ * theirs_total - theirs_differ * ours_total

    observed = 0
    tally = collections.Counter({0: 1})
    for box in boxes:
        observed += contribution(box)
        of_box = collections.Counter(contribution(one) for one in repeat_comparison.relabellings(*box))
        combined = collections.Counter()
        for total, ways in tally.items():
            for value, count in of_box.items():
                combined[total + value] += ways * count
        tally = combined
    return sum(ways for total, ways in tally.items() if total >= observed), sum(tally.values())


@contextlib.contextmanager
def tallied_count():
    listed = repeat_comparison.permutation_test
    repeat_comparison.permutation_test = tallied_permutation_test
    try:
        yield
    finally:
        repeat_comparison.permutation_test = listed


def start_seconds(diagnostics):
    marks = [mark for mark in diagnostics if mark.get("event") != "rendererMemory"]
    starts = [index for index, mark in enumerate(marks) if mark.get("event") == "nvdaStart"]
    if not starts or starts[-1] == 0:
        return None
    return round((marks[starts[-1]]["atMs"] - marks[starts[-1] - 1]["atMs"]) / 1000, 1)


def names_language(phrase):
    return LANGUAGE in phrase.split(", ")


def unasked_language(diagnostics):
    """None without our NVDA's record. `afterStep` -1 is speech heard before the capture's first command had ended."""
    record = next((mark for mark in diagnostics if mark.get("event") == "ownNvdaRecord"), None)
    if record is None:
        return None
    return any(one["afterStep"] < 0 and (one.get("cause") or {}).get("kind") != "key" and names_language(one["phrase"])
               for one in record.get("late") or [])


def start_row(job_dir, manifest, entry):
    capture = repeat_comparison.read_capture(job_dir, manifest, entry)
    record = timed_comparison.record_of(job_dir, entry)
    diagnostics = record.get("diagnostics") or []
    lines = record.get("transcript") or []
    return {
        **{name: capture[name] for name in ("job", "page", "box", "backend")},
        "state": repeat_comparison.state_of(capture),
        "nvdaFresh": capture["fresh"],
        "nvdaStartSeconds": start_seconds(diagnostics),
        "restarts": max(sum(mark.get("event") == "nvdaStart" and bool(mark.get("ok")) for mark in diagnostics) - 1, 0),
        "english": lines[1].startswith(LANGUAGE + ", ") if len(lines) > 1 else None,
        "unaskedEnglish": unasked_language(diagnostics),
    }


def start_table(jobs_dir):
    return [start_row(job_dir, manifest, entry)
            for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir) for entry in manifest["captures"]]


def figures_before(path):
    """The fifth comparison's figures for this page, as its committed file holds them."""
    with open(path, encoding="utf-8") as handle:
        before = json.load(handle)
    return {"design": before["design"], "page": before["pages"][PAGE], "saving": before["saving"]["perPage"][PAGE],
            "captures": [row for row in before["captures"] if row["page"] == PAGE]}


def compare(jobs_dir, earlier_dirs, before_path):
    """(figures, detail) of this run."""
    earlier = [capture for folder in earlier_dirs for capture in repeat_comparison.read_jobs(folder)]
    captures = repeat_comparison.read_jobs(jobs_dir)
    others = sorted({capture["page"] for capture in captures} - {PAGE})
    if others:
        raise ValueError("--jobs holds captures of %s; this run compares %s alone" % (", ".join(others), PAGE))
    with tallied_count():
        result, detail = repeat_comparison.report(captures, earlier, PAGES, BOXES, PASSES)
    result["unstartedJobs"] = repeat_comparison.unstarted_jobs(jobs_dir)
    result["starts"] = start_table(jobs_dir)
    result["fifth"] = figures_before(before_path)
    return result, detail


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--jobs")
    mode.add_argument("--table", nargs="+", help="folders of stored jobs: write only how their NVDAs started")
    parser.add_argument("--earlier", nargs="+", help="jobs of the third and fourth comparisons")
    parser.add_argument("--before", help="the fifth comparison's result")
    parser.add_argument("--out", required=True)
    parser.add_argument("--detail")
    args = parser.parse_args(argv)
    if args.table:
        rows = [row for folder in args.table for row in start_table(folder)]
        timed_comparison.write_json(args.out, {"starts": rows})
        print("%d captures" % len(rows))
        return
    if not args.earlier or not args.before:
        parser.error("--jobs needs --earlier and --before")
    result, detail = compare(args.jobs, args.earlier, args.before)
    timed_comparison.write_json(args.out, result)
    if args.detail:
        timed_comparison.write_json(args.detail, detail)
    print("%s%s; saving %s" % (result["verdict"], " (incomplete)" if result["incomplete"] else "", result["saving"]["overall"]))


if __name__ == "__main__":
    main(sys.argv[1:])
