"""Twenty pages judged one by one and all together (A11-966). The rule is in docs/twenty-pages.md, fixed before any capture.

    python3 -I measure/twenty_pages/together.py --jobs DIR --design measure/results/twenty_pages_design.json
        [--again DIR] [--not-judged PORT ...] --out FILE [--detail FILE]

--jobs holds the fetched fleet jobs of the first captures and no others; --again those of the pages captured again.
--out holds no page text and no address. --detail holds page text and is never committed.

One page is judged by `repeat_comparison.py`'s own code, with no earlier run: the earlier comparisons hold none of these
pages. This file adds three things to it:
  share      the part of all the ways to relabel a page's captures within a box that would also be no match;
  repeated   a second no match that names the same field, reason, value and side, where at most 5% of the relabellings of
             the new captures would put it there;
  together   three figures summed over the pages, each against --trials relabellings within every page and box.
"""

import argparse
import itertools
import json
import math
import os
import random
import sys
from fractions import Fraction

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import page_again
import repeat_comparison
import timed_comparison
from timed_comparison import BACKENDS

PAGES, PASSES = 20, 4
TRIALS, SEED = 100_000, 966
# 5% shared over the three figures.
TOGETHER_ONE_IN = 60
REPEAT_ONE_IN = 20
# Second captures: 8 a side while at most this many pages fail, else 4; never more pages than the last.
EIGHT_A_SIDE_UP_TO, AGAIN_AT_MOST = 6, 12
FIGURES = ("moreDifferent", "onlyOwn", "onlyGuidepup")
LOAD_TIMEOUT_MARK = "pageLoadTimedOut"


def page_boxes(counted, page):
    """[(guidepup's counted captures, ours)] of one page, a box each, in the boxes' order."""
    boxes = sorted({box for one, box, _, _ in counted if one == page})
    return [tuple([capture for key, capture in sorted(counted.items()) if key[:3] == (page, box, backend)]
                  for backend in BACKENDS) for box in boxes]


def varying_fields(boxes):
    captures = [one for box in boxes for side in box for one in side]
    return [name for name in sorted({name for one in captures for name in one["parts"]})
            if len({repeat_comparison.text_of(one["parts"].get(name)) for one in captures}) > 1]


def labellings(boxes):
    """Every way to relabel the captures within each box. The first is the one that was run."""
    return itertools.product(*(list(repeat_comparison.relabellings(*box)) for box in boxes))


def only_values(labelled, name):
    """(values only ours gave, values only guidepup gave) in one field, by the per-page rule's terms."""
    theirs, ours = (repeat_comparison.values_of([one for box in labelled for one in box[side]], name) for side in (0, 1))
    return ours - theirs, theirs - ours - repeat_comparison.EMPTY_VALUES


def excess(labelled, name):
    """The share of ours-against-guidepup pairs that differ, less guidepup against itself; 0 where a kind of pair is missing."""
    texts = [tuple([repeat_comparison.text_of(one["parts"].get(name)) for one in side] for side in box) for box in labelled]
    (ours_differ, ours_total), (theirs_differ, theirs_total) = repeat_comparison.pair_counts(texts)
    if not ours_total or not theirs_total:
        return Fraction(0)
    return Fraction(ours_differ, ours_total) - Fraction(theirs_differ, theirs_total)


def tables_of(boxes):
    """(one (moreDifferent, onlyOwn, onlyGuidepup) for each labelling, the share of labellings that are no match)."""
    fields = varying_fields(boxes)
    figures, broken = [], []
    excesses = {name: [] for name in fields}
    for labelled in labellings(boxes):
        only = [only_values(labelled, name) for name in fields]
        for name in fields:
            excesses[name].append(excess(labelled, name))
        mean = sum((excesses[name][-1] for name in fields), Fraction(0)) / len(fields) if fields else Fraction(0)
        figures.append((mean, sum(len(own) for own, _ in only), sum(len(theirs) for _, theirs in only)))
        broken.append(any(own or theirs for own, theirs in only))
    for values in excesses.values():
        ranked = sorted(values)
        # The per-page rule's third part, for every labelling at once: p is the share with a statistic at least as large.
        first_at = {}
        for index, value in enumerate(ranked):
            first_at.setdefault(value, index)
        for index, value in enumerate(values):
            at_least = len(ranked) - first_at[value]
            broken[index] = broken[index] or repeat_comparison.beyond_chance((at_least, len(ranked)))
    return figures, sum(broken) / len(broken)


def together_test(tables, trials=TRIALS, seed=SEED):
    """{figure: {observed, p}} over the pages' tables: a random labelling of each page, `trials` times."""
    result = {}
    scale = math.lcm(1, *(Fraction(row[0]).denominator for table in tables for row in table))
    whole = [[(int(row[0] * scale), row[1], row[2]) for row in table] for table in tables]
    observed = [sum(table[0][figure] for table in whole) for figure in range(len(FIGURES))]
    chance = random.Random(seed)
    at_least = [0] * len(FIGURES)
    for _ in range(trials):
        drawn = [chance.choice(table) for table in whole]
        for figure, total in enumerate(map(sum, zip(*drawn))):
            at_least[figure] += total >= observed[figure]
    for figure, name in enumerate(FIGURES):
        value = observed[figure] / scale if figure == 0 else observed[figure]
        p = Fraction(at_least[figure], trials)
        result[name] = {"observed": round(value, 4), "p": round(float(p), 5), "noMatch": p * TOGETHER_ONE_IN <= 1}
    return result


def share_with_only(boxes, name, value, side):
    """The share of labellings that would give `value` on that side (0 ours, 1 guidepup's) alone."""
    ways = [value in only_values(labelled, name)[side] for labelled in labellings(boxes)]
    return sum(ways) / len(ways)


def repeats(first_detail, second_figures, second_detail, second_boxes):
    """(what of a page's second no match repeats its first, what came back or is new and could be chance)."""
    repeated, chance = [], []
    for name, row in second_figures["fields"].items():
        before = first_detail.get(name, {"new": [], "missing": [], "decidedBy": []})
        for side, part in enumerate(("new", "missing")):
            for value in second_detail[name][part]:
                share = share_with_only(second_boxes, name, value, side)
                again = value in before[part] and share * REPEAT_ONE_IN <= 1
                (repeated if again else chance).append({"field": name, "reason": part, "value": value, "share": round(share, 4)})
        if "moreDifferent" in row["decidedBy"]:
            again = "moreDifferent" in before["decidedBy"]
            (repeated if again else chance).append({"field": name, "reason": "moreDifferent", "share": row["p"]})
    return repeated, chance


def captured_again(failing, shares):
    """(the pages to capture again, captures of each backend each). A page with an empty place goes first: its share is 0."""
    ranked = sorted(failing, key=lambda page: (shares[page], page))
    return ranked[:AGAIN_AT_MOST], 2 * PASSES if len(failing) <= EIGHT_A_SIDE_UP_TO else PASSES


def judge(captures, boxes, passes_of):
    """(figures, detail, {page: its captures by box}). `passes_of` gives a page's captures of each backend on each box.
    `repeat_comparison.report` takes one count for every page, so this is its body with a count a page."""
    counted, rows, judged, fields = {}, [], {}, {}
    for page in sorted({one["page"] for one in captures}):
        filled, its = repeat_comparison.fill_places([one for one in captures if one["page"] == page], passes_of(page))
        counted.update(filled)
        rows += its
        judged[page], fields[page] = repeat_comparison.judge_page(page, filled, [], boxes, passes_of(page))
        for name, row in fields[page].items():
            row["decidedBy"] = judged[page]["fields"][name]["decidedBy"]
    pairs = timed_comparison.pairs_of(counted)
    result = {
        "pages": judged,
        "captures": [repeat_comparison.capture_row(row) for row in rows],
        "emptyPages": {name: sum(row["emptyPage"] for row in rows if row["backend"] == name) for name in BACKENDS},
        "cutShortOnlyOwn": timed_comparison.cut_short_only_own(pairs),
        "saving": timed_comparison.savings(pairs),
    }
    detail = {"fields": fields, "failures": {row["job"]: row["failure"] for row in rows if row["failure"]}}
    return result, detail, {page: page_boxes(counted, page) for page in judged}


def second_judgement(captures, first_detail, wanted):
    """{page: its second figures, what repeated and what could be chance}. `wanted` is {page: captures of each backend it
    was to have}: 8 as 4 on each of two boxes, fewer on one box or evenly on two. A page with fewer is incomplete."""
    found, detail = {}, {}
    for page in sorted({one["page"] for one in captures} & set(wanted)):
        same = [one for one in captures if one["page"] == page]
        on = 2 if wanted[page] == 2 * PASSES else len({one["box"] for one in same})
        result, its, boxes = judge(same, on, lambda _: wanted[page] // on)
        figures = result["pages"][page]
        repeated, chance = repeats(first_detail[page], figures, its["fields"][page], boxes[page])
        found[page] = {**figures, "repeated": [without_value(one) for one in repeated],
                       "couldBeChance": [without_value(one) for one in chance], "captures": result["captures"]}
        detail[page] = {"fields": its["fields"][page], "repeated": repeated, "couldBeChance": chance}
    return found, detail


def without_value(row):
    return {name: value for name, value in row.items() if name != "value"}


def never_loaded(job_dir, entry):
    diagnostics = timed_comparison.record_of(job_dir, entry).get("diagnostics") or []
    return any(mark.get("event") == LOAD_TIMEOUT_MARK for mark in diagnostics)


def capture_marks(jobs_dir):
    """How each capture's NVDA started, and whether its page never loaded."""
    never = [never_loaded(job_dir, entry)
             for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir) for entry in manifest["captures"]]
    return [{**row, "pageLoadTimedOut": timed_out} for row, timed_out in zip(page_again.start_table(jobs_dir), never)]


def voids_and_failures(rows):
    """{backend: {void, failed}} over every capture, second tries and second captures included."""
    return {backend: {state: sum(row["backend"] == backend and row["state"] == state for row in rows) for state in ("void", "failed")}
            for backend in BACKENDS}


def design_passes(path):
    """{page: captures of each backend} from the design file."""
    with open(path, encoding="utf-8") as handle:
        return {timed_comparison.page_of(row["url"]): row["passes"] for row in json.load(handle)["pages"]}


def compare(jobs_dir, again_dir=None, not_judged=(), pages=PAGES, trials=TRIALS, passes_by_page=None):
    """(figures, detail). A page `passes_by_page` does not name was to have PASSES captures of each backend."""
    passes_by_page = passes_by_page or {}
    first, first_detail, boxes = judge(repeat_comparison.read_jobs(jobs_dir), 1, lambda page: passes_by_page.get(page, PASSES))
    judged = sorted(page for page in first["pages"] if page not in not_judged)
    tables = {page: tables_of(boxes[page]) for page in judged}
    shares = {page: 0.0 if first["pages"][page]["incomplete"] else tables[page][1] for page in judged}
    failing = [page for page in judged if first["pages"][page]["result"] == "no match"]
    again, passes = captured_again(failing, shares)
    second, second_detail = {}, {}
    if again_dir:
        # A page with more captures than PASSES the first time gets at least as many the second.
        wanted = {page: max(passes, passes_by_page.get(page, PASSES)) for page in again if page not in not_judged}
        second, second_detail = second_judgement(repeat_comparison.read_jobs(again_dir), first_detail["fields"], wanted)
    figures = together_test([tables[page][0] for page in judged], trials)
    empty = len(judged) != pages or any(first["pages"][page]["incomplete"] for page in judged) or any(
        one["incomplete"] for one in second.values())
    repeated = sorted(page for page, one in second.items() if one["repeated"])
    decided = [name for name, row in figures.items() if row["noMatch"]]
    decided += ["repeated"] * bool(repeated) + ["emptyPlace"] * empty
    result = {
        "verdict": "no match" if decided else "match",
        "decidedBy": decided,
        "together": figures,
        "trials": trials,
        "seed": SEED,
        "noMatchPages": failing,
        "noMatchPagesExpectedByChance": round(sum(tables[page][1] for page in judged), 2),
        "toCaptureAgain": {"pages": again, "capturesOfEachBackend": passes},
        "notCapturedAgain": sorted(set(failing) - set(second)),
        "repeatedPages": repeated,
        "notJudged": sorted(not_judged),
        "pages": {page: {**first["pages"][page], "share": round(tables[page][1], 4) if page in tables else None, "again": second.get(page)}
                  for page in sorted(first["pages"])},
        "captures": first["captures"],
        "voidsAndFailures": voids_and_failures(first["captures"] + [row for one in second.values() for row in one["captures"]]),
        "emptyPages": first["emptyPages"],
        "cutShortOnlyOwn": first["cutShortOnlyOwn"],
        "saving": first["saving"],
        "starts": capture_marks(jobs_dir) + (capture_marks(again_dir) if again_dir else []),
        "unstartedJobs": repeat_comparison.unstarted_jobs(jobs_dir) + (repeat_comparison.unstarted_jobs(again_dir) if again_dir else []),
    }
    return result, {"first": first_detail, "again": second_detail}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--design", required=True)
    parser.add_argument("--again")
    parser.add_argument("--not-judged", nargs="+", default=[], help="pages whose served hash changed during the run")
    parser.add_argument("--out", required=True)
    parser.add_argument("--detail")
    args = parser.parse_args(argv)
    result, detail = compare(args.jobs, args.again, args.not_judged, passes_by_page=design_passes(args.design))
    timed_comparison.write_json(args.out, result)
    if args.detail:
        timed_comparison.write_json(args.detail, detail)
    print("%s %s; %d pages no match (%s expected by chance); again: %s at %d a side; saving %s" % (
        result["verdict"], result["decidedBy"], len(result["noMatchPages"]), result["noMatchPagesExpectedByChance"],
        result["toCaptureAgain"]["pages"], result["toCaptureAgain"]["capturesOfEachBackend"], result["saving"]["overall"]))


if __name__ == "__main__":
    main(sys.argv[1:])
