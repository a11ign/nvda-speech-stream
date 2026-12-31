"""Six held pages judged by A11-966's rule, and how often the two readers give the same transcript (A11-974).

    python3 -I measure/held_pages/judge.py --jobs DIR [--again DIR] [--not-judged PORT ...] \
        --design measure/results/held_pages_design.json \
        --not-held FIRST --not-held AGAIN --not-held-design measure/results/quiet_wait_design.json \
        --out measure/results/held_pages.json [--detail FILE]

--jobs and --again hold the fetched jobs of this run's first and second captures. --not-held holds A11-969's fetched
jobs, its first captures first: the split of the values only ours gave is rebuilt from that first set alone, and the
shares of equal transcripts of pages not held from both. --out holds no page text: a value is named by its number in its
page's field, and --detail, never committed, says what it is.

A void capture is not compared: it is listed and counted. A run whose counted captures of --jobs and --again name
more than one worker code, or include one that names none, is open.
"""

import argparse
import collections
import itertools
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "twenty-pages"))
import together

repeat_comparison = together.repeat_comparison
timed_comparison = together.timed_comparison
BACKENDS = timed_comparison.BACKENDS

PAGES = 6
HELD_MARK = "timersHeld"
PARKED_TYPES = ("intervals", "chains", "frameLoops", "timeouts")
OUTCOMES = ("match", "no match", "open")


def read_counted(folders):
    """Every counted capture of the folders, each with its diagnostics."""
    found = []
    for folder in folders:
        for manifest, job_dir in repeat_comparison.manifests_of(folder):
            for entry in manifest["captures"]:
                capture = repeat_comparison.read_capture(job_dir, manifest, entry)
                if repeat_comparison.state_of(capture) == "counted":
                    diagnostics = timed_comparison.record_of(job_dir, entry).get("diagnostics") or []
                    found.append({**capture, "diagnostics": diagnostics})
    return found


def mark_of(diagnostics, *events):
    return next((mark for event in events for mark in diagnostics if mark.get("event") == event), None)


def transcript_of(capture):
    return repeat_comparison.text_of(capture["parts"].get("transcript"))


def equal_share(pairs):
    pairs = list(pairs)
    equal = sum(left == right for left, right in pairs)
    return {"equal": equal, "pairs": len(pairs), "share": round(equal / len(pairs), 2) if pairs else None}


def transcript_shares(captures):
    """How often two captures of guidepup gave the same transcript, two of ours, and one of each."""
    theirs, ours = ([transcript_of(one) for one in captures if one["backend"] == backend] for backend in BACKENDS)
    return {"captures": {"guidepup": len(theirs), "own": len(ours)},
            "twoOfGuidepup": equal_share(itertools.combinations(theirs, 2)),
            "twoOfOurs": equal_share(itertools.combinations(ours, 2)),
            "oneOfEach": equal_share(itertools.product(theirs, ours))}


def only_ours_by_page(first_dir, passes_by_page):
    """{page: how many values only ours gave}, over the fields that varied, in the captures that count."""
    captures = repeat_comparison.read_jobs(first_dir)
    split = {}
    for page in sorted({one["page"] for one in captures}):
        counted, _ = repeat_comparison.fill_places([one for one in captures if one["page"] == page],
                                                   passes_by_page.get(page, together.PASSES))
        boxes = together.page_boxes(counted, page)
        split[page] = sum(len(together.only_values(boxes, name)[0]) for name in together.varying_fields(boxes))
    return split


def seconds_to_reading(captures):
    """The median time from `documentReady` to the first reading key."""
    found = []
    for one in captures:
        ready = mark_of(one["diagnostics"], "documentReady")
        first_key = mark_of(one["diagnostics"], "readMode", "readBudget")
        if ready and first_key:
            found.append((first_key["atMs"] - ready["atMs"]) / 1000)
    return round(statistics.median(found), 1) if found else None


def read_ended_ms(diagnostics):
    """From the end of the preparation, which holds the page, to the end of the read; None where a mark is missing."""
    held, read = mark_of(diagnostics, "frozenPage"), mark_of(diagnostics, "readThrough")
    return read["atMs"] - held["atMs"] if held and read else None


def capture_hold(capture):
    """One capture's `timersHeld` mark summed over its documents, or None where it has none."""
    mark = mark_of(capture["diagnostics"], HELD_MARK)
    if not mark or not mark.get("documents"):
        return None
    documents = mark["documents"]
    # Only the first prepared document's times can be set against the read: a later one is held at a later moment.
    first = next((one for one in documents if one["wait"] != "notWaited"), None)
    read_ended = read_ended_ms(capture["diagnostics"])
    changes = []
    for document in documents:
        for change in document["changes"]["unprompted"]["first"]:
            before_read = change["msAfterHold"] <= read_ended if document is first and read_ended is not None else None
            changes.append({**change, "beforeReadEnded": before_read})
    return {
        "parked": {name: sum(one["parked"][name] for one in documents) for name in PARKED_TYPES},
        "waits": [one["wait"] for one in documents],
        "unprompted": sum(one["changes"]["unprompted"]["count"] for one in documents),
        "changes": changes,
        "notHeldTargets": mark.get("workers", 0) + mark.get("outOfProcessFrames", 0),
    }


def held_of(captures):
    """What the hold did on one page, over its counted captures. A capture counts as held only by its mark."""
    holds = [capture_hold(one) for one in captures]
    marked = [one for one in holds if one]
    changes = [change for one in marked for change in one["changes"]]
    return {
        "captures": len(captures),
        "withoutTheMark": len(captures) - len(marked),
        "parked": {name: [min(values), max(values)] if values else None
                   for name, values in ((name, [one["parked"][name] for one in marked]) for name in PARKED_TYPES)},
        "waits": dict(collections.Counter(wait for one in marked for wait in one["waits"])),
        "notHeldTargets": max((one["notHeldTargets"] for one in marked), default=0),
        "unprompted": {
            "captures": sum(one["unprompted"] > 0 for one in marked),
            "changes": sum(one["unprompted"] for one in marked),
            "textBeforeReadEnded": sum(bool(one["text"] and one["beforeReadEnded"]) for one in changes),
            "listed": changes,
        },
    }


def holding(captures, backend, name, value):
    same = [one for one in captures if one["backend"] == backend]
    return "%d of %d" % (sum(value in repeat_comparison.values_of([one], name) for one in same), len(same))


def page_differences(fields, detail, captures):
    """(rows naming each value by number, {number: its text}) for the fields that failed one page in one set."""
    rows, texts = [], {}
    for name, row in sorted(fields.items()):
        if not row["decidedBy"]:
            continue
        values = []
        for part in ("new", "missing"):
            for value in detail[name][part]:
                number = len(texts) + 1
                texts[number] = {"field": name, "value": value}
                values.append({"value": number, "reason": part,
                               **{backend: holding(captures, backend, name, value) for backend in BACKENDS}})
        rows.append({"field": name, "decidedBy": row["decidedBy"], "p": row["p"], "values": values})
    return rows, texts


def empty_places(rows, passes_by_page):
    """Every (page, backend, pass) the design asked for and no capture filled."""
    filled = {(row["page"], row["backend"], row["pass"]) for row in rows if row["state"] == "counted"}
    return [{"page": page, "backend": backend, "pass": number}
            for page, passes in sorted(passes_by_page.items()) for backend in BACKENDS
            for number in range(1, passes + 1) if (page, backend, number) not in filled]


def void_captures(rows, captures):
    """Every void capture with its place. `voidReasons` are the worker's, and empty where NVDA was not started fresh."""
    reasons = {(one["job"], one["page"]): one["holdVoidReasons"] or [] for one in captures}
    return [{**{name: row[name] for name in ("job", "page", "backend", "pass", "secondTry")},
             "voidReasons": reasons[(row["job"], row["page"])]} for row in rows if row["state"] == "void"]


def worker_codes(captures):
    """The distinct worker codes of the captures, None among them where one records none."""
    return sorted({one["workerCode"] for one in captures}, key=str)


def outcome_of(result, without_mark):
    """The three outcomes of the design: a place left empty, a capture that was not held, or captures that cannot be
    shown to come from one worker version, leave it open."""
    codes = result["workerCodes"]
    if "emptyPlace" in result["decidedBy"] or without_mark or len(codes) > 1 or None in codes:
        return "open"
    return result["verdict"]


def judge(args, trials=together.TRIALS):
    passes = together.design_passes(args.design)
    result, detail = together.compare(args.jobs, args.again, args.not_judged, pages=PAGES, trials=trials, passes_by_page=passes)
    held = read_counted([args.jobs] + ([args.again] if args.again else []))
    not_held = read_counted(args.not_held)
    split = only_ours_by_page(args.not_held[0], together.design_passes(args.not_held_design))
    pages, texts = {}, {}
    for page in sorted(passes):
        mine = [one for one in held if one["page"] == page]
        theirs = [one for one in not_held if one["page"] == page]
        figures = result["pages"].get(page)
        differences, texts[page] = page_differences(figures["fields"], detail["first"]["fields"][page], mine) if figures else ([], {})
        pages[page] = {
            **(figures or {"result": "no match", "incomplete": True}),
            "held": held_of(mine),
            "transcripts": {"held": transcript_shares(mine), "notHeld": transcript_shares(theirs)},
            "secondsToReading": {backend: seconds_to_reading([one for one in mine if one["backend"] == backend])
                                 for backend in BACKENDS},
            "differences": differences,
        }
    without_mark = sum(page["held"]["withoutTheMark"] for page in pages.values())
    rows = result["captures"] + [row for page in pages.values() for row in (page.get("again") or {}).get("captures", [])]
    result["voidCaptures"] = void_captures(rows, [one for folder in (args.jobs, args.again) if folder
                                                  for one in repeat_comparison.read_jobs(folder)])
    result["pages"] = pages
    result["workerCodes"] = worker_codes(held)
    result["outcome"] = outcome_of(result, without_mark)
    result["emptyPlaces"] = empty_places(result["captures"], passes)
    result["emptyPlaceAlone"] = result["decidedBy"] == ["emptyPlace"]
    result["onlyOursNotHeldFirstSet"] = {"byPage": split, "total": sum(split.values())}
    return result, {**detail, "values": texts}


def summary_of(result):
    """The first line `main` prints."""
    return "%s (%s %s); %d empty places; %d void; worker codes %s" % (
        result["outcome"], result["verdict"], result["decidedBy"], len(result["emptyPlaces"]),
        len(result["voidCaptures"]), result["workerCodes"])


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("jobs", "design", "not-held-design", "out"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--not-held", action="append", required=True)
    parser.add_argument("--again")
    parser.add_argument("--not-judged", nargs="+", default=[])
    parser.add_argument("--detail")
    args = parser.parse_args(argv)
    result, detail = judge(args)
    timed_comparison.write_json(args.out, result)
    if args.detail:
        timed_comparison.write_json(args.detail, detail)
    print(summary_of(result))
    for page, found in result["pages"].items():
        print(page, found["result"], found["held"]["unprompted"]["changes"],
              {when: {name: row["share"] for name, row in shares.items() if name != "captures"}
               for when, shares in found["transcripts"].items()})


if __name__ == "__main__":
    main(sys.argv[1:])
