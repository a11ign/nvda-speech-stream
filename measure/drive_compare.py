"""The client drive's comparison script (A11-799).

It does three things, all from files on the machine that ran a hold; nothing here reads a network, and only derived counts
leave it (the repository is public: no address, raw log, key recording, capture or whole transcript).

    python3 -I measure/drive_compare.py baseline --logs DIR --jobs DIR --out FILE
        Rebuild each capture's lists from A11-794's saved stream, compare them with guidepup's own capture of the same page
        from the same run, and count the late utterances per page and key at the policy's 250 ms. This is the script's own
        error: a difference found later between the client's lists and guidepup's can only be blamed on the client beyond it.
    python3 -I measure/drive_compare.py hold --results DIR --jobs DIR --plans DIR --out DIR
        Summarise a hold's records (the drive's JSON-lines files, one folder per box) into drive_lists, drive_cancel, drive_late and
        drive_faults: counts and times only.
    python3 -I measure/drive_compare.py plans --logs DIR --jobs DIR --pages 18117,18182 --out DIR
        The keys guidepup pressed on each page, in parts, for the drive's replay mode. These are a key recording: they stay in
        the ticket's evidence folder and go to the boxes, and are never committed.
"""

import argparse
import collections
import difflib
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder from the path
import compare  # noqa: E402
import report  # noqa: E402

POLICY_WINDOW_MS = 250

# Which quick-navigation key builds which of a capture's structure lists. Both directions are tried: guidepup sweeps forward or back.
SWEEP_KEYS = {"structure.headings": "h", "structure.links": "k", "structure.landmarks": "d", "structure.formFields": "f",
              "structure.graphics": "g", "structure.lists": "l", "structure.tableCells": "t", "structure.frames": "m"}
END_OF_SWEEP = re.compile(r"^no (next|previous) ", re.IGNORECASE)
PAGES_OF_THE_DRIVE = ("18117", "18182", "18135")


# ---- the lists of one capture, rebuilt from the stream ----

def first_texts(steps, keys):
    """The first utterance of each step of the given keys, as the capture's lists hold it; a step that said nothing adds nothing."""
    return [compare.phrase([s["u"][0]["p"]]) for s in steps if s["g"] in keys and s["u"] and not END_OF_SWEEP.match(s["u"][0]["p"])]


def later_utterances(steps, keys):
    """Utterances after a step's first one, which guidepup never keeps: (steps with more than one, later utterances)."""
    mine = [s for s in steps if s["g"] in keys]
    return sum(len(s["u"]) > 1 for s in mine), sum(max(0, len(s["u"]) - 1) for s in mine)


def list_difference(rebuilt, record):
    """Order-preserving: how many entries are equal, changed (the same entry, spelled a little differently), missing from the
    rebuilt list, or extra in it. Equal and changed use the read-through's own alignment (`compare.align`)."""
    spoken = [compare.norm(t) for t in rebuilt]
    wanted = [compare.norm(t) for t in record]
    indexes = list(range(len(spoken)))
    exact = {b.a + k: b.b + k for b in difflib.SequenceMatcher(None, spoken, wanted, autojunk=False).get_matching_blocks() if b.size for k in range(b.size)}
    aligned = compare.align(spoken, indexes, wanted)
    equal = len(exact)
    return {"record": len(record), "rebuilt": len(rebuilt), "equal": equal, "changed": len(aligned) - equal,
            "missing": len(record) - len(aligned), "extra": len(rebuilt) - len(aligned)}


def best_direction(steps, key, record):
    """The sweep of a letter, forward or backward (`key` or `shift+key`), that fits the record's list best. Returns (difference, direction)."""
    best = None
    for direction, keys in (("forward", {key}), ("backward", {"shift+" + key, "shift+" + key.upper()})):
        rebuilt = first_texts(steps, keys)
        found = list_difference(rebuilt, record)
        found["steps_with_later_utterances"], found["later_utterances"] = later_utterances(steps, keys)
        score = found["equal"] + found["changed"]
        if best is None or score > best[0]:
            best = (score, found, direction)
    return best[1], best[2]


def rebuilt_lists(steps, record):
    """{list name: difference} for the read-through, the focus order and every structure list the sweeps can rebuild."""
    capture = record["capture"]
    rows = {}
    rows["transcript"] = list_difference(first_texts(steps, {"downArrow"}), capture["transcript"])
    rows["transcript"]["steps_with_later_utterances"], rows["transcript"]["later_utterances"] = later_utterances(steps, {"downArrow"})
    focus = capture["interaction"]["focusOrder"]
    rows["interaction.focusOrder"] = list_difference(first_texts(steps, {"NVDA+tab"}), focus)
    rows["interaction.focusOrder"]["steps_with_later_utterances"], rows["interaction.focusOrder"]["later_utterances"] = later_utterances(steps, {"NVDA+tab"})
    for name, key in SWEEP_KEYS.items():
        section, field = name.split(".")
        rows[name], rows[name]["direction"] = best_direction(steps, key, capture[section][field])
    return rows


# ---- the walk over a box's captures ----

def captures_with_steps(caps, sessions):
    """Yields (capture, its session's stream events within the capture's window) for every finished capture, as `readthrough_figures` cuts them."""
    for session, mine in zip(sessions, report.captures_of_session(sessions, caps)):
        if not mine:
            continue
        on_clock = compare.stream_time_of_day(session)
        wins = report.windows(mine)
        for k, cap in enumerate(mine):
            lo, hi = wins[k]
            yield cap, session, [e for e in session[1:] if lo <= on_clock(e) < hi]


def late_by_page(caps, sessions, window_ms=POLICY_WINDOW_MS):
    """Late utterances under one window, per page and key, over the steps inside each finished capture. Steps outside every capture are counted apart."""
    done = [c for c in caps if c["status"] == "done"]
    wins = report.windows(done)
    per_page = collections.defaultdict(collections.Counter)
    outside = collections.Counter()
    for session in sessions:
        for step in report.steps_of(session):
            _, lates = report.idle_with_window(step, window_ms)
            if not lates:
                continue
            k = report.window_of(wins, step["clock"])
            (per_page[done[k]["page"]] if k is not None else outside)[step["key"]] += len(lates)
    return {page: dict(sorted(c.items())) for page, c in sorted(per_page.items())}, dict(outside)


def baseline(logs_dir, jobs_dir):
    caps_by_box = report.captures_by_box(jobs_dir)
    result = {"window_ms": POLICY_WINDOW_MS, "boxes": {}}
    for box, caps in sorted(caps_by_box.items()):
        _, sessions = report.load_box(os.path.join(logs_dir, box))
        rows = []
        for cap, session, events in captures_with_steps(caps, sessions):
            steps = compare.steps_of_stream([session[0]] + [e for e in events if e["type"] in ("gesture", "speech")])
            through = compare.readthrough(steps, cap["record"]["capture"]["transcript"])
            lists = rebuilt_lists(steps, cap["record"])
            rows.append({"page": cap["page"], "read_through": {"matched": through["matched"], "of": through["matched"] + through["unexplained"]}, "lists": lists})
        late, outside = late_by_page(caps, sessions)
        result["boxes"][box[-2:]] = {"captures": rows, "late_utterances": late, "late_outside_captures": outside}
    return result


# ---- the keys guidepup pressed, as a replay plan ----

def key_class(key):
    name = key.lower()
    bare = name[len("shift+"):] if name.startswith("shift+") else name
    if name == "downarrow":
        return "down", "downArrow"
    if bare == "tab" or name == "nvda+tab":
        return "tabwalk", "tab"
    if re.fullmatch(r"[a-z]", bare):
        return "letter", bare
    return None, None


def split_parts(keys):
    """The keys of a page in parts. A part ends where the kind of key changes (read-through, Tab walk, one letter's sweep); the keys that
    belong to no kind (Escape, Control+Home, NVDA+t) lead the part that follows them, so each part starts from its anchor."""
    parts, pending, current = [], [], None
    for key in keys:
        kind, group = key_class(key)
        if kind is None:
            pending.append(key)
            continue
        if current is None or (kind, group) != current["id"]:
            current = {"id": (kind, group), "keys": []}
            parts.append(current)
        current["keys"] += pending + [key]
        pending = []
    if pending and current is not None:
        current["keys"] += pending
    names = collections.Counter()
    out = []
    for part in parts:
        kind, group = part["id"]
        base = {"down": "read-through", "tabwalk": "tab-walk", "letter": "letters-" + group}[kind]
        names[base] += 1
        out.append({"name": base if names[base] == 1 else "%s-%d" % (base, names[base]), "keys": part["keys"]})
    return out


def plans(logs_dir, jobs_dir, pages):
    out = {}
    for box, caps in sorted(report.captures_by_box(jobs_dir).items()):
        _, sessions = report.load_box(os.path.join(logs_dir, box))
        for cap, _, events in captures_with_steps(caps, sessions):
            if cap["page"] in pages and cap["page"] not in out:
                keys = [e["key"] for e in events if e["type"] == "gesture" and not e["isModifier"]]
                out[cap["page"]] = {"page": cap["page"], "box": box[-2:], "parts": split_parts(keys)}
    return out


# ---- the hold's own records (step 2): the drive's JSON-lines files, summarised into derived counts ----

def read_jsonl(path):
    """The records of a JSON-lines file. Only a cut-off LAST line (a crash or a kill) is skipped; a malformed line before it is an error."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        lines = [line for line in handle if line.strip()]
    rows = []
    for number, line in enumerate(lines, 1):
        try:
            rows.append(json.loads(line))
        except ValueError as error:
            if number == len(lines):
                continue
            raise ValueError("%s line %d is not JSON, and it is not the last line: %s" % (path, number, error)) from error
    return rows


def median(values):
    ordered = sorted(values)
    if not ordered:
        return None
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else round((ordered[mid - 1] + ordered[mid]) / 2, 1)


def spread(values):
    return {"n": len(values), "min": min(values) if values else None, "median": median(values), "max": max(values) if values else None}


def drive_steps(rows, part=None):
    """The drive's `step` records as the comparison's steps: the key, and what NVDA said (one phrase per utterance)."""
    return [{"g": r["key"], "t": 0.0, "u": [{"p": compare.phrase([t]), "t": 0.0} for t in r["utterances"] if compare.phrase([t])]}
            for r in rows if r["kind"] == "step" and (part is None or r["part"] == part)]


def merge_read_through(main, again):
    """The page's step records, with the read-through taken from the rerun when the first run's read-through stopped short.
    Returns (rows, how many read-through steps each run had)."""
    through = lambda rows: [r for r in rows if r["kind"] == "step" and r["part"] == "read-through"]  # noqa: E731
    have = {"first_run": len(through(main)), "rerun": len(through(again))}
    if not again or have["rerun"] <= have["first_run"]:
        return main, have
    return [r for r in main if not (r["kind"] == "step" and r["part"] == "read-through")] + through(again), have


def baseline_rows(baseline_path, box, page):
    """The script's own error for this page: the baseline's list counts for the capture the plan came from."""
    if not os.path.exists(baseline_path):
        return {}
    with open(baseline_path) as handle:
        data = json.load(handle)
    for capture in data["boxes"].get(box, {}).get("captures", []):
        if capture["page"] == page:
            return {name: {k: row[k] for k in ("record", "rebuilt", "equal", "changed", "missing", "extra")} for name, row in capture["lists"].items()}
    return {}


def hold_lists(results, jobs_dir, plans_dir, baseline_path=None):
    """Each replayed page: the client's rebuilt lists beside guidepup's capture, and the same page's own baseline (the script's error)."""
    baseline_path = baseline_path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "drive_baseline.json")
    captures = {}
    for box, caps in report.captures_by_box(jobs_dir).items():
        for cap in caps:
            captures.setdefault((box[-2:], cap["page"]), cap)
    out = {}
    for box in sorted(results):
        for page in PAGES_OF_THE_DRIVE:
            first = read_jsonl(os.path.join(results[box], "replay-%s.replay.jsonl" % page))
            if not first:
                continue
            rows, through_steps = merge_read_through(first, read_jsonl(os.path.join(results[box], "replay-%s-rt.replay.jsonl" % page)))
            with open(os.path.join(plans_dir, "plan-%s.json" % page)) as handle:
                plan = json.load(handle)
            cap = captures.get((plan["box"], page))
            steps = drive_steps(rows)
            errors = [r for r in rows if r["kind"] == "step" and r.get("error")]
            entry = {"box": box, "plan_from_box": plan["box"], "steps_run": len(steps), "steps_planned": sum(len(p["keys"]) for p in plan["parts"]),
                     "steps_with_error": len(errors), "read_through_steps_by_run": through_steps, "crashed": any(r["kind"] == "crash" for r in rows),
                     "later_utterance_steps": sum(len(s["u"]) > 1 for s in steps)}
            if cap:
                through = compare.readthrough(steps, cap["record"]["capture"]["transcript"])
                entry["read_through"] = {"matched": through["matched"], "of": through["matched"] + through["unexplained"], "steps": through["steps"]}
                entry["lists"] = rebuilt_lists(steps, cap["record"])
                baseline = baseline_rows(baseline_path, plan["box"], page)
                entry["baseline"] = baseline
                counts = lambda row: {k: row[k] for k in ("record", "rebuilt", "equal", "changed", "missing", "extra")}  # noqa: E731
                entry["lists_unlike_the_baseline"] = sorted(name for name, row in entry["lists"].items() if name in baseline and counts(row) != baseline[name])
            durations = collections.defaultdict(list)
            for r in rows:
                if r["kind"] == "step" and not r.get("error"):
                    durations[r["key"]].append(r["durationMs"])
            entry["step_ms_by_key"] = {k: spread(v) for k, v in sorted(durations.items()) if k in ("downArrow", "tab", "NVDA+tab", "h", "k")}
            out["%s@%s" % (page, box)] = entry
    return out


def hold_cancel(results):
    out = {}
    for box in sorted(results):
        trials = [r for r in read_jsonl(os.path.join(results[box], "cancel.cancel.jsonl")) if r["kind"] == "cancelTrial"]
        table = collections.defaultdict(lambda: {"trials": 0, "cancelled": 0, "before_new_speech": 0, "after_new_speech": 0, "no_speech": 0, "long_read_not_speaking": 0, "ms": []})
        for t in trials:
            row = table[(t["key"], t["way"])]
            row["trials"] += 1
            row["cancelled"] += bool(t["cancelled"])
            row["long_read_not_speaking"] += "note" in t
            if t["cancelled"]:
                if t["cancelMs"] is not None:
                    row["ms"].append(t["cancelMs"])
                key = "no_speech" if t["beforeNewSpeech"] is None else ("before_new_speech" if t["beforeNewSpeech"] else "after_new_speech")
                row[key] += 1
        out[box] = {"%s/%s" % k: {**{f: v for f, v in row.items() if f != "ms"}, "cancel_ms": spread(row["ms"])} for k, row in sorted(table.items())}
    return out


def hold_late(results):
    """Late utterances per page and key over the pause-mode steps, with how late each was."""
    out = {}
    for box in sorted(results):
        for name in sorted(os.listdir(results[box])):
            if not name.startswith("pause-") or not name.endswith(".pause.jsonl"):
                continue
            rows = [r for r in read_jsonl(os.path.join(results[box], name)) if r["kind"] == "step"]
            per_key = collections.defaultdict(lambda: {"steps": 0, "steps_with_late": 0, "late_utterances": 0, "after_idle_ms": []})
            for r in rows:
                row = per_key[r["key"]]
                row["steps"] += 1
                row["steps_with_late"] += bool(r["late"])
                row["late_utterances"] += len(r["late"])
                row["after_idle_ms"] += [late["afterIdleMs"] for late in r["late"]]
            out["%s@%s" % (name.split(".")[0][len("pause-"):], box)] = {
                "steps": len(rows), "late_utterances": sum(len(r["late"]) for r in rows), "steps_with_error": sum(bool(r.get("error")) for r in rows),
                "by_key": {k: {**{f: v for f, v in row.items() if f != "after_idle_ms"}, "after_idle_ms": spread(row["after_idle_ms"])} for k, row in sorted(per_key.items())}}
    return out


def stream_on_wall_clock(path):
    """The add-on's own record file as (wall-clock milliseconds, event): each `hello` carries the wall clock of its own `t`, so a restart starts a new base."""
    out, base = [], None
    for line in read_text_lines(path):
        try:
            event = json.loads(line)
        except ValueError:
            continue  # the last line of a file read while NVDA still wrote it
        if event.get("type") == "hello":
            base = (event["wallClock"] * 1000, event["t"])
        if base:
            out.append((base[0] + (event["t"] - base[1]), event))
    return out


def read_text_lines(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read().split("\n")


CUT_OFF_AFTER_IDLE_MS = 1000


def recheck_undetected(events, fault_at_ms):
    """What the add-on's own record says about a trial the client did not report as an error. The step is the first key after `fault_at_ms - 300`.
    `cut off`: speech of that step arrived more than a second after its `idle` (the step looked complete and was not).
    `finished before the fault`: the step's `idle` came, and nothing of it came after. `unknown`: the record has no such step."""
    after = [(w, e) for w, e in events if w >= fault_at_ms - 300]
    gesture = next(((w, e) for w, e in after if e["type"] == "gesture" and not e.get("isModifier")), None)
    if not gesture:
        return "unknown"
    stop = next((w for w, e in after if w > gesture[0] and e["type"] in ("gesture", "hello") and not e.get("isModifier")), float("inf"))
    idle = next((w for w, e in after if w > gesture[0] and w < stop and e["type"] == "idle"), None)
    if idle is None:
        return "unknown"
    late = [w for w, e in after if idle + CUT_OFF_AFTER_IDLE_MS < w < stop and e["type"] == "speech"]
    return "cut off" if late else "finished before the fault"


def hold_faults(results, streams=None):
    out = {}
    for box in sorted(results):
        rows = read_jsonl(os.path.join(results[box], "faults.faults.jsonl"))
        trials = [r for r in rows if r["kind"] == "faultResult"]
        applied = [r for r in rows if r["kind"] == "fault"]
        events = stream_on_wall_clock(os.path.join(streams[box], "a11-799-stream.jsonl")) if streams and box in streams else []
        for fired, trial in zip(applied, trials):
            if events and trial["outcome"] == "silent":
                trial["checked"] = recheck_undetected(events, fired["at"])
        table = collections.defaultdict(lambda: {"trials": 0, "detected": 0, "silent": 0, "no_effect": 0, "uncounted": 0, "checked_cut_off": 0, "checked_finished_before_the_fault": 0, "checked_unknown": 0, "via": collections.Counter(), "seconds": [], "recovered_ms": [], "never_recovered": 0})
        for t in trials:
            row = table[t["fault"]]
            row["trials"] += 1
            row[t["outcome"].replace("-", "_")] += 1
            if t.get("checked"):
                row["checked_" + t["checked"].replace(" ", "_")] += 1
            if t["via"]:
                row["via"][t["via"]] += 1
            if t["secondsToDetect"] is not None and t["outcome"] == "detected":
                row["seconds"].append(t["secondsToDetect"])
            if t["recoveredMs"] is None:
                row["never_recovered"] += 1
            else:
                row["recovered_ms"].append(round(t["recoveredMs"]))
        out[box] = {fault: {**{f: v for f, v in row.items() if f not in ("via", "seconds", "recovered_ms")}, "via": dict(row["via"]),
                            "seconds_to_detect": spread(row["seconds"]), "recovered_ms": spread(row["recovered_ms"])} for fault, row in sorted(table.items())}
    return out


def hold(results_dir, jobs_dir, plans_dir, out_dir, logs_dir=None):
    results = {os.path.basename(p)[-2:]: p for p in sorted(glob.glob(os.path.join(results_dir, "a11y-worker-*")))}
    if not results:
        raise SystemExit("no a11y-worker-NN folder under %s: nothing to summarise, and nothing is written" % results_dir)
    files = {"drive_lists.json": hold_lists(results, jobs_dir, plans_dir), "drive_cancel.json": hold_cancel(results),
             "drive_late.json": hold_late(results),
             "drive_faults.json": hold_faults(results, {os.path.basename(p)[-2:]: p for p in glob.glob(os.path.join(logs_dir, "a11y-worker-*"))} if logs_dir else None)}
    for name, value in files.items():
        with open(os.path.join(out_dir, name), "w") as handle:
            json.dump(value, handle, indent=1, sort_keys=True)
            handle.write("\n")
    return sorted(files)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("baseline", "plans"):
        command = sub.add_parser(name)
        command.add_argument("--logs", required=True)
        command.add_argument("--jobs", required=True)
        command.add_argument("--out", required=True)
    sub.choices["plans"].add_argument("--pages", default=",".join(PAGES_OF_THE_DRIVE))
    summary = sub.add_parser("hold")
    summary.add_argument("--results", required=True, help="the folder with one a11y-worker-NN folder of the drive's records per box")
    summary.add_argument("--jobs", required=True)
    summary.add_argument("--plans", required=True)
    summary.add_argument("--logs", help="the folder with one a11y-worker-NN folder per box holding the add-on's record file; rechecks the trials the client did not report")
    summary.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.command == "hold":
        print("wrote " + ", ".join(hold(args.results, args.jobs, args.plans, args.out, args.logs)))
        return 0
    if args.command == "baseline":
        with open(args.out, "w") as handle:
            json.dump(baseline(args.logs, args.jobs), handle, indent=1, sort_keys=True)
            handle.write("\n")
        print("wrote " + args.out)
        return 0
    os.makedirs(args.out, exist_ok=True)
    for page, plan in plans(args.logs, args.jobs, set(args.pages.split(","))).items():
        with open(os.path.join(args.out, "plan-%s.json" % page), "w") as handle:
            json.dump(plan, handle)
    print("wrote plans for %s" % args.pages)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
