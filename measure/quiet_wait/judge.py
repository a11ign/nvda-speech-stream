"""The twelve pages judged by A11-966's rule, what the wait cost, and whether each difference went (A11-969).

    python3 -I measure/quiet_wait/judge.py --jobs DIR [--again DIR] [--not-judged PORT ...] \\
        --design measure/results/quiet_wait_design.json --causes measure/twenty_pages/causes.json \\
        --before-detail OLD_DETAIL --before-jobs OLD_FIRST --before-jobs OLD_AGAIN \\
        --out measure/results/quiet_wait.json [--detail FILE]

--jobs and --again hold the fetched jobs of this run's first and second captures; --before-detail and --before-jobs are
what together.py wrote and judged in A11-966, which are not committed. --out holds no page text: a value is named by its
number in its page's field, and --detail, never committed, says what it is.
"""

import argparse
import collections
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "twenty_pages"))
import together

repeat_comparison = together.repeat_comparison
timed_comparison = together.timed_comparison

PAGES = 12
# The causes that are ours or our pace's; (c) is the page or guidepup varying.
OURS = ("a", "b")
SIDES = (("own", "new"), ("guidepup", "missing"))
WAIT_MARK, WALK_MARK = "bufferQuiet", "pressWalk"


def mark_of(diagnostics, event):
    return next((mark for mark in diagnostics if mark.get("event") == event), None)


def diagnostics_by_page(jobs_dir):
    """{page: [the diagnostics of each counted capture of ours]}."""
    found = collections.defaultdict(list)
    for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir):
        for entry in manifest["captures"]:
            capture = repeat_comparison.read_capture(job_dir, manifest, entry)
            if capture["backend"] == "own" and repeat_comparison.state_of(capture) == "counted":
                found[capture["page"]].append(timed_comparison.record_of(job_dir, entry).get("diagnostics") or [])
    return found


def wait_cost(captures):
    """What the wait and the rests cost one page, over our counted captures of it (their diagnostics)."""
    waits = [mark for mark in (mark_of(one, WAIT_MARK) for one in captures) if mark]
    rests = [(mark_of(one, WALK_MARK) or {}).get("rests") or {} for one in captures]
    return {
        "captures": len(captures),
        "withoutAWaitMark": len(captures) - len(waits),
        "meanWaitSeconds": round(statistics.mean(one["waitedMs"] for one in waits) / 1000, 2) if waits else None,
        "endedQuiet": sum(one["endedBy"] == "quiet" for one in waits),
        "endedAtCeiling": sum(one["endedBy"] == "ceiling" for one in waits),
        "rests": sum(one.get("count", 0) for one in rests),
        "restSeconds": round(sum(one.get("ms", 0) for one in rests) / 1000, 2),
        "restsUnread": sum(one.get("unread", 0) for one in rests),
    }


def ours_fields(causes, page):
    return sorted(name for name, found in causes.get(page, {}).items() if found["cause"] in OURS)


def fields_of(detail, page):
    """A page's fields in the first captures and in the second, of what together.py wrote."""
    return (detail["first"]["fields"].get(page) or {}, ((detail["again"].get(page) or {}).get("fields")) or {})


def reasons(detail, page, name):
    """{(reason, value or None)} for which one field failed the page, in either set."""
    found = set()
    for fields in fields_of(detail, page):
        row = fields.get(name)
        if not row:
            continue
        found |= {(part, value) for _, part in SIDES for value in row[part]}
        if "moreDifferent" in row["decidedBy"]:
            found.add(("moreDifferent", None))
    return found


def holding(captures, backend, name, value):
    """How many of one backend's captures held `value` in that field."""
    return sum(value in repeat_comparison.values_of([one], name) for one in captures if one["backend"] == backend)


def side_by_side(name, deciding, before, now):
    """The old and new counts of each value that decided the field, before or now. `before` and `now` are captures."""
    rows = []
    values = sorted({(part, value) for part, value in deciding if value is not None})
    for number, (part, value) in enumerate(values, 1):
        row = {"field": name, "reason": part, "value": number}
        for label, captures in (("before", before), ("now", now)):
            row[label] = {backend: "%d of %d" % (holding(captures, backend, name, value),
                                                  sum(one["backend"] == backend for one in captures))
                          for backend in timed_comparison.BACKENDS}
        rows.append((row, value))
    return rows


def what_became(figures, came_back):
    """went, came back or not shown, for a page A11-966 found no match on."""
    if figures is None or figures["incomplete"] or (figures["again"] or {}).get("incomplete"):
        return "not shown"
    if came_back:
        return "came back"
    if figures["result"] == "no match" and not figures["again"]:
        return "not shown"
    return "went"


def outcomes(result, detail, before_detail, causes, before, now):
    """({page: what became of its difference}, {page: {value's number: its text}}). `before` and `now` map page to captures."""
    found, texts = {}, {}
    for page in sorted(result["pages"]):
        names = ours_fields(causes, page)
        if not names:
            continue
        came_back, rows = [], []
        for name in names:
            old, new = reasons(before_detail, page, name), reasons(detail, page, name)
            came_back += [{"field": name, "reason": part} for part, _ in sorted(old & new, key=str)]
            for row, value in side_by_side(name, old, before.get(page, []), now.get(page, [])):
                rows.append(row)
                texts.setdefault(page, {})["%s %s %d" % (name, row["reason"], row["value"])] = value
        figures = None if page in result["notJudged"] else result["pages"][page]
        unique = [dict(one) for one in sorted({tuple(sorted(row.items())) for row in came_back})]
        found[page] = {"difference": what_became(figures, unique), "fields": names, "cameBack": unique, "counts": rows}
    return found, texts


def counted_by_page(folders):
    found = collections.defaultdict(list)
    for folder in folders:
        for capture in repeat_comparison.read_jobs(folder):
            if repeat_comparison.state_of(capture) == "counted":
                found[capture["page"]].append(capture)
    return found


def merged(mappings):
    found = collections.defaultdict(list)
    for mapping in mappings:
        for key, value in mapping.items():
            found[key] += value
    return found


def judge(args, causes, before_detail, trials=together.TRIALS):
    passes = together.design_passes(args.design)
    result, detail = together.compare(args.jobs, args.again, args.not_judged, pages=PAGES, trials=trials, passes_by_page=passes)
    folders = [args.jobs] + ([args.again] if args.again else [])
    ours = merged(diagnostics_by_page(folder) for folder in folders)
    result["waitCost"] = {page: wait_cost(ours.get(page, [])) for page in sorted(result["pages"])}
    result["differences"], texts = outcomes(result, detail, before_detail, causes,
                                            counted_by_page(args.before_jobs), counted_by_page(folders))
    return result, {**detail, "values": texts}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("jobs", "design", "causes", "before-detail", "out"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--before-jobs", action="append", required=True)
    parser.add_argument("--again")
    parser.add_argument("--not-judged", nargs="+", default=[])
    parser.add_argument("--detail")
    args = parser.parse_args(argv)
    with open(args.causes, encoding="utf-8") as handle:
        causes = json.load(handle)
    with open(args.before_detail, encoding="utf-8") as handle:
        before_detail = json.load(handle)
    result, detail = judge(args, causes, before_detail)
    timed_comparison.write_json(args.out, result)
    if args.detail:
        timed_comparison.write_json(args.detail, detail)
    print("%s %s; again: %s at %d a side; saving %s" % (
        result["verdict"], result["decidedBy"], result["toCaptureAgain"]["pages"],
        result["toCaptureAgain"]["capturesOfEachBackend"], result["saving"]["overall"]))
    for page, found in result["differences"].items():
        print(page, found["difference"], found["cameBack"])


if __name__ == "__main__":
    main(sys.argv[1:])
