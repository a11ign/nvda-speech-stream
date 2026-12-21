"""The totals docs/client-drive-report.md quotes, recomputed from measure/results/drive_*.json. One `name: value` line each.

    python3 -I measure/drive_totals.py [measure/results]
"""

import json
import os
import sys

LATE_PAGES = ("18146", "18148", "18160", "18182")
FAULTS = ("kill", "restart", "cut", "stall", "suspend-before-key", "suspend-on-gesture", "suspend-after-utterance")


def load(folder, name):
    with open(os.path.join(folder, name + ".json")) as handle:
        return json.load(handle)


def totals(folder):
    lists, cancel, late, faults = (load(folder, n) for n in ("drive_lists", "drive_cancel", "drive_late", "drive_faults"))
    lines = {}
    for name, row in sorted(lists.items()):
        page = name.split("@")[0]
        lines["replay %s steps run" % page] = row["steps_run"]
        lines["replay %s steps planned" % page] = row["steps_planned"]
        lines["replay %s read-through matched" % page] = row["read_through"]["matched"]
        lines["replay %s read-through of" % page] = row["read_through"]["of"]
    for way in ("client", "sendinput", "none"):
        rows = [r for box in cancel.values() for key, r in box.items() if key.endswith("/" + way)]
        lines["cancel %s trials" % way] = sum(r["trials"] for r in rows)
        lines["cancel %s cancelled" % way] = sum(r["cancelled"] for r in rows)
        lines["cancel %s before new speech" % way] = sum(r["before_new_speech"] for r in rows)
        lines["cancel %s after new speech" % way] = sum(r["after_new_speech"] for r in rows)
    for page in LATE_PAGES:
        row = next(v for k, v in late.items() if k.startswith(page + "@"))
        lines["late %s steps" % page] = row["steps"]
        lines["late %s utterances" % page] = row["late_utterances"]
        lines["late %s tab steps" % page] = row["by_key"]["tab"]["steps"]
        lines["late %s tab steps with a late utterance" % page] = row["by_key"]["tab"]["steps_with_late"]
    lines["late utterances on keys other than tab"] = sum(r["late_utterances"] for row in late.values() for k, r in row["by_key"].items() if k != "tab")
    lines["steps on keys other than tab or NVDA+tab"] = sum(r["steps"] for row in late.values() for k, r in row["by_key"].items() if k not in ("tab", "NVDA+tab"))
    for fault in FAULTS:
        rows = [box[fault] for box in faults.values() if fault in box]
        for field in ("trials", "detected", "silent", "uncounted", "checked_cut_off", "checked_finished_before_the_fault"):
            lines["fault %s %s" % (fault, field)] = sum(r[field] for r in rows)
    return lines


def main(argv):
    folder = argv[0] if argv else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
    for name, value in totals(folder).items():
        print("%s: %s" % (name, value))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
