"""The 40 pages not compared yet (A11-1005): their design, and what the judge does not say about them.

    python3 -I measure/held_pages/forty_pages.py design --pool frozen-pages.json --serve serve.json \\
        --done measure/results/twenty_pages_design.json --gate DIR --boxes a11y-worker-6 ... --out FILE
    python3 -I measure/held_pages/forty_pages.py judge-design --design FILE --serve serve.json --out FILE
    python3 -I measure/held_pages/forty_pages.py readers --design FILE --jobs DIR [DIR ...] \\
        --judge measure/results/held_pages_forty.json --out FILE

`judge-design` writes what the judge and `readers` read as --design. No command has a statistic of its own: the verdict is
own_clock.py's, as merged. `readers` takes the judge's folder first and then any folder of captures kept from the judge (a
dropped box's), which are counted against their reader and judged nowhere. Its --out holds no page text: a value is the
judge's number for it.
"""

import argparse
import collections
import datetime
import json
import os
import statistics
import sys
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import own_clock

judge = own_clock.judge
together = own_clock.together
repeat_comparison = own_clock.repeat_comparison
timed_comparison = own_clock.timed_comparison
BACKENDS = own_clock.BACKENDS

# A11-933's own four: compared before the pool of 60 was drawn.
FIRST_FOUR = (18117, 18135, 18174, 18182)
PASSES = 2
ORDER = ("guidepup", "own", "own", "guidepup")
# A palindrome read backwards is itself: the reverse starts with the other reader.
REVERSED = ("own", "guidepup", "guidepup", "own")
# The median ratio of a pair of captures at 50 steps to the gate's time for the page, on six pages that have both.
PAIR_TO_GATE = 1.42
# 18116 hit the worker's hard timeout in the gate: two failed tries of each guidepup capture.
SECONDS_OF = {18116: 52 * 60}
WORKER = "0.30.21"
COMPARED_BUILD = 51856297007
GUIDEPUP = "0.41.1"
BODY = {"reuseScreenReader": False, "probeForms": False, "probeFocus": True, "probeNavigation": True,
        "probeFocusContext": True, "probeFocusReveal": True, "steps": 50, "frozenPage": {"holdTimers": True}}


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def port_of(url):
    return int(timed_comparison.page_of(url).split("/")[0])


def design_url(port, served_url):
    """The served page under the design's host: the judge names a page by port and path, so the path stays."""
    return "http://pages:%d%s" % (port, urlsplit(served_url).path or "/")


def with_served_paths(design_file, serve):
    """The design with each url on its served path, and nothing else changed. The file committed before the first job
    gave every page the path "/", so the judge would not have known the captures of a page served under another."""
    served = {row["port"]: row["url"] for row in serve}
    return {**design_file, "pages": [{**row, "url": design_url(row["port"], served[row["port"]])} for row in design_file["pages"]]}


def pages_left(pool, served, done):
    """[(port, kind)] of the pool's pages that the server serves and no comparison has had."""
    had = {row["port"] for row in done} | set(FIRST_FOUR)
    found = [(port_of(row["url"]), row["category"]) for row in pool]
    return sorted((port, kind) for port, kind in found if port in served and port not in had)


def gate_seconds(jobs_dir):
    """{port: the median seconds the gate's captures of the page took}."""
    found = collections.defaultdict(list)
    for manifest, _ in repeat_comparison.manifests_of(jobs_dir):
        for entry in manifest["captures"]:
            start, end = (datetime.datetime.fromisoformat(entry[name].replace("Z", "+00:00"))
                          for name in ("startedAt", "finishedAt"))
            found[port_of(entry["page"])].append((end - start).total_seconds())
    return {port: statistics.median(seconds) for port, seconds in found.items()}


def estimate(port, gate):
    """The seconds one box is expected to spend on a page: PASSES pairs."""
    return SECONDS_OF.get(port) or round(PASSES * PAIR_TO_GATE * gate[port])


def balanced(seconds, boxes):
    """{box: [port, ...]}: the longest page first, each on the box with the least work."""
    work = {box: 0 for box in boxes}
    found = {box: [] for box in boxes}
    for port in sorted(seconds, key=lambda one: (-seconds[one], one)):
        box = min(boxes, key=work.get)
        work[box] += seconds[port]
        found[box].append(port)
    return found


def design(pool, serve, done, gate, boxes):
    served = {row["port"]: row["served"] for row in serve}
    urls = {row["port"]: row["url"] for row in serve}
    kinds = dict(pages_left(pool, served, done))
    seconds = {port: estimate(port, gate) for port in kinds}
    pages = []
    for box, ports in balanced(seconds, boxes).items():
        for index, port in enumerate(ports):
            pages.append({"port": port, "kind": kinds[port], "served": served[port], "url": design_url(port, urls[port]),
                          "passes": PASSES, "boxes": [box], "order": list(REVERSED if index % 2 else ORDER),
                          "estimatedSeconds": seconds[port]})
    return {"ticket": "A11-1005", "worker": WORKER, "comparedBuild": COMPARED_BUILD, "guidepup": GUIDEPUP, "body": BODY,
            "pages": pages}


def hidden(diagnostics):
    """The captured page was hidden: the first document of its `timersHeld` mark says so."""
    mark = judge.mark_of(diagnostics, judge.HELD_MARK)
    return bool(mark and mark.get("documents") and mark["documents"][0].get("hidden"))


def troubles(folders, second_tries):
    """Every capture that failed, was void, was hidden or ended in no document, whichever reader made it."""
    found = []
    for folder in folders:
        for manifest, job_dir in repeat_comparison.manifests_of(folder):
            for entry in manifest["captures"]:
                capture = repeat_comparison.read_capture(job_dir, manifest, entry)
                record = timed_comparison.record_of(job_dir, entry)
                state = repeat_comparison.state_of(capture)
                kinds = [state] if state != "counted" else []
                kinds += ["hidden"] * hidden(record.get("diagnostics") or [])
                kinds += ["noDocument"] * (record.get("fault") == own_clock.NO_DOCUMENT)
                if kinds:
                    found.append({"job": capture["job"], "page": capture["page"], "box": capture["box"],
                                  "backend": capture["backend"],
                                  # Only the judge numbers the tries: of a capture kept from it, nobody says.
                                  "secondTry": capture["job"] in second_tries if folder == folders[0] else None,
                                  "judged": folder == folders[0], "kinds": kinds})
    return found


def readers_of(rows, unstarted):
    """{backend: how many captures had each kind of trouble, and which}."""
    return {backend: {"counts": {kind: sum(kind in row["kinds"] for row in rows if row["backend"] == backend)
                                 for kind in ("failed", "void", "hidden", "noDocument")},
                      "captures": [row for row in rows if row["backend"] == backend],
                      "unstartedJobs": [one for one in unstarted if one["backend"] == backend]}
            for backend in BACKENDS}


def judged_boxes(jobs_dir, passes_of):
    """{page: its counted captures by box}, as the judge takes them."""
    captures = own_clock.as_failures(repeat_comparison.read_jobs(jobs_dir), own_clock.counted_against_ours(jobs_dir))
    return together.judge(captures, 1, passes_of)[2]


def given_by_two(boxes):
    """How many values exactly 2 of a page's 4 captures gave, or None where it has not 4 counted."""
    captures = [one for box in boxes for side in box for one in side]
    if len(captures) != PASSES * len(BACKENDS):
        return None
    found = 0
    for name in together.varying_fields(boxes):
        given = collections.Counter(value for one in captures for value in repeat_comparison.values_of([one], name))
        found += sum(count == PASSES for count in given.values())
    return found


def one_sided_of(judged_pages, boxes_by_page, asked):
    """(the values both captures of one reader gave and neither of the other, the pages where a reader read nothing)."""
    rows, unread = [], []
    for page in sorted(asked):
        boxes = boxes_by_page.get(page, [])
        counted = {backend: sum(len(box[side]) for box in boxes) for side, backend in enumerate(BACKENDS)}
        if not all(counted.values()):
            unread.append({"page": page, "counted": counted})
            continue
        rows += [{"page": page, "field": row["field"], "value": row["value"], "onlyOn": row["onlyOn"], "counted": counted}
                 for row in judged_pages[page]["oneSided"] if row["captures"] == PASSES]
    return rows, unread


def saved_by_kind(rows, kinds):
    """{kind: the seconds of each reader over the pairs both finished, and what ours saved}."""
    counted = {(row["page"], row["box"], row["backend"], row["pass"]): row for row in rows if row["state"] == "counted"}
    found = collections.defaultdict(list)
    for (page, box, backend, number), row in counted.items():
        other = counted.get((page, box, "own", number))
        if backend == "guidepup" and other:
            found[kinds[page]].append((row["seconds"], other["seconds"]))
    return {kind: {"pairs": len(pairs), "guidepup": round(sum(one for one, _ in pairs), 1),
                   "own": round(sum(one for _, one in pairs), 1), "saved": timed_comparison.saving(pairs)}
            for kind, pairs in sorted(found.items())}


def readers(design_path, folders, judged):
    asked = own_clock.read_design(design_path)
    kinds = {timed_comparison.page_of(row["url"]): row["kind"] for row in read_json(design_path)["pages"]}
    second_tries = {row["job"] for row in judged["captures"] if row["secondTry"]}
    boxes = judged_boxes(folders[0], lambda page: asked[page]["passes"])
    one_sided, unread = one_sided_of(judged["pages"], boxes, asked)
    two = {page: given_by_two(boxes.get(page, [])) for page in asked}
    unstarted = [one for folder in folders for one in repeat_comparison.unstarted_jobs(folder)]
    return {"readers": readers_of(troubles(folders, second_tries), unstarted),
            "oneSided": one_sided,
            "pagesAReaderDidNotRead": unread,
            "valuesGivenByExactlyTwo": {"count": sum(one for one in two.values() if one is not None),
                                        "pagesCounted": sum(one is not None for one in two.values())},
            "savingByKind": saved_by_kind(judged["captures"], kinds)}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("design")
    for name in ("pool", "serve", "done", "gate", "out"):
        one.add_argument("--" + name, required=True)
    one.add_argument("--boxes", nargs="+", required=True)
    paths = commands.add_parser("judge-design")
    for name in ("design", "serve", "out"):
        paths.add_argument("--" + name, required=True)
    two = commands.add_parser("readers")
    for name in ("design", "judge", "out"):
        two.add_argument("--" + name, required=True)
    two.add_argument("--jobs", nargs="+", required=True)
    args = parser.parse_args(argv)
    if args.command == "design":
        result = design(read_json(args.pool)["sample"], read_json(args.serve)["pages"], read_json(args.done)["pages"],
                        gate_seconds(args.gate), args.boxes)
    elif args.command == "judge-design":
        result = with_served_paths(read_json(args.design), read_json(args.serve)["pages"])
    else:
        result = readers(args.design, args.jobs, read_json(args.judge))
    timed_comparison.write_json(args.out, result)


if __name__ == "__main__":
    main(sys.argv[1:])
