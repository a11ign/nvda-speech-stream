"""What would attributing speech by its cause change against attributing it by time (A11-814, step 1, part B)?

    python3 -I measure/attribution.py --logs DIR --jobs DIR --out measure/results/attribution.json

--logs and --jobs are those of report.py: one folder per box with `final/a11-794-stream.jsonl`, and the fetched capture
jobs. Only counts and a few short examples are written.

By time: an utterance belongs to the key before it, until the next action starts (guidepup's Control press, or the next
key). One that arrives after that press is eaten by guidepup's stop-reading loop and belongs to no step.
By cause: the add-on labels speech outside its six hooked events with the last key until `idle`, so a key trigger does
not prove the key's script spoke it. Speech the add-on triggers to a key belongs to the last gesture of that key. Speech an event triggers belongs to
this step when its key waits for browser events, else to the step before when that one does (late speech), else to none.

The recorded streams have no marker. Its stand-in is the first `settled` after the gesture, and `marker_stand_in` says how
often the key's own script spoke after it: where that happens the stand-in is not the marker.
"""

import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder from the path
import compare  # noqa: E402
import report  # noqa: E402

WAITS_FOR_EVENTS = ("tab", "enter or space", "typed text", "page load")  # the plan's table, step 6
MAX_EXAMPLES = 6


def kind_of(key):
    """The plan's kinds of key. NVDA+f5 rebuilds the buffer, the one page load a key causes in these captures."""
    base = key[len("shift+"):] if key.startswith("shift+") else key
    if key == "NVDA+f5":
        return "page load"
    if base == "tab":
        return "tab"
    if base in ("enter", "space"):
        return "enter or space"
    if base.endswith("Arrow") and "+" not in base:
        return "arrows"
    if len(base) == 1:
        return "typed text" if not base.isalpha() else "letters"
    return "NVDA commands"


def waits(step):
    return step is not None and step["kind"] in WAITS_FOR_EVENTS


def steps_of_capture(events):
    """The key steps of one capture's events, in order: each with its `settled` time and the utterances heard until the
    next key, those after the next action's Control press marked `eaten`."""
    steps, current, eaten = [], None, False
    for event in events:
        kind = event.get("type")
        if kind == "gesture" and event.get("key") in report.CONTROL_KEYS:
            eaten = True
        elif kind == "gesture" and not event.get("isModifier"):
            current = {"key": event["key"], "kind": kind_of(event["key"]), "t": event["t"], "settled": None, "u": []}
            steps.append(current)
            eaten = False
        elif current is None:
            continue
        elif kind == "settled" and current["settled"] is None:
            current["settled"] = event["t"]
        elif kind == "speech" and report.has_text(event["raw"]):
            current["u"].append({"t": event["t"], "trigger": event["trigger"], "eaten": eaten,
                                 "p": compare.phrase(compare.strings_of(event["raw"]))})
    return steps


def own_script(step, utterance):
    trigger = utterance["trigger"]
    return trigger.get("kind") == "key" and trigger.get("key") == step["key"]


def owner_by_cause(steps, index, utterance):
    """The index of the step that caused the utterance, or None when no step can be named."""
    trigger = utterance["trigger"]
    if trigger.get("kind") == "key" and trigger.get("key") not in report.CONTROL_KEYS:
        return next((i for i in range(index, -1, -1) if steps[i]["key"] == trigger.get("key")), None)
    for i in (index, index - 1):
        if i >= 0 and waits(steps[i]):
            return i
    return None


def change_of(index, utterance, cause):
    """How cause moves an utterance from where time put it; None when both agree."""
    by_time = None if utterance["eaten"] else index
    if by_time == cause:
        return None
    if by_time is None:
        return "eaten by time, given to its step by cause" if cause is not None else None
    return "given to another step" if cause is not None else "in a step by time, in none by cause"


def ends_at_marker_as_recorded(step):
    """The plan's stand-in: nothing is said after the first `settled`."""
    return step["settled"] is not None and all(u["t"] <= step["settled"] for u in step["u"])


def ends_at_marker_by_trigger(step):
    """A key that waits for no browser event, and nothing in its step but its own script's speech."""
    return not waits(step) and all(own_script(step, u) for u in step["u"])


def measure_capture(steps, total):
    """Adds one capture's counts to `total` (per kind of key) and returns its share of steps that end at the marker."""
    left, gained = set(), set()
    for index, step in enumerate(steps):
        row = total[step["kind"]]
        row["steps"] += 1
        row["utterances"] += len(step["u"])
        row["silent_steps"] += not step["u"]
        row["ends_at_marker_first_settled"] += ends_at_marker_as_recorded(step)
        row["ends_at_marker_by_trigger"] += ends_at_marker_by_trigger(step)
        row["script_speech_after_first_settled"] += sum(
            own_script(step, u) and step["settled"] is not None and u["t"] > step["settled"] for u in step["u"])
        row["script_speech"] += sum(own_script(step, u) for u in step["u"])
        for utterance in step["u"]:
            cause = owner_by_cause(steps, index, utterance)
            change = change_of(index, utterance, cause)
            if change is None:
                continue
            row["utterances " + change] += 1
            if not utterance["eaten"]:
                left.add(index)
            if cause is not None:
                gained.add(cause)
    for index in left | gained:
        total[steps[index]["kind"]]["steps_whose_set_changes"] += 1
    count = len(steps)
    return {"steps": count,
            "first_settled_share": round(sum(map(ends_at_marker_as_recorded, steps)) / count, 4) if count else None,
            "by_trigger_share": round(sum(map(ends_at_marker_by_trigger, steps)) / count, 4) if count else None}


def examples_of(steps, examples):
    for index, step in enumerate(steps):
        for utterance in step["u"]:
            cause = owner_by_cause(steps, index, utterance)
            change = change_of(index, utterance, cause)
            if change and len(examples) < MAX_EXAMPLES:
                examples.append({"key": step["key"], "change": change, "said": utterance["p"][:60],
                                 "caused_by": None if cause is None else steps[cause]["key"]})


def captures_of_box(logs_dir, box, caps):
    """(page, events) for each finished capture: the stream's events inside the capture's window."""
    stream = compare.parse_stream(os.path.join(logs_dir, box, "final", "a11-794-stream.jsonl"))
    done = [c for c in caps if c["status"] == "done"]
    sessions = report.split_sessions(stream)
    for session, mine in zip(sessions, report.captures_of_session(sessions, done)):
        on_clock = compare.stream_time_of_day(session)
        for capture, (low, high) in zip(mine, report.windows(mine)):
            yield capture["page"], [e for e in session if "t" in e and low <= on_clock(e) < high]


def measure(logs_dir, jobs_dir):
    total = collections.defaultdict(collections.Counter)
    captures, examples = [], []
    for box, caps in sorted(report.captures_by_box(jobs_dir).items()):
        for page, events in captures_of_box(logs_dir, box, caps):
            steps = steps_of_capture(events)
            captures.append(dict(measure_capture(steps, total), page=page, box=box[-2:]))
            examples_of(steps, examples)
    return {"by_kind": {kind: dict(row) for kind, row in sorted(total.items())}, "captures": captures, "examples": examples}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--logs", required=True)
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    result = measure(args.logs, args.jobs)
    with open(args.out, "w") as handle:
        json.dump(result, handle, indent=1, sort_keys=True)
        handle.write("\n")
    print("wrote %s: %d captures" % (args.out, len(result["captures"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
