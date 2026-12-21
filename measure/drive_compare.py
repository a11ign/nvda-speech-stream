"""The client drive's comparison script (A11-799).

It does three things, all from files on the machine that ran a hold; nothing here reads a network, and only derived counts
leave it (the repository is public: no address, raw log, key recording, capture or whole transcript).

    python3 -I measure/drive_compare.py baseline --logs DIR --jobs DIR --out FILE
        Rebuild each capture's lists from A11-794's saved stream, compare them with guidepup's own capture of the same page
        from the same run, and count the late utterances per page and key at the policy's 250 ms. This is the script's own
        error: a difference found later between the client's lists and guidepup's can only be blamed on the client beyond it.
    python3 -I measure/drive_compare.py plans --logs DIR --jobs DIR --pages 18117,18182 --out DIR
        The keys guidepup pressed on each page, in parts, for the drive's replay mode. These are a key recording: they stay in
        the ticket's evidence folder and go to the boxes, and are never committed.
"""

import argparse
import collections
import difflib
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


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("baseline", "plans"):
        command = sub.add_parser(name)
        command.add_argument("--logs", required=True)
        command.add_argument("--jobs", required=True)
        command.add_argument("--out", required=True)
    sub.choices["plans"].add_argument("--pages", default=",".join(PAGES_OF_THE_DRIVE))
    args = parser.parse_args(argv)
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
