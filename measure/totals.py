"""The totals docs/spike-report.md quotes, recomputed from measure/results/. One `name: value` line each.

    python3 -I measure/totals.py [measure/results]
"""

import json
import os
import sys


def load(folder, name):
    with open(os.path.join(folder, name + ".json")) as handle:
        return json.load(handle)


def totals(folder):
    match = load(folder, "utterance_match")
    through = load(folder, "readthrough")
    timing = load(folder, "timing")
    extra = load(folder, "extra_record")
    lines = {}
    for key in ("log", "stream", "matched", "missing", "extra", "byte_equal"):
        lines["utterances " + key] = sum(box["total"].get(key, 0) for box in match.values())
    for source in ("log", "stream"):
        matched = sum(row[source]["matched"] for rows in through.values() for row in rows)
        unexplained = sum(row[source]["unexplained"] for rows in through.values() for row in rows)
        lines["read-through %s matched" % source] = matched
        lines["read-through %s of" % source] = matched + unexplained
    for window in ("150", "250"):
        pages = [row for box in timing.values() for row in box["saving_by_page"][window].values()]
        lines["window %s guidepup s" % window] = round(sum(r["guidepup_s"] for r in pages), 1)
        lines["window %s stream s" % window] = round(sum(r["stream_s"] for r in pages), 1)
        lines["window %s saved s" % window] = round(sum(r["saved_s"] for r in pages), 1)
    lines["key steps"] = sum(box["steps"] for box in timing.values())
    lines["tab steps"] = extra["by_key"]["tab"]["steps"]
    lines["tab steps with more than one utterance"] = extra["by_key"]["tab"]["multi_steps"]
    lines["tab later utterances"] = extra["by_key"]["tab"]["later"]
    return lines


if __name__ == "__main__":
    for name, value in totals(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")).items():
        print("%s: %s" % (name, value))
