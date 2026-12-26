"""Does our NVDA differ from guidepup's more often than guidepup differs from itself (A11-944, the fifth comparison)?

    python3 -I measure/repeat_comparison.py --jobs DIR --earlier DIR [DIR] --pages 4 --boxes 2 --passes 4 --out FILE [--detail FILE]

--jobs holds this run's fetched fleet jobs, one capture each (`fleet job fetch <id> --to DIR`), second tries among them.
--earlier holds the jobs of the third and fourth comparisons. --out holds no page text and no address. --detail holds
page text: it stays on the machine and is never committed. The rule below was fixed before any capture was made.

WHICH CAPTURES COUNT
  A capture is void unless every successful `nvdaStart` mark says `reused: false` and there is one: NVDA was started fresh.
  A capture whose `timersHeld` mark says `void: true` is void too (A11-986): the worker says its held page did not come to
  rest. A capture without the mark, or whose mark has no such field, is not void for it.
  A void capture, or one that failed, gets one second try on the same box, whichever backend made it. A second try that is
  void or failed leaves the place empty. Captures of one page, box and backend are taken in order of submission: the first
  --passes of them are the passes, and each later one is the second try of the next place that needs one. A bare or empty
  page is neither void nor failed for this purpose: it counts as it is. If the worker ends such a capture with an error,
  it stays a failed place with no second try. More captures than passes plus second tries are refused.

TERMS
  A field is one compared part, as timed_comparison.py names it. Two captures differ in a field when its whole cleaned
  value is not equal, order and repeats included. A value is the field's content, or each item where it is a list.

MATCH, when all of these hold for every page and field:
  1. Nothing new. Every value ours gave was also given by guidepup on that page, in this run or in the third or fourth
     comparison. Earlier captures that are void do not count, and an earlier run never licenses an empty value (null or
     ""): an empty page is not excused, and worker 0.30.9 recorded "" for headings guidepup had heard.
  2. Nothing missing. Every value guidepup gave in this run, other than null and "", was given by ours at least once on
     that page in this run, whatever the count.
  3. No more different than guidepup from itself. The statistic is the share of ours-against-guidepup pairs that differ,
     minus the share of guidepup-against-guidepup pairs that differ. Pairs are on the same box, and both boxes of the page
     are pooled. The permutation test swaps backend labels within each box and lists every relabelling (70 x 70 = 4900
     with four passes). p is the share of relabellings whose statistic is at least the observed one. p <= 0.05 is no match.

NO MATCH otherwise, and also when any place is empty; the result then says `incomplete` too. No other reason excuses a
difference. 5% applies to each field, with no correction for the number of fields.
"""

import argparse
import collections
import glob
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timed_comparison
from timed_comparison import BACKENDS, items_of

# The marks that carry a reload's record; `keyboardReturn` carries it as `reload` (the worker's walk-start-reload.ts).
RELOAD_MARKS = ("walkStartReload", "pressStartReload", "sweepStartReload", "afterPressReload", "keyboardReturn")
# p at or below 1 in this many is no match: the ticket's 5%.
LEVEL_ONE_IN = 20


def nvda_started_fresh(diagnostics):
    starts = [mark for mark in diagnostics if mark.get("event") == "nvdaStart" and mark.get("ok")]
    return bool(starts) and all(mark.get("reused") is False for mark in starts)


def hold_void_reasons(diagnostics):
    """The reasons of every `timersHeld` mark that says the capture is void, or None where none does."""
    voided = [mark for mark in diagnostics if mark.get("event") == "timersHeld" and mark.get("void") is True]
    return [reason for mark in voided for reason in mark.get("voidReasons") or []] if voided else None


def met_empty_page(diagnostics):
    """A reload that stayed empty (A11-943), or a route-change probe that read the page and found no link."""
    stayed_empty = any((mark.get("reload") or mark).get("stayedEmpty") for mark in diagnostics if mark.get("event") in RELOAD_MARKS)
    return stayed_empty or timed_comparison.met_bare_page({"firstLinks": timed_comparison.first_links(diagnostics)})


def read_capture(job_dir, manifest, entry):
    record = timed_comparison.record_of(job_dir, entry)
    backend = manifest["body"].get("screenReaderBackend") or (record.get("environment") or {}).get("screenReaderBackend")
    diagnostics = record.get("diagnostics") or []
    # A capture that never started names no box, and its job names one.
    box = entry.get("box") or manifest["boxes"][0]["name"]
    return {
        **timed_comparison.one_capture(job_dir, {**entry, "box": box}, backend),
        "job": manifest["job"], "page": timed_comparison.page_of(entry["page"]), "box": box, "backend": backend,
        "fresh": nvda_started_fresh(diagnostics), "emptyPage": met_empty_page(diagnostics),
        "holdVoidReasons": hold_void_reasons(diagnostics),
        "workerCode": (record.get("environment") or {}).get("workerCode"),
    }


def manifests_of(jobs_dir):
    """[(manifest, job folder)] of the fetched jobs in `jobs_dir`, in order of submission."""
    found = []
    for path in glob.glob(os.path.join(jobs_dir, "*", "manifest.json")):
        with open(path, encoding="utf-8") as handle:
            found.append((json.load(handle), os.path.dirname(path)))
    if not found:
        raise ValueError("no job in %s" % jobs_dir)
    return sorted(found, key=lambda one: (one[0]["submittedAt"], one[1]))


def read_jobs(jobs_dir):
    """Every capture of the fetched jobs in `jobs_dir`, in order of submission."""
    return [read_capture(job_dir, manifest, entry) for manifest, job_dir in manifests_of(jobs_dir) for entry in manifest["captures"]]


def unstarted_jobs(jobs_dir):
    """The jobs that ended before any capture: they name no box, so they take no place."""
    return [{"job": manifest["job"], "backend": manifest["body"].get("screenReaderBackend"),
             "pages": [timed_comparison.page_of(page) for page in manifest["pages"]]}
            for manifest, _ in manifests_of(jobs_dir) if not manifest["captures"]]


def state_of(capture):
    if not capture["finished"]:
        return "failed"
    return "counted" if capture["fresh"] and capture["holdVoidReasons"] is None else "void"


def may_try_again(capture):
    state = state_of(capture)
    if capture.get("noSecondTry"):
        return False
    return state == "void" or (state == "failed" and not capture["emptyPage"])


def fill_places(captures, passes):
    """({(page, box, backend, pass): counted capture}, every capture with its place and state)."""
    grouped = collections.defaultdict(list)
    for capture in captures:
        grouped[(capture["page"], capture["box"], capture["backend"])].append(capture)
    counted, rows = {}, []
    for key, same in sorted(grouped.items()):
        first, later = same[:passes], same[passes:]
        again = [number for number, one in enumerate(first, 1) if may_try_again(one)]
        if len(later) > len(again):
            raise ValueError("%d captures of %s on %s with %s; keep %d" % (len(same), *key, passes + len(again)))
        tries = [(number, one, False) for number, one in enumerate(first, 1)]
        tries += [(number, one, True) for number, one in zip(again, later)]
        for number, one, second in tries:
            rows.append({**one, "pass": number, "secondTry": second, "state": state_of(one)})
            if state_of(one) == "counted":
                counted[(*key, number)] = one
    return counted, rows


def text_of(value):
    return json.dumps(value, sort_keys=True)


def values_of(captures, name):
    """The values the captures gave in one field, as text."""
    return {text_of(item) for one in captures for item in items_of(one["parts"].get(name))}


EMPTY_VALUES = {text_of(None), text_of("")}


def differing(pairs):
    pairs = list(pairs)
    return sum(left != right for left, right in pairs), len(pairs)


def pair_counts(boxes):
    """((guidepup-own pairs that differ, all), (guidepup-guidepup pairs that differ, all)) over [(theirs, ours)], a box each."""
    ours_against = differing(pair for theirs, ours in boxes for pair in itertools.product(theirs, ours))
    theirs_against = differing(pair for theirs, _ in boxes for pair in itertools.combinations(theirs, 2))
    return ours_against, theirs_against


def relabellings(theirs, ours):
    """Every way to call len(theirs) of one box's captures guidepup's."""
    both = theirs + ours
    for chosen in itertools.combinations(range(len(both)), len(theirs)):
        yield ([both[index] for index in chosen], [value for index, value in enumerate(both) if index not in chosen])


def permutation_test(boxes):
    """(relabellings at least as far apart as observed, all relabellings), or None where a kind of pair is missing."""
    (_, ours_total), (_, theirs_total) = pair_counts(boxes)
    if not ours_total or not theirs_total:
        return None

    def statistic(labelled):
        # The difference of the two shares, times both totals, so that it stays a whole number.
        (ours_differ, _), (theirs_differ, _) = pair_counts(labelled)
        return ours_differ * theirs_total - theirs_differ * ours_total

    observed = statistic(boxes)
    every = [statistic(labelled) >= observed for labelled in itertools.product(*(list(relabellings(*box)) for box in boxes))]
    return sum(every), len(every)


def beyond_chance(test):
    """Part 3 of the rule, on what permutation_test answered."""
    return bool(test) and test[0] * LEVEL_ONE_IN <= test[1]


def judge_field(name, boxes, earlier):
    """One field of one page. `boxes` is [(guidepup's counted captures, ours)]; `earlier` guidepup's counted captures of the page."""
    theirs = [one for box in boxes for one in box[0]]
    ours = [one for box in boxes for one in box[1]]
    new = values_of(ours, name) - values_of(theirs, name) - (values_of(earlier, name) - EMPTY_VALUES)
    missing = values_of(theirs, name) - values_of(ours, name) - EMPTY_VALUES
    texts = [tuple([text_of(one["parts"].get(name)) for one in side] for side in box) for box in boxes]
    (ours_differ, ours_total), (theirs_differ, theirs_total) = pair_counts(texts)
    test = permutation_test(texts)
    broken = {"new": bool(new), "missing": bool(missing), "moreDifferent": beyond_chance(test)}
    decided = [part for part, is_broken in broken.items() if is_broken]
    row = {"guidepupPairs": [theirs_differ, theirs_total], "ownPairs": [ours_differ, ours_total],
           "p": round(test[0] / test[1], 4) if test else None, "new": len(new), "missing": len(missing),
           "decidedBy": decided, "result": "no match" if decided else "match"}
    return row, {"new": sorted(new), "missing": sorted(missing), "boxes": texts}


def judge_page(page, counted, earlier, boxes_asked, passes):
    """({fields that varied, ...}, detail) for one page. One with an empty place is no match, whatever its fields."""
    boxes = sorted({box for one, box, _, _ in counted if one == page})
    sides = [tuple([capture for key, capture in sorted(counted.items()) if key[:3] == (page, box, backend)]
                   for backend in BACKENDS) for box in boxes]
    captures = [one for box in sides for side in box for one in side]
    licensed = [one for one in earlier if one["page"] == page]
    fields, detail, alike = {}, {}, 0
    for name in sorted({name for one in captures for name in one["parts"]}):
        if len({text_of(one["parts"].get(name)) for one in captures}) == 1:
            alike += 1
        else:
            fields[name], detail[name] = judge_field(name, sides, licensed)
    incomplete = len(boxes) != boxes_asked or len(captures) != boxes_asked * passes * len(BACKENDS)
    failed = incomplete or any(row["result"] == "no match" for row in fields.values())
    figures = {"boxes": boxes, "fieldsAlike": alike, "fields": fields, "incomplete": incomplete,
               "result": "no match" if failed else "match"}
    return figures, detail


def capture_row(row):
    """What --out says of one capture: no page text, so not the parts and not the failure's words."""
    kept = ("job", "page", "box", "backend", "pass", "secondTry", "state", "emptyPage", "workerCode", "seconds", "incomplete")
    return {**{name: row[name] for name in kept}, "nvdaFresh": row["fresh"]}


def report(captures, earlier, pages, boxes, passes):
    """(figures, detail). `earlier` are the captures of the earlier comparisons."""
    counted, rows = fill_places(captures, passes)
    licensed = [one for one in earlier if one["backend"] == "guidepup" and state_of(one) == "counted"]
    judged = {page: judge_page(page, counted, licensed, boxes, passes) for page in sorted({row["page"] for row in rows})}
    complete = len(judged) == pages and not any(figures["incomplete"] for figures, _ in judged.values())
    matches = complete and all(figures["result"] == "match" for figures, _ in judged.values())
    pairs = timed_comparison.pairs_of(counted)
    result = {
        "verdict": "match" if matches else "no match",
        "incomplete": not complete,
        "design": {"pages": pages, "boxes": boxes, "passes": passes},
        "pages": {page: figures for page, (figures, _) in judged.items()},
        "captures": [capture_row(row) for row in rows],
        "emptyPages": {name: sum(row["emptyPage"] for row in rows if row["backend"] == name) for name in BACKENDS},
        "cutShortOnlyOwn": timed_comparison.cut_short_only_own(pairs),
        "saving": timed_comparison.savings(pairs),
    }
    detail = {"fields": {page: fields for page, (_, fields) in judged.items()},
              "failures": {row["job"]: row["failure"] for row in rows if row["failure"]}}
    return result, detail


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--earlier", required=True, nargs="+", help="jobs of the third and fourth comparisons")
    parser.add_argument("--pages", type=int, required=True, help="pages the run was to compare")
    parser.add_argument("--boxes", type=int, required=True, help="boxes each page was to be compared on")
    parser.add_argument("--passes", type=int, required=True, help="captures of each page, box and backend")
    parser.add_argument("--out", required=True)
    parser.add_argument("--detail")
    args = parser.parse_args(argv)
    earlier = [capture for folder in args.earlier for capture in read_jobs(folder)]
    result, detail = report(read_jobs(args.jobs), earlier, args.pages, args.boxes, args.passes)
    result["unstartedJobs"] = unstarted_jobs(args.jobs)
    timed_comparison.write_json(args.out, result)
    if args.detail:
        timed_comparison.write_json(args.detail, detail)
    failing = sum(row["result"] == "no match" for page in result["pages"].values() for row in page["fields"].values())
    print("%s%s; %d fields no match; saving %s" % (
        result["verdict"], " (incomplete)" if result["incomplete"] else "", failing, result["saving"]["overall"]))


if __name__ == "__main__":
    main(sys.argv[1:])
