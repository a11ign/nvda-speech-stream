"""How much capture time does our NVDA save against guidepup's, and do the lists agree (A11-814, step 8)?

    python3 -I measure/timed_comparison.py --jobs DIR --pages 7 --boxes 2 --out measure/results/timed_comparison.json [--detail FILE]

--jobs holds fetched fleet jobs (`fleet job fetch <id> --to DIR`). Each job is one backend's captures, named by the
`screenReaderBackend` in its body. Only counts and times are written to --out. --detail writes the differing items
themselves, which hold page text: it stays on the machine and is never committed.

Saving = 1 - (our total capture time / guidepup's), over the (box, page) pairs where both backends finished. It counts as
enough only when each of the --pages pages did on each of the same --boxes boxes, and none of ours cut a sweep short that guidepup's finished.
A difference in a list is `beyond noise` unless every item it turns on is one guidepup's own boxes disagree on, so the
page and the box do not account for it. It then has to be explained from the raw captures, by hand.
Each difference also says whether the two captures' pages differed before the screen reader started (`pageDiffered`, with
the marks in `pageState`), and which probes a deadline skipped or cut in one of them only (`cutOnOneSide`) (A11-903).
"""

import argparse
import collections
import glob
import json
import os
import re
import sys
from datetime import datetime
from urllib.parse import urlsplit

BACKENDS = ("guidepup", "own")
STOP_BELOW = 0.15
# Not lists a reader of the page hears: timings, the machine, and the browser's own focus log.
NOT_COMPARED = ("diagnostics", "environment", "observed", "capturedAt", "url", "interaction.focusEvents")
# Times inside a list's items, which differ between any two captures.
TIMINGS = ("atMs", "baselineWaitedMs")
# Where the worker's marks say "deadline".
DEADLINE_FIELDS = ("skipped", "stopped", "stop", "stopReason", "why", "prevStop", "nextStop")
# Edge's and NVDA's mark for an embedded object, read the way the fleet's own agreement reads it.
OBJECT_REPLACEMENT = "\ufffc"


def seconds_between(started, finished):
    def at(iso):
        return datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (at(finished) - at(started)).total_seconds()


def cleaned(value):
    if isinstance(value, str):
        return value.replace(", " + OBJECT_REPLACEMENT, "").replace(OBJECT_REPLACEMENT + ", ", "").replace(OBJECT_REPLACEMENT, "")
    if isinstance(value, list):
        return [cleaned(item) for item in value]
    if isinstance(value, dict):
        return {key: cleaned(item) for key, item in value.items() if key not in TIMINGS}
    return value


def compared_parts(capture, path=()):
    """{"structure.links": [...], "transcript": [...], "interaction.routeChange": {...}}: what one capture said."""
    parts = {}
    for key, value in capture.items():
        name = ".".join(path + (key,))
        if name in NOT_COMPARED:
            continue
        if name in ("structure", "interaction"):
            parts.update(compared_parts(value or {}, path + (key,)))
        else:
            parts[name] = cleaned(value)
    return parts


def page_of(url):
    """A page without its host, so that no address of the fleet's network is written down."""
    parts = urlsplit(url)
    return ("%s%s" % (parts.port or "", parts.path)).strip("/") or "/"


def without_addresses(text):
    """A worker's error text can name the page server, and --out is committed."""
    return re.sub(r"\b\d{1,3}(\.\d{1,3}){3}(:\d+)?\b", "<address>", re.sub(r"https?://[^\s\"')]+", "<url>", str(text)))


def record_of(job_dir, entry):
    """The capture of a manifest entry, or {} where the job kept no record of it."""
    path = os.path.join(job_dir, entry.get("file") or "")
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle).get("capture") or {}


def finished_capture(entry, capture, backend):
    """A finished capture must say it was read by the backend it asked for; a failed one says nothing."""
    if not capture or entry["status"] != "done" or entry.get("httpStatus") != 200 or entry.get("error") or capture.get("error"):
        return False
    said = (capture.get("environment") or {}).get("screenReaderBackend")
    if said != backend:
        raise ValueError("%s of %s asked for %r and its record says %r" % (entry["file"], entry["box"], backend, said))
    return True


def page_state(diagnostics):
    """What the page was before the screen reader started: the first load's marks, since a later reload marks them again."""
    marks = {mark.get("event"): mark for mark in reversed(diagnostics)}
    return {"shape": marks.get("pageSettled", {}).get("shape"), "tabbableAtLoad": marks.get("tabbableAtLoad", {}).get("count")}


def cut_probes(diagnostics):
    """The probes a deadline skipped or cut. A reveal walk with no Tab on a page that has tabbable elements is one: the
    record words it "nothing focusable on this page"."""
    tabbable = page_state(diagnostics)["tabbableAtLoad"]
    cut = set()
    for mark in diagnostics:
        no_tab = mark.get("event") == "focusReveal" and mark.get("tabs") == 0 and bool(tabbable)
        if no_tab or "deadline" in (mark.get(field) for field in DEADLINE_FIELDS):
            cut.add(":".join(filter(None, (mark["event"], mark.get("type")))))
    return sorted(cut)


def load_captures(jobs_dir):
    """{(page, box, backend): {"seconds", "finished", "parts", "incomplete", "pageState", "cut", "failure"}}."""
    found = {}
    for manifest_path in sorted(glob.glob(os.path.join(jobs_dir, "*", "manifest.json"))):
        job_dir = os.path.dirname(manifest_path)
        with open(manifest_path, encoding="utf-8") as handle:
            manifest = json.load(handle)
        backend = manifest["body"]["screenReaderBackend"]
        for entry in manifest["captures"]:
            key = (page_of(entry["page"]), entry["box"], backend)
            if key in found:
                raise ValueError("two captures of %s on %s with %s; keep one job of each" % key)
            capture = record_of(job_dir, entry)
            finished = finished_capture(entry, capture, backend)
            found[key] = {
                "finished": finished,
                "seconds": seconds_between(entry["startedAt"], entry["finishedAt"]) if finished else None,
                "parts": compared_parts(capture) if finished else {},
                "incomplete": sorted(name for name, seen in (capture.get("observed") or {}).items() if seen.get("complete") is False),
                "pageState": page_state(capture.get("diagnostics") or []),
                "cut": cut_probes(capture.get("diagnostics") or []),
                "failure": None if finished else without_addresses(entry.get("error") or capture.get("error") or entry["status"]),
            }
    return found


def saving(pairs):
    """pairs: [(guidepup seconds, our seconds)]."""
    theirs = sum(pair[0] for pair in pairs)
    return None if not theirs else round(1 - sum(pair[1] for pair in pairs) / theirs, 4)


def pairs_of(captures):
    """{(page, box): (guidepup capture, our capture)} where both finished."""
    pairs = {}
    for page, box, backend in captures:
        both = [captures.get((page, box, name)) for name in BACKENDS]
        if all(one and one["finished"] for one in both):
            pairs[(page, box)] = tuple(both)
    return pairs


def savings(pairs):
    times = {key: (theirs["seconds"], ours["seconds"]) for key, (theirs, ours) in pairs.items()}
    grouped = {"perPage": collections.defaultdict(list), "perBox": collections.defaultdict(list)}
    for (page, box), pair in times.items():
        grouped["perPage"][page].append(pair)
        grouped["perBox"][box].append(pair)
    return {
        "overall": saving(list(times.values())),
        "seconds": {"guidepup": round(sum(p[0] for p in times.values()), 1), "own": round(sum(p[1] for p in times.values()), 1)},
        "pairs": len(times),
        **{name: {key: saving(value) for key, value in sorted(group.items())} for name, group in grouped.items()},
    }


def items_of(value):
    return value if isinstance(value, list) else [value]


def only_in(left, right):
    """The items of `left` that `right` does not hold as many times."""
    remaining = collections.Counter(json.dumps(item, sort_keys=True) for item in items_of(right))
    extra = []
    for item in items_of(left):
        text = json.dumps(item, sort_keys=True)
        if remaining[text]:
            remaining[text] -= 1
        else:
            extra.append(item)
    return extra


def noise_of(theirs):
    """The items guidepup's own boxes do not all hold, as text."""
    return {json.dumps(item, sort_keys=True) for one in theirs for other in theirs for item in only_in(one, other)}


def beyond_noise(theirs, changed):
    """`changed` are the items one backend holds and the other does not; none means only the order differs."""
    if not changed:
        return all(value == theirs[0] for value in theirs)
    noise = noise_of(theirs)
    return any(json.dumps(item, sort_keys=True) not in noise for item in changed)


def circumstances(theirs, ours):
    """What, beside the screen reader, was not the same for the two captures of a pair."""
    differed = theirs["pageState"] != ours["pageState"]
    return {"pageDiffered": differed,
            "pageState": {"guidepup": theirs["pageState"], "own": ours["pageState"]} if differed else None,
            "cutOnOneSide": sorted(set(theirs["cut"]) ^ set(ours["cut"]))}


def list_differences(pairs):
    """(rows, detail): one row per list, page and box where the two backends differ."""
    rows, detail = [], []
    for page in sorted({page for page, _ in pairs}):
        boxes = sorted(box for one, box in pairs if one == page)
        names = sorted({name for box in boxes for side in pairs[(page, box)] for name in side["parts"]})
        for name in names:
            theirs = [pairs[(page, box)][0]["parts"].get(name) for box in boxes]
            for box, guidepup in zip(boxes, theirs):
                ours = pairs[(page, box)][1]["parts"].get(name)
                if ours == guidepup:
                    continue
                gone, added = only_in(guidepup, ours), only_in(ours, guidepup)
                rows.append({"page": page, "box": box, "list": name, "guidepup": len(items_of(guidepup)), "own": len(items_of(ours)),
                             "onlyGuidepup": len(gone), "onlyOwn": len(added), "orderOnly": not gone and not added,
                             "beyondNoise": beyond_noise(theirs, gone + added), **circumstances(*pairs[(page, box)])})
                detail.append({"page": page, "box": box, "list": name, "onlyGuidepup": gone, "onlyOwn": added})
    return rows, detail


def cut_short_only_own(pairs):
    """A sweep ours did not finish and guidepup's did makes ours quicker for reading less."""
    rows = []
    for (page, box), (theirs, ours) in sorted(pairs.items()):
        channels = sorted(set(ours["incomplete"]) - set(theirs["incomplete"]))
        if channels:
            rows.append({"page": page, "box": box, "channels": channels})
    return rows


def every_pair(pairs, pages, boxes):
    """Each of `pages` pages on each of the same `boxes` boxes: the right totals alone let one page stand in for another."""
    seen_pages, seen_boxes = {page for page, _ in pairs}, {box for _, box in pairs}
    return len(seen_pages) == pages and len(seen_boxes) == boxes and len(pairs) == pages * boxes


def report(captures, pages, boxes):
    pairs = pairs_of(captures)
    rows, detail = list_differences(pairs)
    result = {
        "saving": savings(pairs),
        "captures": len(captures),
        "failed": [{"page": page, "box": box, "backend": backend, "failure": one["failure"]}
                   for (page, box, backend), one in sorted(captures.items()) if not one["finished"]],
        "incomplete": [{"page": page, "box": box, "backend": backend, "channels": one["incomplete"]}
                       for (page, box, backend), one in sorted(captures.items()) if one["incomplete"]],
        "differences": rows,
        "cutShortOnlyOwn": cut_short_only_own(pairs),
        "expectedPairs": pages * boxes,
    }
    overall = result["saving"]["overall"]
    result["savesEnough"] = every_pair(pairs, pages, boxes) and not result["cutShortOnlyOwn"] and overall >= STOP_BELOW
    return result, detail


def write_json(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=1, sort_keys=True)
        handle.write("\n")


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--pages", type=int, required=True, help="pages the run was to compare")
    parser.add_argument("--boxes", type=int, required=True, help="boxes each page was to be compared on")
    parser.add_argument("--out", required=True)
    parser.add_argument("--detail")
    args = parser.parse_args(argv)
    result, detail = report(load_captures(args.jobs), args.pages, args.boxes)
    write_json(args.out, result)
    if args.detail:
        write_json(args.detail, detail)
    print("saving %s over %d of %d pairs; %d failed; %d list differences beyond guidepup's own noise" % (
        result["saving"]["overall"], result["saving"]["pairs"], result["expectedPairs"], len(result["failed"]),
        sum(row["beyondNoise"] for row in result["differences"])))


if __name__ == "__main__":
    main(sys.argv[1:])
