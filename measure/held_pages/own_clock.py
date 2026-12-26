"""Three pages held on a clock of their own, judged by the committed rule, then with each capture left out (A11-986).

    python3 -I measure/held_pages/own_clock.py --jobs DIR --design measure/results/held_pages_own_clock_design.json \
        [--changed PORT ...] [--processes N] --out measure/results/held_pages_own_clock.json [--detail FILE]

The design is docs/held-pages-own-clock.md, committed before the first job. It has no statistic of its own: the rule is
docs/twenty-pages.md's, through `together`'s and `judge`'s functions. judge.py cannot judge this run by itself: it is
fixed at six pages of one box each. There are no second captures.

--jobs holds this run's fetched compared captures and nothing else, second tries among them. --changed names the pages
whose served hash changed during the run. --out holds no page text: a value is named by its number in its page's field,
and --detail, never committed, says what it is.
"""

import argparse
import json
import multiprocessing
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import changes
import judge

together = judge.together
repeat_comparison = judge.repeat_comparison
timed_comparison = judge.timed_comparison
BACKENDS = judge.BACKENDS
TRIALS = together.TRIALS
NO_DOCUMENT = "own-nvda-no-document"


def read_design(path):
    """{page: {"boxes": [...], "passes": captures of each backend on each box}}."""
    with open(path, encoding="utf-8") as handle:
        return {timed_comparison.page_of(row["url"]): {"boxes": row["boxes"], "passes": row["passes"]}
                for row in json.load(handle)["pages"]}


def counted_against_ours(jobs_dir):
    """The jobs of ours that ended in no document, or whose own page was hidden (the ticket's Decision of 2026-12-26)."""
    found = set()
    for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir):
        for entry in manifest["captures"]:
            record = timed_comparison.record_of(job_dir, entry)
            mark = judge.mark_of(record.get("diagnostics") or [], judge.HELD_MARK)
            # The first document is the captured page; a later one may be hidden by a tab the page itself opened.
            hidden = bool(mark and mark.get("documents") and mark["documents"][0].get("hidden"))
            ours = manifest["body"].get("screenReaderBackend") == "own"
            if ours and (hidden or record.get("fault") == NO_DOCUMENT):
                found.add(manifest["job"])
    return found


def as_failures(captures, against):
    """Each capture counted against ours as a failed one: not void, and its place gets no second try."""
    return [{**one, "finished": False, "noSecondTry": True} if one["job"] in against else one for one in captures]


def verdict_of(tables, trials):
    """(the figures over the pages' tables, "no match" where any is at or below 1 in 60)."""
    figures = together.together_test(tables, trials)
    return figures, "no match" if any(row["noMatch"] for row in figures.values()) else "match"


def table_of(boxes):
    return together.tables_of(boxes)[0]


def without(boxes, job):
    return [tuple([one for one in side if one["job"] != job] for side in box) for box in boxes]


# What a worker process of the leave-one-out reads: set before the pool forks, so that no capture is pickled.
_SHARED = {}


def left_out(page_and_job):
    """The figures and verdict with one counted capture left out. The gap is not an empty place."""
    page, job = page_and_job
    by_page, tables, trials = _SHARED["byPage"], _SHARED["tables"], _SHARED["trials"]
    less = [table_of(without(boxes, job)) if name == page else tables[name] for name, boxes in by_page.items()]
    figures, verdict = verdict_of(less, trials)
    backend = next(one["backend"] for box in by_page[page] for side in box for one in side if one["job"] == job)
    return {"job": job, "page": page, "backend": backend, "verdict": verdict, "together": figures}


def leave_each_out(by_page, tables, trials, processes):
    captures = [(page, one["job"]) for page, boxes in by_page.items() for box in boxes for side in box for one in side]
    _SHARED.update(byPage=by_page, tables=tables, trials=trials)
    if processes == 1:
        return [left_out(one) for one in captures]
    with multiprocessing.get_context("fork").Pool(processes) as pool:
        return pool.map(left_out, captures, chunksize=1)


def empty_places(rows, design):
    """Every (page, box, backend, pass) the design asked for and no capture filled."""
    filled = {(row["page"], row["box"], row["backend"], row["pass"]) for row in rows if row["state"] == "counted"}
    return [{"page": page, "box": box, "backend": backend, "pass": number}
            for page, asked in sorted(design.items()) for box in asked["boxes"] for backend in BACKENDS
            for number in range(1, asked["passes"] + 1) if (page, box, backend, number) not in filled]


def one_sided(boxes):
    """(rows naming each value only one side gave by number, {number: its text}), with its captures on each side."""
    captures = [one for box in boxes for side in box for one in side]
    sizes = {backend: sum(one["backend"] == backend for one in captures) for backend in BACKENDS}
    rows, texts = [], {}
    for name in together.varying_fields(boxes):
        ours, theirs = together.only_values(boxes, name)
        for side, values in (("own", ours), ("guidepup", theirs)):
            for value in sorted(values):
                number = len(texts) + 1
                texts[number] = {"field": name, "value": value}
                gave = sum(value in repeat_comparison.values_of([one], name) for one in captures if one["backend"] == side)
                rows.append({"field": name, "value": number, "onlyOn": side, "captures": gave, "of": sizes[side],
                             "most": 2 * gave > sizes[side]})
    return rows, texts


def seconds_a_capture(captures):
    """The median seconds one counted capture of each backend took."""
    found = {backend: [one["seconds"] for one in captures if one["backend"] == backend] for backend in BACKENDS}
    return {backend: round(statistics.median(seconds), 1) if seconds else None for backend, seconds in found.items()}


def clock_of(capture):
    """The page clock the worker recorded in one capture's `timersHeld` mark, or None where it has none."""
    mark = judge.mark_of(capture["diagnostics"], judge.HELD_MARK)
    return mark.get("clock") if mark else None


def outcome_of(verdict, left_out_rows, figures_verdict, empty, changed, without_mark, against):
    """match, no match or open, by the design's table. A stop before the rest is not this script's to judge.
    A capture counted against ours is no match, whatever the verdict on the words is."""
    if against:
        return "no match"
    turned = any(row["verdict"] != figures_verdict for row in left_out_rows)
    return "open" if turned or empty or changed or without_mark else verdict


def judge_run(jobs_dir, design, changed=(), processes=1, trials=TRIALS):
    against = counted_against_ours(jobs_dir)
    captures = as_failures(repeat_comparison.read_jobs(jobs_dir), against)
    unknown = sorted({one["page"] for one in captures} - set(design))
    if unknown:
        raise ValueError("captures of pages the design does not name: %s" % unknown)
    stray = sorted({(one["page"], one["box"]) for one in captures if one["box"] not in design[one["page"]]["boxes"]})
    if stray:
        raise ValueError("captures from boxes the design does not name: %s" % stray)
    counts = {len(asked["boxes"]) for asked in design.values()}
    if len(counts) != 1:
        raise ValueError("the design gives the pages different numbers of boxes")
    judged, detail, by_page = together.judge(captures, counts.pop(), lambda page: design[page]["passes"])
    held = [one for one in judge.read_counted([jobs_dir]) if one["job"] not in against]
    empty = empty_places(judged["captures"], design)
    tables = {page: table_of(boxes) for page, boxes in by_page.items()}
    figures, figures_verdict = verdict_of(list(tables.values()), trials)
    decided = [name for name, row in figures.items() if row["noMatch"]] + ["emptyPlace"] * bool(empty) + ["ownReaderFailed"] * bool(against)
    verdict = "no match" if decided else "match"
    each = leave_each_out(by_page, tables, trials, processes)
    pages, texts = {}, {}
    for page, boxes in by_page.items():
        mine = [one for one in held if one["page"] == page]
        differences, texts[page] = one_sided(boxes)
        pages[page] = {**judged["pages"].get(page, {}), "oneSided": differences, "secondsACapture": seconds_a_capture(mine)}
    marks = {one["job"]: clock_of(one) for one in held}
    without_mark = sorted(job for job, clock in marks.items() if clock is None)
    result = {
        "outcome": outcome_of(verdict, each, figures_verdict, empty, changed, without_mark, against),
        "verdict": verdict,
        "decidedBy": decided,
        "verdictOnWords": figures_verdict,
        "countedAgainstOurs": sorted(against),
        "failedByReader": {backend: sum(row["state"] == "failed" and row["backend"] == backend
                                        for row in judged["captures"]) for backend in BACKENDS},
        "together": figures,
        "trials": trials,
        "seed": together.SEED,
        "leftOut": each,
        "leftOutChanging": [row["job"] for row in each if row["verdict"] != figures_verdict],
        "emptyPlaces": empty,
        "changedPages": sorted(changed),
        "withoutTheMark": without_mark,
        "voidCaptures": judge.void_captures(judged["captures"], captures),
        "failedCaptures": [{name: row[name] for name in ("job", "page", "backend", "pass", "secondTry")}
                           for row in judged["captures"] if row["state"] == "failed"],
        "unstartedJobs": repeat_comparison.unstarted_jobs(jobs_dir),
        "pages": pages,
        "secondsACapture": seconds_a_capture(held),
        "saving": judged["saving"],
        "changes": changes.changes_by_page(held),
        "clocks": marks,
        "captures": judged["captures"],
    }
    return result, {**detail, "values": texts}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("jobs", "design", "out"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--changed", nargs="+", default=[])
    parser.add_argument("--processes", type=int, default=1)
    parser.add_argument("--detail")
    args = parser.parse_args(argv)
    result, detail = judge_run(args.jobs, read_design(args.design), args.changed, args.processes)
    timed_comparison.write_json(args.out, result)
    if args.detail:
        timed_comparison.write_json(args.detail, detail)
    print("%s (verdict %s %s); %d of %d left out change it; %d empty places; %d void" % (
        result["outcome"], result["verdict"], result["decidedBy"], len(result["leftOutChanging"]), len(result["leftOut"]),
        len(result["emptyPlaces"]), len(result["voidCaptures"])))


if __name__ == "__main__":
    main(sys.argv[1:])
