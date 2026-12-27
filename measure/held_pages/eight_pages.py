"""Eight of the 40 pages again with our NVDA on worker 0.30.25 (A11-1033), against guidepup's captures of A11-1005.

    python3 -I measure/held_pages/eight_pages.py design --design JUDGE_DESIGN --jobs-tsv FILE --out FILE
    python3 -I measure/held_pages/eight_pages.py join --design FILE --from DIR [DIR] --ours ID [ID ...] --out DIR
    python3 -I measure/held_pages/eight_pages.py answers --design FILE --jobs DIR --judge FILE --out FILE [--detail FILE]

No statistic of its own: the verdict is own_clock.py's, on a `join`ed folder. The judge compares two readers only within one
box, and guidepup's captures were made on other boxes, so `join` writes copies of the manifests that name one box, keeping
the real one as `capturedOn`. `answers` --out holds no page text; --detail does and is never committed.
"""

import argparse
import collections
import json
import os
import re
import shutil
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forty_pages

repeat_comparison = forty_pages.repeat_comparison
timed_comparison = forty_pages.timed_comparison
BACKENDS = forty_pages.BACKENDS

WORKER = "0.30.25"
PASSES = 2
JOINED = "joined"
# The pages in the order each box captures them.
BOXES = {"a11y-worker-14": (18128, 18129, 18122, 18157), "a11y-worker-16": (18176, 18114, 18123, 18158)}
# A11-1012's five pages, and the saving its second line asks for.
ROUTE_CHANGE_PAGES = (18114, 18122, 18123, 18157, 18176)
SAVING_ABOVE = 0.35
ANNOUNCED = "interaction.routeChange.announced"
SUGGESTION_COUNT = re.compile(r"\b\d+ suggestions? available\b")
# The pages A11-1013 names a value for.
NAMED_PAGES = (18128, 18129, 18158)


def design(judge_design, jobs_tsv):
    """The design from A11-1005's judge design and its job list. A page's row names our box; the judge sees `joined`."""
    ports = {port: box for box, asked in BOXES.items() for port in asked}
    known = {row["port"]: row for row in judge_design["pages"]}
    theirs = collections.defaultdict(list)
    for line in jobs_tsv:
        job, _, backend, port = line.split("\t")[:4]
        if backend == "guidepup" and int(port) in ports:
            theirs[int(port)].append(job)
    pages = [{**{name: known[port][name] for name in ("port", "kind", "served", "url")}, "passes": PASSES,
              "boxes": [JOINED], "ourBox": box, "guidepupJobs": theirs[port]}
             for box, asked in BOXES.items() for port in asked]
    return {"ticket": "A11-1033", "worker": WORKER, "comparedBuild": judge_design["comparedBuild"],
            "guidepup": judge_design["guidepup"], "body": judge_design["body"], "pages": pages}


def job_folders(sources):
    """{job id: (manifest, folder)} over the folders of fetched jobs."""
    return {manifest["job"]: (manifest, folder) for source in sources
            for manifest, folder in repeat_comparison.manifests_of(source)}


def joined_manifest(manifest):
    """The manifest with one box for every capture, and the real one kept beside it."""
    captures = [{**one, "box": JOINED, "capturedOn": one.get("box") or manifest["boxes"][0]["name"]}
                for one in manifest["captures"]]
    boxes = [{**one, "name": JOINED, "capturedOn": one["name"]} for one in manifest["boxes"]]
    return {**manifest, "captures": captures, "boxes": boxes}


def refusal_of_ours(chosen, design_file):
    """Why captures of ours are not the design's: another release or body, or a page spread over two boxes."""
    asked = {**design_file["body"], "screenReaderBackend": "own"}
    boxes = collections.defaultdict(set)
    for manifest in chosen:
        if manifest["body"].get("screenReaderBackend") != "own":
            continue
        if (manifest.get("trial") or {}).get("version") != design_file["worker"]:
            return "%s was not captured on worker %s" % (manifest["job"], design_file["worker"])
        if manifest["body"] != asked:
            return "%s did not send the design's body" % manifest["job"]
        for entry in manifest["captures"]:
            boxes[timed_comparison.page_of(entry["page"])].add(entry.get("box") or manifest["boxes"][0]["name"])
    spread = sorted(page for page, found in boxes.items() if len(found) > 1)
    return "pages of ours on more than one box: %s" % spread if spread else None


def refusal(chosen, design_file):
    """Why these manifests may not be joined, or None."""
    pages = {timed_comparison.page_of(row["url"]): row for row in design_file["pages"]}
    named = {job for row in design_file["pages"] for job in row["guidepupJobs"]}
    places = collections.Counter()
    for manifest in chosen:
        backend = manifest["body"].get("screenReaderBackend")
        if backend != "own" and manifest["job"] not in named:
            return "%s is not one of the design's guidepup jobs" % manifest["job"]
        for url in manifest["pages"]:
            page = timed_comparison.page_of(url)
            if page not in pages:
                return "%s captured %s, which the design does not name" % (manifest["job"], page)
        for entry in manifest["captures"]:
            places[(timed_comparison.page_of(entry["page"]), backend)] += 1
    # Each place takes one capture and at most one second try.
    over = sorted(key for key, count in places.items() if count > 2 * pages[key[0]]["passes"])
    if over:
        return "more captures than the places and their second tries: %s" % over
    return refusal_of_ours(chosen, design_file)


def join(design_file, sources, ours, out):
    if os.path.isdir(out) and os.listdir(out):
        raise ValueError("%s is not empty" % out)
    found = job_folders(sources)
    wanted = [job for row in design_file["pages"] for job in row["guidepupJobs"]] + list(ours)
    missing = sorted(set(wanted) - set(found))
    if missing or len(set(wanted)) != len(wanted):
        raise ValueError("jobs not fetched or named twice: %s" % (missing or wanted))
    reason = refusal([found[job][0] for job in wanted], design_file)
    if reason:
        raise ValueError(reason)
    for job in wanted:
        manifest, folder = found[job]
        target = os.path.join(out, job)
        shutil.copytree(folder, target)
        timed_comparison.write_json(os.path.join(target, "manifest.json"), joined_manifest(manifest))


def announced_of(theirs, ours):
    """`same` when every value ours gave is one guidepup gave on the page. A skipped probe gives no value (None)."""
    if all(value is None for value in theirs):
        return "guidepup gave none"
    if not ours:
        return "no capture of ours"
    given = [value for value in ours if value is not None]
    if not given:
        return "ours gave none"
    return "same" if all(value in theirs for value in given) else "differs"


def named_value(port, capture, record):
    """Whether one capture holds the value A11-1013 names for the page."""
    if port == 18128:
        names = ((record.get("interaction") or {}).get("focusReveal") or {}).get("revealedNames") or []
        return any(SUGGESTION_COUNT.search(name) for name in names)
    if port == 18129:
        return any("content info landmark" in str(link) for link in capture["parts"].get("structure.links") or [])
    return any("clickable" in str(line) for line in (capture["parts"].get("transcript") or [])[:1])


def reloaded(record):
    """The page was reloaded under NVDA: a mark of the capture says `documentReplaced`."""
    return any(mark.get("documentReplaced") for mark in record.get("diagnostics") or [])


def seconds_of(rows, ports_by_page, ports):
    """Both readers' median seconds, their totals over the pairs both finished, and what ours saved."""
    counted = [row for row in rows if row["state"] == "counted" and ports_by_page[row["page"]] in ports]
    medians = {backend: [row["seconds"] for row in counted if row["backend"] == backend] for backend in BACKENDS}
    medians = {backend: round(statistics.median(found), 1) if found else None for backend, found in medians.items()}
    pairs = forty_pages.saved_by_kind(counted, {page: "all" for page in ports_by_page}).get("all") or {"saved": None}
    saved_by_median = None
    if medians["guidepup"] and medians["own"] is not None:
        saved_by_median = round(1 - medians["own"] / medians["guidepup"], 4)
    return {"median": medians, "savedByMedian": saved_by_median, "pairTotals": pairs}


def captures_of(jobs_dir, judged):
    """{(page, backend): [(capture, its record)]} of the captures the judge counted."""
    counted = {row["job"] for row in judged["captures"] if row["state"] == "counted"}
    found = collections.defaultdict(list)
    for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir):
        for entry in manifest["captures"]:
            if manifest["job"] in counted:
                capture = repeat_comparison.read_capture(job_dir, manifest, entry)
                found[(capture["page"], capture["backend"])].append((capture, timed_comparison.record_of(job_dir, entry)))
    return found


def answers(design_file, jobs_dir, judged):
    """(the answers, with no page text; the detail, with it)."""
    captures = captures_of(jobs_dir, judged)
    pages, detail, ports_by_page = {}, {}, {}
    for row in design_file["pages"]:
        port, page = row["port"], timed_comparison.page_of(row["url"])
        ports_by_page[page] = port
        theirs, ours = ([one[0]["parts"].get(ANNOUNCED) for one in captures[(page, backend)]] for backend in BACKENDS)
        differing = [one["value"] for one in judged["pages"].get(page, {}).get("oneSided", []) if one["field"] == ANNOUNCED]
        answer = {"announced": announced_of(theirs, ours), "guidepupOwnDiffer": len(set(map(repr, theirs))) > 1,
                  "valuesThatDiffer": differing, "countedOfOurs": len(ours),
                  "jobs": {backend: [one[0]["job"] for one in captures[(page, backend)]] for backend in BACKENDS}}
        detail[port] = {"announced": {"guidepup": theirs, "own": ours}}
        if port in NAMED_PAGES:
            answer["namedValue"] = {backend: [named_value(port, *one) for one in captures[(page, backend)]]
                                    for backend in BACKENDS}
        if port == 18158:
            answer["reloaded"] = {backend: [reloaded(one[1]) for one in captures[(page, backend)]] for backend in BACKENDS}
        pages[port] = answer
    every = tuple(ports_by_page.values())
    # A line about "each capture of ours" does not hold on a page where one was not counted (failed, hidden, void).
    whole = {port: pages[port]["countedOfOurs"] == PASSES for port in every}
    five = seconds_of(judged["captures"], ports_by_page, ROUTE_CHANGE_PAGES)
    saved = five["pairTotals"]["saved"]
    return {
        "pages": pages,
        "A11-1012#1": {"passes": all(pages[port]["announced"] == "same" and whole[port] for port in ROUTE_CHANGE_PAGES),
                       "pages": {port: pages[port]["announced"] for port in ROUTE_CHANGE_PAGES}},
        "A11-1012#2": {"passes": saved is not None and saved > SAVING_ABOVE, "saved": saved},
        # Every capture of ours of each page: a page with none does not hold it.
        "A11-1013#1": {"passes": all(all(pages[p]["namedValue"]["own"]) and whole[p] for p in NAMED_PAGES),
                       "pages": {p: pages[p]["namedValue"]["own"] for p in NAMED_PAGES}},
        "seconds": {"eightPages": seconds_of(judged["captures"], ports_by_page, every), "A11-1012Pages": five},
    }, detail


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("design")
    for name in ("design", "jobs-tsv", "out"):
        one.add_argument("--" + name, required=True)
    two = commands.add_parser("join")
    for name in ("design", "out"):
        two.add_argument("--" + name, required=True)
    two.add_argument("--from", dest="sources", nargs="+", required=True)
    two.add_argument("--ours", nargs="+", required=True)
    three = commands.add_parser("answers")
    for name in ("design", "jobs", "judge", "out"):
        three.add_argument("--" + name, required=True)
    three.add_argument("--detail")
    args = parser.parse_args(argv)
    if args.command == "design":
        with open(args.jobs_tsv, encoding="utf-8") as handle:
            result = design(forty_pages.read_json(args.design), handle.read().splitlines())
        timed_comparison.write_json(args.out, result)
    elif args.command == "join":
        join(forty_pages.read_json(args.design), args.sources, args.ours, args.out)
    else:
        result, detail = answers(forty_pages.read_json(args.design), args.jobs, forty_pages.read_json(args.judge))
        timed_comparison.write_json(args.out, result)
        if args.detail:
            timed_comparison.write_json(args.detail, detail)


if __name__ == "__main__":
    main(sys.argv[1:])
