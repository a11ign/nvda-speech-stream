"""What the recordings of the quiet wait say (A11-969): how each wait ended, what changed during the read, and what scrolled
before each dialog opened.

    python3 -I measure/quiet_wait/summarise_recordings.py --jobs DIR --out measure/results/quiet_wait_recordings.json

DIR holds the fetched jobs of the captures of ours with the recording build. Times of updates are seconds from the buffer
refresh; times around a dialog are milliseconds before it opened. --out holds no page text but a dialog's name.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import choose_wait

recordings = choose_wait.recordings
repeat_comparison = choose_wait.repeat_comparison
timed_comparison = choose_wait.timed_comparison

BEFORE_THE_JUMP, PRESS = "shift+f", "enter"


def mark_of(capture, event):
    return next((mark for mark in capture.get("diagnostics") or [] if mark.get("event") == event), None)


def read_window(record):
    """(start, end) of the 50 lines' speech, in seconds from the refresh, or None without a refreshed read."""
    refresh = choose_wait.refresh_of(record)
    times = [recordings.buffer_of(one).get("t") for _, one in recordings.read_utterances(record)]
    times = [t for t in times if t is not None]
    if not refresh or not times:
        return None
    return tuple(round((t - refresh[1]) / 1000, 2) for t in (min(times), max(times)))


def during_the_read(record):
    """The updates of the refreshed buffer before the 50 lines and within them, and how often its text changed within them."""
    held = choose_wait.recording_of(record)
    window = read_window(record)
    if not held or not held["refreshed"] or not window:
        return {"refreshed": False, "textChangesInRead": recordings.text_changes(record)}
    start, end = window
    return {
        "refreshed": True,
        "readSeconds": [start, end],
        "updatesBeforeRead": [t for t in held["changes"] if 0 < t < start],
        "updatesInRead": [t for t in held["changes"] if start <= t <= end],
        "textChangesInRead": recordings.text_changes(record),
    }


def last_sent(steps, key, before):
    return max((step["sentAtEpochMs"] for step in steps if step.get("key") == key and step["sentAtEpochMs"] <= before),
               default=None)


def dialog_timing(opened, steps):
    """What led to one opened dialog. The jump scrolled it when the last scroll began after the last `shift+f` was sent and
    before the Enter that opened it was."""
    at = opened["atEpochMs"]
    press = last_sent(steps, PRESS, at)
    jump = None if press is None else last_sent(steps, BEFORE_THE_JUMP, press)
    scrolls = sorted(opened.get("scrolls") or [], key=lambda one: one["atEpochMs"])
    last = scrolls[-1]["atEpochMs"] if scrolls else None
    return {
        "name": opened.get("name"), "trigger": opened.get("trigger"),
        "msBefore": {"shift+f": None if jump is None else at - jump, "enter": None if press is None else at - press},
        "scrolls": [{"msBefore": at - one["atEpochMs"], "target": one["target"], "x": one["x"], "y": one["y"]}
                    for one in scrolls],
        "scrolledByTheJump": None not in (jump, last) and jump < last < press,
    }


def summary(capture):
    record = recordings.record_of(capture)
    wait, watch = mark_of(capture, "bufferQuiet"), mark_of(capture, "dialogWatch") or {}
    return {
        "ownPressAtOnce": record.get("pressAtOnce"),
        "wait": wait and {name: wait.get(name) for name in ("endedBy", "waitedMs", "changes", "lastChangeMs")},
        "rests": (mark_of(capture, "pressWalk") or {}).get("rests"),
        **during_the_read(record),
        "dialogs": [dialog_timing(one, record["steps"]) for one in watch.get("opened") or []],
    }


def summaries(jobs_dir):
    return [{"job": manifest["job"], "box": entry["box"], "page": timed_comparison.page_of(entry["page"]),
             **summary(timed_comparison.record_of(job_dir, entry))}
            for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir) for entry in manifest["captures"]]


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    rows = summaries(args.jobs)
    timed_comparison.write_json(args.out, rows)
    for row in rows:
        print(row["page"], row["ownPressAtOnce"], row["wait"] and row["wait"]["endedBy"], row.get("updatesBeforeRead"),
              row.get("updatesInRead"), row["textChangesInRead"], row["dialogs"])


if __name__ == "__main__":
    main(sys.argv[1:])
