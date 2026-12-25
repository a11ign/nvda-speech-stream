"""The "blank" line of the broken 18182, and the changes A and B, from the recordings (A11-966).

    python3 -I measure/twenty_pages/blank_line.py --jobs DIR --out measure/results/twenty_pages_blank_line.json

DIR holds the fetched jobs of the broken 18182: both backends, ours with the recording build. A is a change of one
character that the frame element gains; B is the change that puts in or takes out the "back to top" button. --out holds
no page text beyond the changed characters and, of the changed nodes, the role, name, tag, id and class.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import recordings
import repeat_comparison
import timed_comparison

FRAME_NAME, BUTTON_ID = "data.census.gov Search", "pagetop"
BLANK = "blank"
# The read-through's line that leaves the frame for the text after it, counted from 0.
LEAVING_LINE = 24


def node(control):
    return (control["docHandle"], control["node"])


def read_snapshot(record):
    return next(one["from"]["snapshot"] for _, one in recordings.read_utterances(record) if one["from"].get("snapshot"))


def changes_of(record):
    """[(the read's line that first reported it, the change)] in order."""
    steps = record.get("steps") or []
    reads = [index for index, step in enumerate(steps) if step.get("key") == recordings.READ_KEY]
    said = [(index, one) for index, step in enumerate(steps) for one in step.get("utterances") or []]
    said += [(one["afterStep"], one) for one in record.get("late") or [] if "from" in one]
    return [(sum(read < index for read in reads[:recordings.LINES]), change)
            for index, one in sorted(said, key=lambda pair: pair[0]) if reads and index >= reads[0]
            for change in recordings.buffer_of(one).get("around") or []]


def is_a(change, frame):
    """A character put into or taken out of the frame element, after its document's start."""
    return (change["removed"] + change["inserted"]).isspace() and frame["at"] < change["offset"] <= frame["at"] + 2


def is_b(change, snapshot):
    """The nodes of the button that came or went with this change, found by node ID against the snapshot."""
    known = {node(control) for control in snapshot["controls"]}
    added = [control for control in change["controls"] if node(control) not in known]
    return added if any(control["id"] == BUTTON_ID for control in added) else []


def described(control):
    return {name: control[name] for name in ("role", "name", "tag", "id", "class", "node")}


def line_times(record, snapshot):
    """Seconds from the snapshot to each read line's speech, and the cursor's offset there."""
    steps = [step for step in record["steps"] if step.get("key") == recordings.READ_KEY][:recordings.LINES]
    buffers = [recordings.buffer_of(step["utterances"][0]) for step in steps if step.get("utterances")]
    return [(round((buffer["t"] - snapshot["t"]) / 1000, 2), buffer["offset"]) for buffer in buffers]


def recording_of(record):
    snapshot = read_snapshot(record)
    frame = next(one for one in snapshot["controls"] if one["name"] == FRAME_NAME and one["role"] == "INTERNALFRAME")
    lines = line_times(record, snapshot)
    changes = changes_of(record)
    after = lambda change: round((change["t"] - snapshot["t"]) / 1000, 2)
    a_changes = [(line, change) for line, change in changes if is_a(change, frame)]
    a_first = next((one for _, one in a_changes if one["inserted"]), None)
    b_changes = [(line, change, is_b(change, snapshot)) for line, change in changes]
    b_changes = [row for row in b_changes if row[2]]
    enclosing = [described(one) for one in (a_first or {}).get("controls", [])
                 if one["at"] <= a_first["offset"] < one["end"]]
    known = {node(one) for one in snapshot["controls"]}
    return {
        "fieldsKept": len(snapshot["controls"]), "fieldsDropped": snapshot["controlsDropped"],
        "frame": [frame["at"], frame["end"]],
        "leavingPressSeconds": lines[LEAVING_LINE][0],
        "a": None if not a_first else {
            "seconds": after(a_first), "offset": a_first["offset"], "inserted": a_first["inserted"],
            "beforeLeavingPress": after(a_first) < lines[LEAVING_LINE][0],
            "cursorWhenReported": lines[a_changes[0][0]][1],
            "removedSeconds": next((after(one) for _, one in a_changes if one["removed"]), None),
            "enclosing": enclosing,
            "nodesNotInSnapshot": [described(one) for one in a_first["controls"] if node(one) not in known],
        },
        "b": {"times": len(b_changes), "firstSeconds": after(b_changes[0][1]) if b_changes else None,
              "firstCursor": lines[b_changes[0][0]][1] if b_changes else None,
              "inserted": b_changes[0][1]["inserted"] if b_changes else None,
              "nodes": [described(one) for one in b_changes[0][2]] if b_changes else []},
        "costMs": {"snapshot": snapshot["ms"], "changes": round(sum(
            (recordings.buffer_of(one).get("changeMs") or {}).get("sum", 0)
            for step in record["steps"] for one in step.get("utterances") or []), 1)},
    }


def read_seconds(diagnostics):
    """From the read's budget being set to the read-through's end."""
    at = {mark.get("event"): mark.get("atMs") for mark in diagnostics}
    start = at.get("readMode") or at.get("readBudget")
    return round((at["readThrough"] - start) / 1000, 1) if start and at.get("readThrough") else None


def captures_of(jobs_dir):
    rows = []
    for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir):
        for entry in manifest["captures"]:
            capture = timed_comparison.record_of(job_dir, entry)
            record = recordings.record_of(capture)
            rows.append({
                "job": manifest["job"], "box": entry.get("box"), "backend": manifest["body"]["screenReaderBackend"],
                "status": entry["status"],
                "blankLine": next((number for number, line in enumerate(capture.get("transcript") or []) if line == BLANK), None),
                "readSeconds": read_seconds(capture.get("diagnostics") or []),
                "recording": recording_of(record) if record else None,
            })
    return rows


def answer(rows):
    """Whether "blank" was read exactly when A came before the press that leaves the frame, over ours."""
    ours = [row for row in rows if row["recording"]]
    agree = [(row["blankLine"] is not None) == bool(row["recording"]["a"] and row["recording"]["a"]["beforeLeavingPress"])
             for row in ours]
    return {"capturesWithARecording": len(ours), "blankExactlyWhenAComesFirst": sum(agree),
            "blankRead": {backend: sum(row["blankLine"] is not None for row in rows if row["backend"] == backend)
                          for backend in timed_comparison.BACKENDS}}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    rows = captures_of(args.jobs)
    timed_comparison.write_json(args.out, {"answer": answer(rows), "captures": rows})
    print(answer(rows))


if __name__ == "__main__":
    main(sys.argv[1:])
