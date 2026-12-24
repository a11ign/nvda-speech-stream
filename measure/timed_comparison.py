"""How much capture time does our NVDA save against guidepup's, and do the lists agree (A11-814, step 8)?

    python3 -I measure/timed_comparison.py --jobs DIR --pages 7 --boxes 2 [--passes 2] [--void-bare] --out measure/results/timed_comparison.json [--detail FILE]

--jobs holds fetched fleet jobs (`fleet job fetch <id> --to DIR`). Each job is one backend's captures, named by the
`screenReaderBackend` in its body. Only counts and times are written to --out. --detail writes the differing items
themselves, which hold page text: it stays on the machine and is never committed.

Saving = 1 - (our total capture time / guidepup's), over the (box, page) pairs where both backends finished. It counts as
enough only when each of the --pages pages did on --boxes boxes (the same ones as another page's, or none of them), and none of ours cut a sweep short that guidepup's finished.
A difference in a list is `beyond noise` unless every item it turns on is one guidepup's own boxes disagree on, so the
page and the box do not account for it. It then has to be explained from the raw captures, by hand.
Each difference also says whether the two captures' pages differed before the screen reader started (`pageDiffered`, with
the marks in `pageState`), and which probes a deadline or a spent budget skipped or cut in one of them only (`cutOnOneSide`) (A11-903).

With --passes 2, two captures of one page, box and backend are passes 1 and 2 in order of start, and pass n of one backend
is compared with pass n of the other. A dictionary is compared field by field. Each difference has one `reason` or none,
the first of these that holds (A11-933):
  guidepupDiffers  guidepup's own two captures on that box differ in the items it turns on;
  guidepupCut      a deadline or a spent budget cut guidepup there, and not ours (or ours less);
  pageChanged      the two pages' own marks differ.
Where guidepup's record holds "" for a heading its `headingFromTop` mark heard, `heardSame` says whether ours heard the same.
A fourth reason, that guidepup's answer is wrong by NVDA's source, is for a person to show: it is never set here.
`fewerOwn` flags a list both backends finished where ours holds fewer items, whatever its reason.

With --void-bare, a finished capture whose route-change probe met a page with no link is void, whichever backend made it,
and is used for nothing (A11-939). The first --passes captures, in order of start, are passes 1 and 2; a later one takes
the place of a void one and counts as it is. A void one that none replaced leaves its pass out. `void` in --out lists them.
The order is then that of the jobs' submission, which on one box is the order of start and also places a capture that
never started.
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
# A sweep's two ways of ending before the page did (`observed`).
SWEEP_CUTS = ("deadline", "budget")
# The lists a probe's mark feeds. A sweep's is `structure.<type>s`; a route change also adds an entry to `formChanges`.
ACTIVATIONS = ("interaction.formChanges", "interaction.stateChanges", "interaction.postSubmitFields")
LISTS_OF_PROBE = {
    "activationBudget": ACTIVATIONS,
    "configuredForm": ACTIVATIONS,
    "formFill": ACTIVATIONS,
    "routeChange": ("interaction.routeChange", "interaction.formChanges"),
    "focusContext": ("interaction.focusContext",),
    "focusReveal": ("interaction.focusReveal",),
    "focusOrder": ("interaction.focusOrder",),
    "readThrough": ("transcript",),
    "typedFeedback": ("interaction.typedFeedback",),
    "arrowNavigation": ("interaction.arrowNavigation",),
    "dialogEscape": ("interaction.dialogEscape",),
    "pressWalk": ACTIVATIONS,
}
# Where the worker's marks say "deadline".
DEADLINE_FIELDS = ("skipped", "stopped", "stop", "stopReason", "why", "prevStop", "nextStop")
# The worker code of 0.30.9, the one release that records "" for guidepup's headings (A11-933).
LOST_HEADING_CODE = "f95256a10655248c"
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
        probe = path == ("interaction",) and isinstance(value, dict)
        if probe or name in ("structure", "interaction"):
            parts.update(compared_parts(cleaned(value) if probe else value or {}, path + (key,)))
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


def first_links(diagnostics):
    """{"before": ..., "after": ...}: the page's own first link beside each heading probe that could read it."""
    return {mark["kind"]: mark["firstLink"] for mark in diagnostics
            if mark.get("event") == "headingFromTop" and (mark.get("firstLink") or {}).get("read")}


def heard_headings(diagnostics):
    """{"before": ..., "after": ...}: what `h` said where the worker recorded "" for it. Worker 0.30.9 did that with guidepup,
    whose live phrase log it kept: the mark's `top` then ends with what `h` said (A11-933)."""
    heard = {}
    for mark in diagnostics:
        said = str(mark.get("top") or "").split(" | ")
        if mark.get("event") == "headingFromTop" and mark.get("heading") == "" and len(said) > 1 and "heading" in said[-1]:
            heard[mark["kind"]] = cleaned(said[-1])
    return heard


def cut_probes(diagnostics):
    """The probes a deadline skipped or cut. A reveal walk with no Tab on a page that has tabbable elements is one: the
    record words it "nothing focusable on this page"."""
    tabbable = page_state(diagnostics)["tabbableAtLoad"]
    cut = set()
    for mark in diagnostics:
        no_tab = mark.get("event") == "focusReveal" and mark.get("tabs") == 0 and bool(tabbable)
        spent = mark.get("event") == "activationBudget" and mark.get("exhausted")
        if no_tab or spent or "deadline" in (mark.get(field) for field in DEADLINE_FIELDS):
            cut.add(":".join(filter(None, (mark["event"], mark.get("type")))))
    return sorted(cut)


def cut_lists(capture):
    """{list name: {what cut it: how much}}: what a deadline or a spent budget cut in one capture. How much is the
    number of activations a spent budget skipped, and 1 for any other cut."""
    cut = collections.defaultdict(dict)
    diagnostics = capture.get("diagnostics") or []
    skipped = next((mark.get("skipped") for mark in diagnostics if mark.get("event") == "activationBudget" and mark.get("exhausted")), None)
    for probe in cut_probes(diagnostics):
        kind, _, sweep = probe.partition(":")
        for name in ("structure.%ss" % sweep,) if kind == "sweep" else LISTS_OF_PROBE.get(kind, ()):
            cut[name][probe] = (skipped or 1) if kind == "activationBudget" else 1
    for channel, seen in (capture.get("observed") or {}).items():
        if set((seen.get("stop") or {}).values()) & set(SWEEP_CUTS):
            cut["structure.%s" % channel]["sweep:%s" % channel.removesuffix("s")] = 1
    return dict(cut)


def one_capture(job_dir, entry, backend):
    capture = record_of(job_dir, entry)
    finished = finished_capture(entry, capture, backend)
    diagnostics = capture.get("diagnostics") or []
    return {
        "finished": finished,
        "seconds": seconds_between(entry["startedAt"], entry["finishedAt"]) if finished else None,
        "parts": compared_parts(capture) if finished else {},
        "incomplete": sorted(name for name, seen in (capture.get("observed") or {}).items() if seen.get("complete") is False),
        "pageState": page_state(diagnostics),
        "firstLinks": first_links(diagnostics),
        "heard": heard_headings(diagnostics) if (capture.get("environment") or {}).get("workerCode") == LOST_HEADING_CODE else {},
        "cut": cut_probes(diagnostics),
        "cutLists": cut_lists(capture),
        "failure": None if finished else without_addresses(entry.get("error") or capture.get("error") or entry["status"]),
    }


def met_bare_page(capture):
    """The route-change probe read the page, before or after its change, and found no link on it. A failed read is not that."""
    return any(first["link"] is None for first in capture["firstLinks"].values())


def fill_passes(key, same, passes, void_bare):
    """({pass: capture}, void rows) for the captures of one page, box and backend, given in order of start."""
    first, later = same[:passes], same[passes:]
    bare = [number for number, one in enumerate(first, 1) if void_bare and one["finished"] and met_bare_page(one)]
    if len(later) > len(bare):
        raise ValueError("%d captures of %s on %s with %s; keep %d" % (len(same), *key, passes + len(bare)))
    filled, voids = dict(enumerate(first, 1)), []
    for index, number in enumerate(bare):
        replacement = later[index] if index < len(later) else None
        del filled[number]
        if replacement:
            filled[number] = replacement
        voids.append({"page": key[0], "box": key[1], "backend": key[2], "pass": number, "replaced": bool(replacement),
                      "replacementBare": met_bare_page(replacement) if replacement else None})
    return filled, voids


def load_captures(jobs_dir, passes=1, void_bare=False):
    """({(page, box, backend, pass): one capture}, void rows). Passes are numbered in order of start. The rows are None
    where the void rule is off, so that `report` says nothing of it."""
    entries = collections.defaultdict(list)
    for manifest_path in sorted(glob.glob(os.path.join(jobs_dir, "*", "manifest.json"))):
        job_dir = os.path.dirname(manifest_path)
        with open(manifest_path, encoding="utf-8") as handle:
            manifest = json.load(handle)
        backend = manifest["body"]["screenReaderBackend"]
        for entry in manifest["captures"]:
            order = (manifest.get("submittedAt") or "", job_dir) if void_bare else (entry.get("startedAt") or "",)
            entries[(page_of(entry["page"]), entry["box"], backend)].append((order, job_dir, entry))
    found, voids = {}, []
    for key, same in sorted(entries.items()):
        ordered = [one_capture(job_dir, entry, key[2]) for _, job_dir, entry in sorted(same, key=lambda one: one[0])]
        filled, void = fill_passes(key, ordered, passes, void_bare)
        found.update({(*key, number): capture for number, capture in filled.items()})
        voids += void
    return found, voids if void_bare else None


def void_report(voids):
    return {"captures": voids, "perBackend": {name: sum(row["backend"] == name for row in voids) for name in BACKENDS}}


def saving(pairs):
    """pairs: [(guidepup seconds, our seconds)]."""
    theirs = sum(pair[0] for pair in pairs)
    return None if not theirs else round(1 - sum(pair[1] for pair in pairs) / theirs, 4)


def pairs_of(captures):
    """{(page, box, pass): (guidepup capture, our capture)} where both finished."""
    pairs = {}
    for page, box, backend, number in captures:
        both = [captures.get((page, box, name, number)) for name in BACKENDS]
        if all(one and one["finished"] for one in both):
            pairs[(page, box, number)] = tuple(both)
    return pairs


def savings(pairs):
    times = {key: (theirs["seconds"], ours["seconds"]) for key, (theirs, ours) in pairs.items()}
    grouped = {"perPage": collections.defaultdict(list), "perBox": collections.defaultdict(list)}
    for (page, box, _), pair in times.items():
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


def cuts_of(capture, name):
    """{what cut it: how much} for one list: a field of a probe is cut with its probe."""
    return {probe: amount for cut, probes in capture["cutLists"].items() if name == cut or name.startswith(cut + ".")
            for probe, amount in probes.items()}


def cut_more(theirs, ours, name):
    """Something cut guidepup's list that did not cut ours, or not as much."""
    own = cuts_of(ours, name)
    return any(amount > own.get(probe, 0) for probe, amount in cuts_of(theirs, name).items())


def page_changed(theirs, ours):
    links = set(theirs["firstLinks"]) & set(ours["firstLinks"])
    return theirs["pageState"] != ours["pageState"] or any(theirs["firstLinks"][kind] != ours["firstLinks"][kind] for kind in links)


def reason_for(name, pair, guidepups_own, changed):
    """Why one difference does not count against ours, or None. `guidepups_own` are guidepup's captures of this page on this box."""
    theirs, ours = pair
    values = [capture["parts"].get(name) for capture in guidepups_own]
    # A difference of order alone is excused only by guidepup's captures differing in order alone.
    covered = not beyond_noise(values, changed) if changed else not noise_of(values)
    if any(value != values[0] for value in values) and covered:
        return "guidepupDiffers"
    if cut_more(theirs, ours, name):
        return "guidepupCut"
    return "pageChanged" if page_changed(theirs, ours) else None


def fewer_own(name, pair):
    """Both backends finished this list and ours holds fewer items."""
    theirs, ours = pair
    channel = name.rpartition(".")[2]
    unfinished = any(cuts_of(capture, name) or (name.startswith("structure.") and channel in capture["incomplete"]) for capture in pair)
    held, have = theirs["parts"].get(name), ours["parts"].get(name)
    return not unfinished and isinstance(held, list) and len(held) > len(items_of(have or []))


def heard_same(name, pair):
    """{"heardSame": bool} for a heading guidepup's record lost and its mark kept: did both hear the same? It sets no reason."""
    theirs, ours = pair
    kind = {"interaction.routeChange.headingBefore": "before", "interaction.routeChange.headingAfter": "after"}.get(name)
    return {"heardSame": ours["parts"].get(name) == theirs["heard"][kind]} if kind in theirs["heard"] else {}


def list_differences(pairs, captures):
    """(rows, detail): one row per list, page, box and pass where the two backends differ."""
    rows, detail = [], []
    for page in sorted({page for page, _, _ in pairs}):
        runs = sorted((box, number) for one, box, number in pairs if one == page)
        names = sorted({name for run in runs for side in pairs[(page, *run)] for name in side["parts"]})
        for name in names:
            theirs = [pairs[(page, *run)][0]["parts"].get(name) for run in runs]
            for (box, number), guidepup in zip(runs, theirs):
                pair = pairs[(page, box, number)]
                ours = pair[1]["parts"].get(name)
                if ours == guidepup:
                    continue
                gone, added = only_in(guidepup, ours), only_in(ours, guidepup)
                own_runs = [one for key, one in sorted(captures.items()) if key[:3] == (page, box, "guidepup") and one["finished"]]
                where = {"page": page, "box": box, "pass": number, "list": name}
                rows.append({**where, "guidepup": len(items_of(guidepup)), "own": len(items_of(ours)),
                             "onlyGuidepup": len(gone), "onlyOwn": len(added), "orderOnly": not gone and not added,
                             "beyondNoise": beyond_noise(theirs, gone + added), "reason": reason_for(name, pair, own_runs, gone + added),
                             "fewerOwn": fewer_own(name, pair), **heard_same(name, pair), **circumstances(*pair)})
                detail.append({**where, "onlyGuidepup": gone, "onlyOwn": added})
    return rows, detail


def cut_short_only_own(pairs):
    """A sweep ours did not finish and guidepup's did makes ours quicker for reading less."""
    rows = []
    for (page, box, number), (theirs, ours) in sorted(pairs.items()):
        channels = sorted(set(ours["incomplete"]) - set(theirs["incomplete"]))
        if channels:
            rows.append({"page": page, "box": box, "pass": number, "channels": channels})
    return rows


def every_pair(pairs, pages, boxes, passes):
    """Each of `pages` pages on `boxes` boxes, `passes` times: the right totals alone let one page stand in for another. Two
    pages ran on the same boxes, or on none in common, as when two sets of boxes run at once (A11-933)."""
    runs = collections.defaultdict(set)
    for page, box, number in pairs:
        runs[page].add((box, number))
    box_sets = [frozenset(box for box, _ in one) for one in runs.values()]
    return (len(runs) == pages
            and all(len(one) == boxes * passes for one in runs.values()) and all(len(one) == boxes for one in box_sets)
            and all(one == other or not one & other for one in box_sets for other in box_sets))


def report(captures, pages, boxes, passes=1, voids=None):
    pairs = pairs_of(captures)
    rows, detail = list_differences(pairs, captures)
    result = {
        "saving": savings(pairs),
        "captures": len(captures),
        "failed": [{"page": page, "box": box, "backend": backend, "pass": number, "failure": one["failure"]}
                   for (page, box, backend, number), one in sorted(captures.items()) if not one["finished"]],
        "incomplete": [{"page": page, "box": box, "backend": backend, "pass": number, "channels": one["incomplete"]}
                       for (page, box, backend, number), one in sorted(captures.items()) if one["incomplete"]],
        "differences": rows,
        "cutShortOnlyOwn": cut_short_only_own(pairs),
        "expectedPairs": pages * boxes * passes,
    }
    if voids is not None:
        result["void"] = void_report(voids)
    overall = result["saving"]["overall"]
    result["savesEnough"] = every_pair(pairs, pages, boxes, passes) and not result["cutShortOnlyOwn"] and overall >= STOP_BELOW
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
    parser.add_argument("--passes", type=int, default=1, help="captures of each page, box and backend")
    parser.add_argument("--void-bare", action="store_true", help="a capture whose route-change probe met no link is void")
    parser.add_argument("--out", required=True)
    parser.add_argument("--detail")
    args = parser.parse_args(argv)
    captures, voids = load_captures(args.jobs, args.passes, args.void_bare)
    result, detail = report(captures, args.pages, args.boxes, args.passes, voids)
    write_json(args.out, result)
    if args.detail:
        write_json(args.detail, detail)
    print("saving %s over %d of %d pairs; %d failed; %d list differences beyond guidepup's own noise" % (
        result["saving"]["overall"], result["saving"]["pairs"], result["expectedPairs"], len(result["failed"]),
        sum(row["beyondNoise"] for row in result["differences"])))


if __name__ == "__main__":
    main(sys.argv[1:])
