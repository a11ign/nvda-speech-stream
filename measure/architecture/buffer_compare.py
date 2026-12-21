"""Compare a one-go read of NVDA's browse-mode buffer with a key-by-key walk (A11-800, angles 2 and 3).

    python3 -I measure/architecture/buffer_compare.py RESULTS.json [--write FILE]

RESULTS.json is what `buffer_probe/drive.mjs` writes on the Windows runner. Two lists of utterances are compared as
`compare.canonical` compares them (non-empty strings and non-language commands, in order). Per page: `equal` (the same in
both), `changed` (the line is there in both but reads differently), `missing` (the walk said it, the one-go read did not)
and `extra` (the one-go read has it, the walk did not say it). Only counts and times are returned.
"""

import argparse
import difflib
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import compare  # noqa: E402  (measure/compare.py)

NVDA_FROZEN_AFTER_MS = 500.0  # NVDA's watchdog `MIN_CORE_ALIVE_TIMEOUT` (0.5 s) before it treats the main thread as possibly frozen


def utterance_keys(reprs):
    """One comparable key per utterance. An utterance that is empty after `canonical` is not an utterance."""
    keys = [compare.canonical(item) for item in reprs]
    return [key for key in keys if key]


def one_go_utterances(lines):
    """The probe's `lines` are a list per line (a line may give several sequences): flatten in order."""
    return [item for line in lines for item in line]


def classify(walk, one_go):
    """Counts of equal, changed, missing and extra between two lists of utterance keys."""
    equal = changed = missing = extra = 0
    matcher = difflib.SequenceMatcher(a=walk, b=one_go, autojunk=False)
    for tag, a0, a1, b0, b1 in matcher.get_opcodes():
        if tag == "equal":
            equal += a1 - a0
        elif tag == "replace":
            paired = min(a1 - a0, b1 - b0)
            changed += paired
            missing += (a1 - a0) - paired
            extra += (b1 - b0) - paired
        elif tag == "delete":
            missing += a1 - a0
        elif tag == "insert":
            extra += b1 - b0
    return {"equal": equal, "changed": changed, "missing": missing, "extra": extra}


def run_row(run):
    walk = utterance_keys(run["walk"]["utterances"])
    one_go = utterance_keys(one_go_utterances(run["buffer"]["lines"]))
    row = classify(walk, one_go)
    row.update({"walkUtterances": len(walk), "oneGoUtterances": len(one_go), "lines": len(run["buffer"]["lines"])})
    timings = run["buffer"].get("timings", {})
    row["oneGoMainThreadMs"] = run["buffer"].get("mainThreadRunMs")
    row["oneGoFieldsMs"] = timings.get("wholeBufferFieldsMs")
    row["oneGoSpeechMs"] = timings.get("speechForAllLinesMs")
    row["walkWallMs"] = run.get("walkWallMs")
    after = run.get("bufferAfter") or {}
    row["linesAfterWalk"] = len(after.get("lines", [])) if after else None
    row["passesNvdaFrozenLimit"] = row["oneGoMainThreadMs"] is not None and row["oneGoMainThreadMs"] < NVDA_FROZEN_AFTER_MS
    return row


def summarise(results):
    """Per page: the three runs' rows and the medians. A run that raised is counted and left out of the medians."""
    pages = {}
    for run in results["runs"]:
        page = pages.setdefault(run["page"], {"rows": [], "errors": 0})
        if "error" in run or "walk" not in run or "buffer" not in run:
            page["errors"] += 1
            continue
        page["rows"].append(run_row(run))
    for page in pages.values():
        rows = page["rows"]
        if rows:
            page["median"] = {key: statistics.median(row[key] for row in rows if row[key] is not None) for key in ("equal", "changed", "missing", "extra", "oneGoMainThreadMs", "walkWallMs") if any(row[key] is not None for row in rows)}
    return pages


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("results")
    parser.add_argument("--write")
    args = parser.parse_args(argv)
    with open(args.results, encoding="utf-8") as handle:
        summary = summarise(json.load(handle))
    text = json.dumps(summary, indent=2) + "\n"
    if args.write:
        with open(args.write, "w", encoding="utf-8") as handle:
            handle.write(text)
    sys.stdout.write(text)


if __name__ == "__main__":
    main(sys.argv[1:])
