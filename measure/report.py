"""The measurements of docs/spike-report.md, from the files a hold left on the machine that ran it.

    python3 -I measure/report.py --logs DIR --jobs DIR --gate DIR [--debug-only DIR] --out measure/results

--logs holds one folder per box, each with `final/nvda.log`, `final/nvda-old.log` (optional) and `final/a11-794-stream.jsonl`.
--jobs holds the fetched capture jobs (each with a manifest.json); --gate holds the fetched job to compare the captures with.
Only counts, times and a few short examples are written to --out. Nothing here reads a network, and no raw log, capture or
address is copied.
"""

import argparse
import bisect
import collections
import difflib
import glob
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder from the path
import compare  # noqa: E402

SETTLE_WINDOWS_MS = (0, 50, 100, 150, 250, 500)
ADDRESS = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}")  # a box or a server address never reaches a result file
SAVING_WINDOWS_MS = (150, 250, 500)
SILENT_WAIT_MS = 1000.0  # guidepup's speech-quiet wait, paid by a step that says nothing
STEP_CAP_MS = 1500.0  # events this long after a key are not part of its step
CONTROL_KEYS = ("leftControl", "rightControl", "control")  # what guidepup presses before every action
VOLATILE = {"capturedAt", "diagnostics", "environment", "url"}


# ---- reading the files ----

def split_sessions(events):
    """A stream file holds one session per `hello`: the add-on starts again with NVDA."""
    starts = [i for i, e in enumerate(events) if e.get("type") == "hello"] + [len(events)]
    return [events[starts[k]:starts[k + 1]] for k in range(len(starts) - 1)]


def load_box(folder):
    final = os.path.join(folder, "final")
    logs = {}
    for name in ("nvda.log", "nvda-old.log"):
        path = os.path.join(final, name)
        if os.path.exists(path):
            logs[name] = compare.parse_log(path)
    return logs, split_sessions(compare.parse_stream(os.path.join(final, "a11-794-stream.jsonl")))


def captures_by_box(jobs_dir):
    out = collections.defaultdict(list)
    for manifest_path in sorted(glob.glob(jobs_dir + "/*/manifest.json")):
        with open(manifest_path) as handle:
            manifest = json.load(handle)
        folder = os.path.dirname(manifest_path)
        for capture in manifest["captures"]:
            record = None
            matches = glob.glob(folder + "/**/" + capture["file"], recursive=True)
            if capture["status"] == "done" and matches:
                with open(matches[0]) as handle:
                    record = json.load(handle)
            out[capture["box"]].append({
                "page": capture["page"].split(":")[-1].split("/")[0], "status": capture["status"],
                "start": compare.seconds_of(capture["startedAt"]), "end": compare.seconds_of(capture["finishedAt"]),
                "record": record, "job": manifest["job"], "error": capture.get("error"),
            })
    for caps in out.values():
        caps.sort(key=lambda c: c["start"])
    return out


def windows(caps):
    """Disjoint [lo, hi) windows, one per capture, in the log's clock. The first reaches 5 s back, the last 2 s on."""
    result = []
    for i, cap in enumerate(caps):
        lo = cap["start"] - 5.0 if i == 0 else cap["start"]
        hi = caps[i + 1]["start"] if i + 1 < len(caps) else cap["end"] + 2.0
        result.append((lo, hi))
    return result


def window_of(wins, moment):
    k = bisect.bisect_right([w[0] for w in wins], moment) - 1
    return k if 0 <= k < len(wins) and moment < wins[k][1] else None


# ---- utterance match: the stream's `raw` against the log's `Speaking` lines ----

def has_text(raw):
    return bool(compare.phrase(compare.strings_of(raw)))


def pair_up(left, right):
    """Order-preserving pairs between two lists of hashables. Returns {left index: right index}."""
    blocks = [b for b in difflib.SequenceMatcher(None, left, right, autojunk=False).get_matching_blocks() if b.size]
    return {b.a + k: b.b + k for b in blocks for k in range(b.size)}


def captures_of_session(sessions, caps):
    """Each finished capture goes to the session it overlaps most: NVDA restarts between captures, and a capture
    that starts a moment before the new session still belongs to it."""
    spans = []
    for session in sessions:
        on_clock = compare.stream_time_of_day(session)
        times = [on_clock(e) for e in session if "t" in e]
        spans.append((min(times), max(times)))
    mine = [[] for _ in sessions]
    for cap in caps:
        if cap["status"] != "done":
            continue
        overlap = [max(0.0, min(cap["end"] + 2.0, hi) - max(cap["start"] - 2.0, lo)) for lo, hi in spans]
        if max(overlap) > 0:
            mine[overlap.index(max(overlap))].append(cap)
    return mine


def match_session(log_events, session, wins, caps):
    on_clock = compare.stream_time_of_day(session)
    lo, hi = wins[0][0], wins[-1][1]
    wanted = [e for e in log_events if e["kind"] == "speak" and compare.phrase(e["strs"]) and lo <= e["t"] < hi]
    got = [e for e in session if e.get("type") == "speech" and has_text(e["raw"]) and lo <= on_clock(e) < hi]
    pairs = pair_up([compare.canonical(e["raw"]) for e in wanted], [compare.canonical(e["raw"]) for e in got])
    rows = collections.defaultdict(lambda: collections.Counter())
    for i, e in enumerate(wanted):
        k = window_of(wins, e["t"])
        rows[k]["log"] += 1
        if i in pairs:
            rows[k]["matched"] += 1
            rows[k]["byte_equal"] += compare.normalise_raw(e["raw"]) == compare.normalise_raw(got[pairs[i]]["raw"])
        else:
            rows[k]["missing"] += 1
    matched_right = set(pairs.values())
    for j, e in enumerate(got):
        k = window_of(wins, on_clock(e))
        rows[k]["stream"] += 1
        if j not in matched_right:
            rows[k]["extra"] += 1
    offsets = [on_clock(got[j]) - wanted[i]["t"] for i, j in pairs.items()]
    return rows, offsets, [wanted[i]["raw"][:120] for i in range(len(wanted)) if i not in pairs][:3]


def choose_log(logs, session, wins):
    """The log that holds the session's utterances: the one with the most `Speaking` lines in the session's window."""
    best, best_n = None, -1
    for name, events in logs.items():
        n = sum(1 for e in events if e["kind"] == "speak" and wins[0][0] <= e["t"] < wins[-1][1])
        if n > best_n:
            best, best_n = name, n
    return best


def utterance_match(box_data, caps_by_box):
    result = {}
    for box, (logs, sessions) in box_data.items():
        caps = caps_by_box[box]
        total = collections.Counter()
        per_capture, offsets, examples = [], [], []
        for session, mine in zip(sessions, captures_of_session(sessions, caps)):
            if not mine:
                continue
            wins = windows(mine)
            name = choose_log(logs, session, wins)
            rows, offs, miss = match_session(logs[name], session, wins, mine)
            offsets += offs
            examples += miss
            for k, cap in enumerate(mine):
                row = rows.get(k, collections.Counter())
                per_capture.append({"page": cap["page"], "log": row["log"], "stream": row["stream"], "matched": row["matched"],
                                    "missing": row["missing"], "extra": row["extra"], "byte_equal": row["byte_equal"]})
                total.update(row)
        result[box] = {"captures": per_capture, "total": dict(total), "clock_offset_ms": clock_summary(offsets), "missing_examples": examples[:3]}
    return result


def clock_summary(offsets):
    if not offsets:
        return None
    ms = [o * 1000.0 for o in offsets]
    return {"median": round(statistics.median(ms), 1), "p95": round(sorted(ms)[int(0.95 * (len(ms) - 1))], 1), "max": round(max(ms), 1)}


# ---- steps: a key, and what NVDA said until the next gesture ----

def steps_of(session):
    on_clock = compare.stream_time_of_day(session)
    steps = []
    for i, e in enumerate(session):
        if e.get("type") != "gesture" or e.get("isModifier"):
            continue
        control = None
        for x in reversed(session[max(0, i - 12):i]):
            if x.get("type") == "gesture" and not x.get("isModifier"):
                break
            if x.get("type") == "gesture" and x["key"] in CONTROL_KEYS and e["t"] - x["t"] <= 1000.0:
                control = x
                break
        step = {"key": e["key"], "t": e["t"], "clock": on_clock(e), "seq": e["seq"], "speech": [], "settled": [], "idle": None,
                "control_gap": (e["t"] - control["t"]) if control is not None else None}
        for x in session[i + 1:]:
            if x.get("type") == "gesture" or x["t"] - e["t"] > STEP_CAP_MS:
                break
            if x["type"] == "speech" and has_text(x["raw"]):
                step["speech"].append(x)
            elif x["type"] == "settled":
                step["settled"].append(x["t"])
            elif x["type"] == "idle" and step["idle"] is None:
                step["idle"] = x["t"]
        steps.append(step)
    return steps


def idle_with_window(step, window_ms):
    """When `idle` would fire for this step with a given settle window, and which of its utterances come after it."""
    if not step["settled"]:
        return None, []
    last = step["settled"][0]
    events = sorted([(s["t"], "speech", s) for s in step["speech"]] + [(t, "settled", None) for t in step["settled"][1:]], key=lambda x: x[0])
    late = []
    firing = None
    for moment, kind, payload in events:
        if firing is None and moment - last <= window_ms:
            last = max(last, moment)
        else:
            firing = last + window_ms if firing is None else firing
            if kind == "speech":
                late.append(payload)
    return (firing if firing is not None else last + window_ms) - step["t"], late


def guidepup_floor_ms(step):
    """What guidepup spends on a step at the least: Control to the key, then the first utterance, or its 1 s wait if silent."""
    return step["control_gap"] + (step["speech"][0]["t"] - step["t"] if step["speech"] else SILENT_WAIT_MS)


def percentile(values, share):
    return sorted(values)[int(share * (len(values) - 1))]


def window_summary(steps, window_ms):
    """The time to `idle` under one settle window, and the utterances that arrive after it."""
    spoken, silent, late_by_key = [], [], collections.Counter()
    for step in steps:
        took, lates = idle_with_window(step, window_ms)
        if took is None:
            continue
        if lates:
            late_by_key[step["key"]] += len(lates)
        (spoken if step["speech"] else silent).append(took)
    mean = lambda values: round(statistics.mean(values), 1) if values else None  # noqa: E731
    return {"spoken_steps": len(spoken), "silent_steps": len(silent), "late_utterances": sum(late_by_key.values()),
            "late_by_key": dict(late_by_key.most_common(6)), "spoken_mean_ms": mean(spoken), "silent_mean_ms": mean(silent)}


def saving_by_page(paired, window_ms):
    """Per page: guidepup's floor against the stream's time to `idle`, in seconds."""
    per_page = collections.defaultdict(collections.Counter)
    for step in paired:
        took, _ = idle_with_window(step, window_ms)
        if took is None:
            continue
        row = per_page[step["page"]]
        row["steps"] += 1
        row["silent"] += not step["speech"]
        row["guidepup_ms"] += guidepup_floor_ms(step)
        row["stream_ms"] += took
    return {page: {"steps": r["steps"], "silent": r["silent"], "guidepup_s": round(r["guidepup_ms"] / 1000.0, 1),
                   "stream_s": round(r["stream_ms"] / 1000.0, 1), "saved_s": round((r["guidepup_ms"] - r["stream_ms"]) / 1000.0, 1)}
            for page, r in sorted(per_page.items())}


def timing_of_box(steps):
    paired = [s for s in steps if s["control_gap"] is not None]
    first = [s["speech"][0]["t"] - s["t"] for s in steps if s["speech"]]
    gaps = [s["control_gap"] for s in paired]
    spoken = [guidepup_floor_ms(s) for s in paired if s["speech"]]
    silent = [guidepup_floor_ms(s) for s in paired if not s["speech"]]
    return {"steps": len(steps), "paired_steps": len(paired),
            "control_to_key_ms": {"median": round(statistics.median(gaps), 1), "p90": round(percentile(gaps, 0.9), 1)},
            "key_to_first_utterance_ms": {"median": round(statistics.median(first), 1), "p90": round(percentile(first, 0.9), 1), "max": round(max(first), 1)},
            "guidepup_floor_spoken_mean_ms": round(statistics.mean(spoken), 1),
            "guidepup_floor_silent_mean_ms": round(statistics.mean(silent), 1) if silent else None,
            "floor_steps": {"spoken": len(spoken), "silent": len(silent)},
            "by_window": {w: window_summary(steps, w) for w in SETTLE_WINDOWS_MS},
            "saving_by_page": {w: saving_by_page(paired, w) for w in SAVING_WINDOWS_MS}}


def timing(box_steps):
    """Per box: key steps with their guidepup floor and the time to `idle` under each settle window."""
    return {box: timing_of_box(steps) for box, steps in box_steps.items()}


# ---- what the stream records that guidepup does not ----

def extra_record(box_steps, box_sessions):
    per_key = collections.defaultdict(lambda: collections.Counter())
    examples, ms = [], []
    how = collections.Counter()
    for box, steps in box_steps.items():
        for s in steps:
            n = len(s["speech"])
            per_key[s["key"]]["steps"] += 1
            per_key[s["key"]]["utterances"] += n
            per_key[s["key"]]["later"] += max(0, n - 1)
            per_key[s["key"]]["multi_steps"] += n > 1
            per_key[s["key"]]["silent"] += n == 0
            if n >= 3 and s["key"] == "tab" and len(examples) < 4:
                examples.append({"key": s["key"], "utterances": [compare.phrase(compare.strings_of(x["raw"]))[:80] for x in s["speech"]]})
    for sessions in box_sessions.values():
        for session in sessions:
            for e in session:
                if e.get("type") == "speech":
                    how[e["source"].get("how")] += 1
                    if "ms" in e["source"]:
                        ms.append(e["source"]["ms"])
    total_how = sum(how.values())
    ms.sort()
    return {"by_key": {k: dict(v) for k, v in sorted(per_key.items(), key=lambda kv: -kv[1]["steps"])[:8]},
            "source_how": {k: {"n": v, "share": round(v / total_how, 4)} for k, v in how.items()},
            "source_read_ms": {"mean": round(statistics.mean(ms), 3), "p95": ms[int(0.95 * (len(ms) - 1))], "max": ms[-1], "sum_s": round(sum(ms) / 1000.0, 2), "n": len(ms)},
            "tab_examples": examples}


# ---- the read-through count, A11-790's way, from the log and from the stream ----

def readthrough_figures(box_data, caps_by_box):
    out = {}
    for box, (logs, sessions) in box_data.items():
        rows = []
        for session, mine in zip(sessions, captures_of_session(sessions, caps_by_box[box])):
            if not mine:
                continue
            on_clock = compare.stream_time_of_day(session)
            wins = windows(mine)
            log = logs[choose_log(logs, session, wins)]
            for k, cap in enumerate(mine):
                lo, hi = wins[k]
                transcript = cap["record"]["capture"]["transcript"]
                from_log = compare.readthrough(compare.steps_of_log([e for e in log if lo <= e["t"] < hi]), transcript)
                from_stream = compare.readthrough(compare.steps_of_stream([session[0]] + [e for e in session[1:] if e["type"] in ("gesture", "speech") and lo <= on_clock(e) < hi]), transcript)
                rows.append({"page": cap["page"], "log": from_log, "stream": from_stream})
        out[box] = rows
    return out


# ---- did the add-on change the capture? ----

def list_paths(node, path=()):
    if isinstance(node, list):
        yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            if key not in VOLATILE:
                yield from list_paths(value, path + (key,))


def lists_of(record):
    return {".".join(p): v for p, v in list_paths(record["capture"])}


def done_records(directory):
    """{port: [capture record, ...]} for every finished capture of the fetched jobs under `directory`."""
    found = collections.defaultdict(list)
    for manifest_path in sorted(glob.glob(directory + "/*/manifest.json")):
        with open(manifest_path) as handle:
            manifest = json.load(handle)
        for capture in manifest["captures"]:
            if capture["status"] != "done":
                continue
            matches = glob.glob(os.path.dirname(manifest_path) + "/**/" + capture["file"], recursive=True)
            with open(matches[0]) as handle:
                found[capture["page"].split(":")[-1].split("/")[0]].append(json.load(handle))
    return found


def differing(a, b):
    """The list paths whose contents differ. An absent list and an empty one are the same."""
    return [k for k in sorted(set(a) | set(b)) if (a.get(k) or []) != (b.get(k) or [])]


def capture_difference(caps_by_box, gate_dir, debug_only_dir=None):
    """Each capture list by list against the same page in a job run without the add-on.

    `beyond_noise` is what differs from the first gate pass and did not differ between the gate's own two passes.
    `explained_by_debug` is the part of that which a capture made with DEBUG logging and no add-on (A11-790's) also shows.
    """
    gate = done_records(gate_dir)
    debug_only = done_records(debug_only_dir) if debug_only_dir else {}
    rows = []
    for box, caps in caps_by_box.items():
        for cap in caps:
            if cap["record"] is None:
                rows.append({"page": cap["page"], "box": box[-2:], "status": cap["status"], "compared": False})
                continue
            base = gate.get(cap["page"], [])
            row = {"page": cap["page"], "box": box[-2:], "status": "done", "gate_passes": len(base)}
            if not base:
                row["compared"] = False
                rows.append(row)
                continue
            ours, ref = lists_of(cap["record"]), lists_of(base[0])
            row.update(compared=True, lists=len(set(ours) | set(ref)), differing=differing(ours, ref))
            noise = differing(ref, lists_of(base[1])) if len(base) > 1 else []
            row["gate_pass_to_pass_differing"] = noise
            row["beyond_noise"] = [k for k in row["differing"] if k not in noise]
            if debug_only.get(cap["page"]):
                witness = lists_of(debug_only[cap["page"]][0])
                row["explained_by_debug"] = [k for k in row["beyond_noise"] if (ours.get(k) or []) == (witness.get(k) or [])]
            rows.append(row)
    return rows


# ---- failures, restarts and gaps ----

def never_idle(session):
    """Key steps with no `idle` at or past their own gesture before the next key (the client's rule for ending a step)."""
    keys = [i for i, e in enumerate(session) if e.get("type") == "gesture" and not e.get("isModifier")]
    count = 0
    for first, after in zip(keys, keys[1:] + [len(session)]):
        seq = session[first]["seq"]
        count += not any(e["type"] == "idle" and e["after"] >= seq for e in session[first:after])
    return count


def resilience(box_data, caps_by_box, box_steps):
    out = {}
    for box, (logs, sessions) in box_data.items():
        info = {"sessions": len(sessions), "events": sum(len(s) for s in sessions), "dropped_events": 0, "error_events": 0,
                "seq_gaps": 0, "heartbeat_max_gap_ms": 0.0, "failed_captures": [c["page"] for c in caps_by_box[box] if c["status"] != "done"],
                "failed_reasons": [ADDRESS.sub("<host>", str(c["error"]))[:90] for c in caps_by_box[box] if c["status"] != "done"]}
        for session in sessions:
            seqs = [e["seq"] for e in session]
            info["seq_gaps"] += sum(1 for a, b in zip(seqs, seqs[1:]) if b != a + 1)
            info["dropped_events"] += sum(e["count"] for e in session if e["type"] == "dropped")
            info["error_events"] += sum(1 for e in session if e["type"] == "error")
            beats = [e["t"] for e in session if e["type"] in ("heartbeat", "idle", "speech", "gesture", "settled", "cancel", "audioDone")]
            gaps = [b - a for a, b in zip(beats, beats[1:])]
            info["heartbeat_max_gap_ms"] = max(info["heartbeat_max_gap_ms"], round(max(gaps), 1) if gaps else 0.0)
        steps = box_steps[box]
        info["key_steps"] = len(steps)
        # a step is ended by an `idle` before the next key, or by the first idle after it (the client's rule)
        info["steps_without_own_idle"] = sum(1 for s in steps if s["idle"] is None)
        info["steps_never_idle_before_next_key"] = sum(never_idle(session) for session in sessions)
        out[box] = info
    return out


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--logs", required=True)
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--gate", required=True)
    parser.add_argument("--debug-only", help="fetched jobs made with DEBUG logging and no add-on, for the pages that differ")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    caps_by_box = captures_by_box(args.jobs)
    box_data = {box: load_box(os.path.join(args.logs, box)) for box in caps_by_box}
    box_sessions = {box: data[1] for box, data in box_data.items()}
    box_steps = {}
    for box, sessions in box_sessions.items():
        steps = []
        done = [c for c in caps_by_box[box] if c["status"] == "done"]
        wins = windows(done)
        for session in sessions:
            for s in steps_of(session):
                k = window_of(wins, s["clock"])
                if k is not None:
                    s["page"] = done[k]["page"]
                    steps.append(s)
        box_steps[box] = steps
    results = {
        "utterance_match": utterance_match(box_data, caps_by_box),
        "readthrough": readthrough_figures(box_data, caps_by_box),
        "timing": timing(box_steps),
        "extra_record": extra_record(box_steps, box_sessions),
        "capture_difference": capture_difference(caps_by_box, args.gate, args.debug_only),
        "resilience": resilience(box_data, caps_by_box, box_steps),
    }
    os.makedirs(args.out, exist_ok=True)
    for name, value in results.items():
        with open(os.path.join(args.out, name + ".json"), "w") as handle:
            json.dump(value, handle, indent=1, sort_keys=True)
            handle.write("\n")
    print("wrote %s to %s" % (", ".join(sorted(results)), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
