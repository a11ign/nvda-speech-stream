"""How often did guidepup 0.31.0 lose speech that NVDA said (A11-814, step 1, part A)?

    python3 -I measure/lost_speech.py --set JOBS LOGS [--set JOBS LOGS ...] --out measure/results/lost_speech.json

JOBS holds fetched capture jobs (each with a manifest.json); LOGS holds one folder per box with `final/nvda.log` (DEBUG)
and optionally `final/nvda-old.log`. Only counts and a few short examples are written. guidepup's phrase log was never
saved, so what guidepup recorded is read back from the capture's own lists, and only where a list can be tied to key steps:

- `focusOrder`: the answer to NVDA+Tab after each Tab of the tab walk (`walkPresses` gives each Tab's time).
- `transcript`: the first utterance of each downArrow of the read-through.
- the quick-navigation sweeps: deduplicated, so a step is only looked up in a pool, never aligned.

The Tab press's own speech is in no list, so it cannot be counted.
"""

import argparse
import collections
import difflib
import functools
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder from the path
import compare  # noqa: E402
import report  # noqa: E402

WAIT_S = 1.0  # guidepup's wait for the first speech of a step
PRESS_SLACK_S = 1.0  # a walk press is timed before guidepup's Control press and its 250 ms
GAP_BUCKETS_MS = ((5, "up to 5 ms"), (20, "6 to 20 ms"), (100, "21 to 100 ms"))
QUICK_NAV = frozenset("h k f g d l m t".split()) | frozenset("shift+" + key for key in "h k f g d l m t".split())
SUBSTANTIAL_LEN = 20  # screenreader-worker's SUBSTANTIAL_PHRASE_LEN
END_MESSAGE = re.compile(r"no (next|previous) ")  # NVDA's end-of-page answer, which a sweep never lists
# screenreader-worker's CONTAINER_PREFIX: a sweep keeps one entry for a line, whichever containers it was reached through.
CONTAINER_PREFIX = re.compile(r"^(?:\w[\w\s'-]*[,\s]\s*)?(?:landmark|region|banner|navigation|main|complementary|content info|form|section|article),\s*", re.IGNORECASE)
MAX_CONTAINER_DEPTH = 4
CLOSE_PAIR = GAP_BUCKETS_MS[0][1]
# NVDA logs the symbol and the record holds the name its synthesiser was given.
SYMBOL_NAMES = {"\u2190": " left arrow ", "\u2192": " right arrow ", "\u2191": " up arrow ", "\u2193": " down arrow "}
FIRST_WEIGHT, LATER_WEIGHT = 1001, 1000  # as many matches as can be, then as many first utterances
LOST = ("later_only", "nothing")  # a dropped message that shows
# A dropped line that the read-through would have skipped anyway does not show, so it belongs in the upper bound.
MAY_HIDE_A_LOSS = LOST + ("repeat",)
MAX_EXAMPLES = 8


def is_key(step):
    """A key guidepup was asked to press. Its Control press before each action is not one."""
    return step["g"] not in report.CONTROL_KEYS


def key_steps(events):
    """The key steps of a log, each with only the utterances within guidepup's wait."""
    steps = []
    for step in compare.steps_of_log(events):
        if is_key(step):
            steps.append({"g": step["g"], "t": step["t"], "u": [u for u in step["u"] if u["t"] - step["t"] <= WAIT_S]})
    return steps


def normal(phrase):
    """`compare.norm`, with arrow symbols spelled as the record spells them."""
    return compare.norm("".join(SYMBOL_NAMES.get(character, character) for character in phrase))


@functools.lru_cache(maxsize=None)
def same(said, entry):
    """`compare.similar`, after difflib's cheap upper bound: a capture makes hundreds of thousands of comparisons."""
    if said != entry and difflib.SequenceMatcher(None, said, entry).quick_ratio() < 0.85:
        return min(len(said), len(entry)) >= 12 and (said.startswith(entry) or entry.startswith(said))
    return compare.similar(said, entry)


def best_match(step, entry):
    """2 when the record holds the step's first utterance, 1 when only a later one, 0 when neither."""
    for index, utterance in enumerate(step["u"]):
        if same(normal(utterance["p"]), entry):
            return 2 if index == 0 else 1
    return 0


def align(steps, record):
    """The order-preserving pairing of steps with record entries that keeps the most matches, a first utterance
    counting a little above a later one. Returns {step index: (record index, 2 or 1)}."""
    entries = [normal(entry) for entry in record]
    scores = [[best_match(step, entry) for entry in entries] for step in steps]
    weight = {0: 0, 1: LATER_WEIGHT, 2: FIRST_WEIGHT}
    best = [[0] * (len(entries) + 1) for _ in range(len(steps) + 1)]
    for i in range(len(steps) - 1, -1, -1):
        for j in range(len(entries) - 1, -1, -1):
            paired = best[i + 1][j + 1] + weight[scores[i][j]] if scores[i][j] else 0
            best[i][j] = max(best[i + 1][j], best[i][j + 1], paired)
    pairs, i, j = {}, 0, 0
    while i < len(steps) and j < len(entries):
        if scores[i][j] and best[i][j] == best[i + 1][j + 1] + weight[scores[i][j]]:
            pairs[i] = (j, scores[i][j])
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    return pairs


def is_repeat(steps, index):
    """The read-through skips a line equal to the one before it, and a line over 20 characters it has heard at all."""
    said = steps[index]["u"][0]["p"]
    earlier = [s["u"][0]["p"] for s in steps[:index] if s["u"]]
    if earlier and normal(earlier[-1]) == normal(said):
        return True
    return len(said) > SUBSTANTIAL_LEN and normal(said) in {normal(p) for p in earlier}


def outcomes_in_order(steps, record):
    """[(step, outcome)] for the steps NVDA spoke in, against a list that keeps one entry per step, in order."""
    pairs = align(steps, record)
    found = []
    for i, step in enumerate(steps):
        if not step["u"] or not normal(step["u"][0]["p"]):
            continue
        if i in pairs:
            outcome = "first" if pairs[i][1] == 2 else "later_only"
        else:
            outcome = "repeat" if is_repeat(steps, i) else "nothing"
        found.append((step, outcome))
    return found


def dedupe_key(phrase):
    for _ in range(MAX_CONTAINER_DEPTH):
        stripped = CONTAINER_PREFIX.sub("", phrase, count=1)
        if stripped == phrase:
            break
        phrase = stripped
    return normal(phrase)


def outcomes_in_pool(steps, pool):
    """[(step, outcome)] against a deduplicated pool: a lost phrase that another step also said is not seen."""
    entries = {dedupe_key(entry) for entry in pool}
    found = []
    for step in steps:
        spoken = [dedupe_key(u["p"]) for u in step["u"]]
        if not spoken or not spoken[0] or END_MESSAGE.match(step["u"][0]["p"]):
            continue
        held = [said in entries or any(same(said, entry) for entry in entries) for said in spoken]
        found.append((step, "first" if held[0] else "later_only" if any(held) else "nothing"))
    return found


def walk_reports(steps, press_times_ms):
    """For each Tab of the recorded walk, the NVDA+Tab step that reads back where focus went."""
    tabs = [i for i, s in enumerate(steps) if s["g"] == "tab"]
    reports = []
    for press in press_times_ms:
        moment = (press / 1000.0) % 86400
        near = [i for i in tabs if 0 <= steps[i]["t"] - moment <= PRESS_SLACK_S]
        if not near:
            continue
        following = steps[near[0] + 1:near[0] + 3]
        reports += [s for s in following if s["g"] == "NVDA+tab"][:1]
    return reports


def read_through_steps(steps, transcript):
    """The run of consecutive downArrow steps that holds most of the transcript: other probes press downArrow too."""
    runs, run = [], []
    for step in steps + [{"g": None, "u": []}]:
        if step["g"] == "downArrow":
            run.append(step)
        elif run:
            runs.append(run)
            run = []
    wanted = {normal(entry) for entry in transcript}

    def held(candidate):
        return sum(bool(s["u"]) and normal(s["u"][0]["p"]) in wanted for s in candidate)

    return max(runs, key=held) if runs else []


def diagnostics_of(record, event):
    return [d for d in record.get("diagnostics", []) if d.get("event") == event]


def sweep_pool(record):
    pool = [entry for entries in record.get("structure", {}).values() for entry in entries]
    for sweep in diagnostics_of(record, "sweep"):
        pool += sweep.get("phrases", [])
        pool += [sweep[name] for name in ("nextStopPhrase", "prevStopPhrase") if sweep.get(name)]
    # The route-change probe presses `h` too, and keeps what it heard here.
    route = record.get("interaction", {}).get("routeChange") or {}
    return pool + [route[name] for name in ("headingBefore", "headingAfter") if route.get(name)]


def recorded_reports(record, steps):
    """The NVDA+Tab steps whose answer is a stop of the walk. The last press of a walk that left the page reads the
    browser, not a stop, and the walk does not record it."""
    presses = [t for mark in diagnostics_of(record, "walkPresses") for t in mark.get("pressTimes", [])]
    reports = walk_reports(steps, presses)
    left = any(mark.get("stop") == "left-page" for mark in diagnostics_of(record, "focusOrder"))
    return reports[:-1] if left else reports


def capture_outcomes(record, events):
    """{list name: [(step, outcome)]} for one capture record and the log events of its window."""
    steps = key_steps(events)
    # The first line is read in place, with no downArrow (screenreader-worker's `readFirstItem`).
    advanced = record["transcript"][1:]
    return {
        "focusOrder": outcomes_in_order(recorded_reports(record, steps), record["interaction"]["focusOrder"]),
        "transcript": outcomes_in_order(read_through_steps(steps, advanced), advanced),
        "sweeps": outcomes_in_pool([s for s in steps if s["g"] in QUICK_NAV], sweep_pool(record)),
    }


def gap_bucket(step):
    if len(step["u"]) < 2:
        return "one message"
    gap = (step["u"][1]["t"] - step["u"][0]["t"]) * 1000.0
    return next((name for limit, name in GAP_BUCKETS_MS if gap <= limit), "over 100 ms")


def add_outcomes(total, name, outcomes):
    entry = total.setdefault(name, {"spoken_steps": 0, "outcomes": collections.Counter(), "lost_by_gap": collections.Counter(),
                                    "spoken_by_gap": collections.Counter(), "examples": []})
    for step, outcome in outcomes:
        entry["spoken_steps"] += 1
        entry["outcomes"][outcome] += 1
        entry["spoken_by_gap"][gap_bucket(step)] += 1
        if outcome in LOST:
            entry["lost_by_gap"][gap_bucket(step)] += 1
            if len(entry["examples"]) < MAX_EXAMPLES:
                entry["examples"].append({"key": step["g"], "outcome": outcome, "said": [u["p"][:60] for u in step["u"][:3]]})


def add_exposure(total, steps):
    """Every key step NVDA spoke in, listed or not, by the gap between its first two messages: what a dropped chunk
    could have taken."""
    for step in steps:
        if not step["u"]:
            continue
        row = total.setdefault(step["g"], collections.Counter())
        row["spoken_steps"] += 1
        row[gap_bucket(step)] += 1


def events_of_box(folder):
    logs = []
    for name in ("nvda.log", "nvda-old.log"):
        path = os.path.join(folder, "final", name)
        if os.path.exists(path):
            logs.append(compare.parse_log(path))
    return logs


def window_events(logs, window):
    """The events of the window from whichever log file holds them: NVDA rotates its log on a restart."""
    low, high = window
    inside = [[e for e in log if low <= e["t"] < high] for log in logs]
    return max(inside, key=len) if inside else []


def aligned_totals(total):
    """Over the two lists compared in order: the losses that show, and the most there can be."""
    aligned = [total[name] for name in ("focusOrder", "transcript") if name in total]
    return {"spoken_steps": sum(entry["spoken_steps"] for entry in aligned),
            "visible_losses": sum(entry["outcomes"][outcome] for entry in aligned for outcome in LOST),
            "upper_bound": sum(entry["outcomes"][outcome] for entry in aligned for outcome in MAY_HIDE_A_LOSS)}


def measure(sets):
    """sets: [(jobs folder, logs folder)]. A capture with no log events is counted as unread, never as lossless."""
    total, exposure, captures, unread = {}, {}, 0, 0
    for jobs_dir, logs_dir in sets:
        for box, caps in report.captures_by_box(jobs_dir).items():
            logs = events_of_box(os.path.join(logs_dir, box))
            done = [c for c in caps if c["record"] is not None]
            for capture, window in zip(done, report.windows(done)):
                events = window_events(logs, window)
                if not events:
                    unread += 1
                    continue
                captures += 1
                add_exposure(exposure, key_steps(events))
                for name, outcomes in capture_outcomes(capture["record"]["capture"], events).items():
                    add_outcomes(total, name, outcomes)
    close = {key: row[CLOSE_PAIR] for key, row in sorted(exposure.items()) if row[CLOSE_PAIR]}
    return {"captures": captures, "captures_without_log": unread, "lists": total, "all_key_steps": exposure,
            "close_pair_steps": {"gap": CLOSE_PAIR, "by_key": close, "total": sum(close.values()),
                                 "spoken_steps": sum(row["spoken_steps"] for row in exposure.values())},
            "aligned_lists": aligned_totals(total)}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", nargs=2, action="append", required=True, metavar=("JOBS", "LOGS"))
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    result = measure(args.set)
    with open(args.out, "w") as handle:
        json.dump(result, handle, indent=1, sort_keys=True)
        handle.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("lists", "all_key_steps")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
