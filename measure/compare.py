"""Compare what the add-on streamed with NVDA's own DEBUG log, and with guidepup's read-through.

Inputs are files on the machine that ran the capture; nothing here reads a network. Only derived counts leave this
module (see docs/spike-report.md): a raw log, a capture and a whole transcript never go into a commit.

    python3 -I measure/compare.py readthrough --witness DIR --logs DIR   # A11-790's own count, from the log
    python3 -I measure/compare.py stream  --stream FILE --log FILE        # stream raw against the log's Speaking lines
"""

import argparse
import ast
import difflib
import glob
import json
import re
import sys
from datetime import datetime, timezone

LOG_HEADER = re.compile(r"^(IO|DEBUG|INFO|WARNING|ERROR|DEBUGWARNING) - (\S+) \((\d\d):(\d\d):(\d\d\.\d+)\)")
COMMAND_CALL = re.compile(r"(\w+Command|CancellableSpeech)\s*\([^)]*\)")
STRING_LITERAL = re.compile(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"")
SPOKEN_WORDS = re.compile(r"\b(dot|and|plus|slash|at|comma|colon|hash|percent|dash|point)\b")


def seconds_of_day(hours, minutes, seconds):
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def strings_of(sequence_repr):
    """The strings of a `Speaking [...]` line or of a stream `raw`; speech commands are not strings."""
    text = sequence_repr.strip()
    try:
        items = ast.literal_eval(COMMAND_CALL.sub("None", text))
        return [item for item in items if isinstance(item, str)]
    except (ValueError, SyntaxError):
        return [a or b for a, b in STRING_LITERAL.findall(text)]


def phrase(strings):
    parts = [re.sub(r"\s+", " ", s.replace("\u200b", "")).strip() for s in strings]
    return ", ".join(p for p in parts if p)


def parse_log(path):
    """`speak` and `input` events of an NVDA log, with the log's UTC time of day in seconds."""
    with open(path, encoding="utf-8", errors="replace") as handle:
        lines = handle.read().split("\n")
    events, i = [], 0
    while i < len(lines):
        header = LOG_HEADER.match(lines[i])
        if not header:
            i += 1
            continue
        source = header[2]
        j = i + 1
        body = []
        while j < len(lines) and not LOG_HEADER.match(lines[j]):
            body.append(lines[j])
            j += 1
        text = "\n".join(body)
        when = seconds_of_day(header[3], header[4], header[5])
        if source == "speech.speech.speak" and text.startswith("Speaking "):
            events.append({"t": when, "kind": "speak", "raw": text[9:], "strs": strings_of(text[9:])})
        elif source.endswith("executeGesture") and text.startswith("Input:"):
            events.append({"t": when, "kind": "input", "gesture": text[6:].strip()})
        i = j
    return events


def parse_stream(path):
    """The lines of a stream file. A line that is not JSON is skipped."""
    events = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
    return events


def stream_time_of_day(events):
    """Maps each stream event's `t` to the log's UTC time of day, through the `hello` that pairs `t` with a wall clock."""
    hello = next((e for e in events if e.get("type") == "hello"), None)
    if hello is None:
        raise ValueError("a stream file without a hello cannot be put on the log's clock")
    moment = datetime.fromtimestamp(hello["wallClock"], tz=timezone.utc)
    origin = seconds_of_day(moment.hour, moment.minute, moment.second + moment.microsecond / 1e6)
    return lambda event: origin + (event["t"] - hello["t"]) / 1000.0


def normalise_raw(raw):
    return re.sub(r"\s+", " ", raw).strip()


def canonical(raw):
    """A sequence as a tuple, without its language-change commands and its empty strings.

    NVDA changes both between `pre_speech`, where the add-on takes `raw`, and the `Speaking` log line (it adds or moves
    language-change commands and drops empty strings), so a byte-for-byte comparison fails on most lines. Every non-empty
    string and every other command is kept, in order.
    """
    text = COMMAND_CALL.sub(lambda m: repr("\x00" + m.group(1)), raw.strip())
    try:
        items = ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return (normalise_raw(raw),)
    return tuple(item for item in items if item and not (isinstance(item, str) and item.startswith("\x00LangChange")))


def unmatched_indexes(length, blocks):
    covered = set()
    for first, size in blocks:
        covered.update(range(first, first + size))
    return [i for i in range(length) if i not in covered]


def match_stream_to_log(log_events, stream_events, start, end, slack=2.0):
    """Every `Speaking` line with text in [start - slack, end + slack] against the stream's `raw`, in order.

    Returns matched, missing (in the log, not in the stream) and extra (in the stream, not in the log), and `byte_equal`:
    how many matched pairs are also equal before `canonical`. Lines are compared by `canonical`, and the examples are its tuples
    (a command shows as "\\x00" and its class name). A `Speaking` line with no string in it (a sequence of commands alone) is
    not counted: nothing was said.
    """
    on_clock = stream_time_of_day(stream_events)
    wanted = [e for e in log_events if e["kind"] == "speak" and phrase(e["strs"]) and start - slack <= e["t"] <= end + slack]
    got = [e for e in stream_events if e.get("type") == "speech" and phrase(strings_of(e["raw"])) and start - slack <= on_clock(e) <= end + slack]
    left = [canonical(e["raw"]) for e in wanted]
    right = [canonical(e["raw"]) for e in got]
    blocks = [b for b in difflib.SequenceMatcher(None, left, right, autojunk=False).get_matching_blocks() if b.size]
    missing = [left[i] for i in unmatched_indexes(len(left), [(b.a, b.size) for b in blocks])]
    extra = [right[i] for i in unmatched_indexes(len(right), [(b.b, b.size) for b in blocks])]
    byte_equal = sum(normalise_raw(wanted[b.a + k]["raw"]) == normalise_raw(got[b.b + k]["raw"]) for b in blocks for k in range(b.size))
    return {"log": len(left), "stream": len(right), "matched": sum(b.size for b in blocks),
            "missing": len(missing), "extra": len(extra), "missing_examples": missing[:5], "extra_examples": extra[:5],
            "byte_equal": byte_equal}


# ---- A11-790's read-through count: first utterance of each downArrow step against the record's transcript ----

def norm(text):
    text = text.lower().replace("\u2026", "").replace("...", "")
    text = SPOKEN_WORDS.sub("", text)
    return re.sub(r"[^a-z0-9]", "", text)


def similar(a, b):
    if a == b:
        return True
    if min(len(a), len(b)) >= 12 and (a.startswith(b) or b.startswith(a)):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


def steps_of_log(events):
    steps, current = [], None
    for event in events:
        if event["kind"] == "input":
            current = {"g": event["gesture"].split(":", 1)[-1], "t": event["t"], "u": []}
            steps.append(current)
        elif current is not None:
            text = phrase(event["strs"])
            if text:
                current["u"].append({"p": text, "t": event["t"]})
    return steps


def steps_of_stream(events):
    """The same steps, read from the stream: a `gesture` (not a modifier) and the `speech` after it."""
    on_clock = stream_time_of_day(events)
    steps, current = [], None
    for event in events:
        kind = event.get("type")
        if kind == "gesture" and not event.get("isModifier"):
            current = {"g": event["key"].split(":", 1)[-1], "t": on_clock(event), "u": []}
            steps.append(current)
        elif kind == "speech" and current is not None:
            text = phrase(strings_of(event["raw"]))
            if text:
                current["u"].append({"p": text, "t": on_clock(event)})
    return steps


def align(spoken, indexes, record):
    """Exact blocks first, then a fuzzy fill inside each gap, in order. Returns {step index: record index}."""
    blocks = [b for b in difflib.SequenceMatcher(None, spoken, record, autojunk=False).get_matching_blocks() if b.size]
    matched_a, matched_b = {}, set()
    for b in blocks:
        for k in range(b.size):
            matched_a[indexes[b.a + k]] = b.b + k
            matched_b.add(b.b + k)
    starts = [(0, 0)] + [(b.a + b.size, b.b + b.size) for b in blocks]
    ends = [(b.a, b.b) for b in blocks] + [(len(spoken), len(record))]
    for (a0, b0), (a1, b1) in zip(starts, ends):
        cursor = b0
        for a in range(a0, a1):
            for jj in range(cursor, b1):
                if jj not in matched_b and similar(spoken[a], record[jj]):
                    matched_a[indexes[a]] = jj
                    matched_b.add(jj)
                    cursor = jj + 1
                    break
    return matched_a


def readthrough(steps, transcript):
    """A11-790's count for one capture. `steps` come from `steps_of_log` or `steps_of_stream`."""
    reads = [s for s in steps if s["g"] == "downArrow"]
    firsts = [norm(s["u"][0]["p"]) if s["u"] else None for s in reads]
    indexes = [i for i, a in enumerate(firsts) if a]
    spoken = [firsts[i] for i in indexes]
    record = [norm(t) for t in transcript]
    matched = align(spoken, indexes, record)
    repeat = seen_before = unexplained = 0
    for n, i in enumerate(indexes):
        if i in matched:
            continue
        if n and firsts[i] == spoken[n - 1]:
            repeat += 1
        elif firsts[i] in spoken[:n] and any(similar(firsts[i], r) for r in record):
            seen_before += 1
        else:
            unexplained += 1
    return {"steps": len(reads), "first": len(indexes), "matched": len(matched), "repeat": repeat,
            "seen_before": seen_before, "unexplained": unexplained, "silent": len(reads) - len(indexes)}


def seconds_of(iso):
    moment = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return seconds_of_day(moment.hour, moment.minute, moment.second + moment.microsecond / 1e6)


def captures(witness_dir, logs_dir):
    """Yields (port, box, capture record, log events in its window) for every finished capture of the fetched jobs."""
    logs = {}
    for manifest_path in sorted(glob.glob(witness_dir + "/*/manifest.json")):
        with open(manifest_path) as handle:
            manifest = json.load(handle)
        folder = manifest_path.rsplit("/", 1)[0]
        for capture in manifest["captures"]:
            if capture["status"] != "done":
                continue
            port = capture["page"].split(":")[-1].split("/")[0]
            with open(glob.glob(folder + "/**/" + capture["file"], recursive=True)[0]) as handle:
                record = json.load(handle)["capture"]
            box = capture["box"]
            if box not in logs:
                logs[box] = parse_log("%s/%s/final/nvda.log" % (logs_dir, box))
            lo, hi = seconds_of(capture["startedAt"]) - 2, seconds_of(capture["finishedAt"]) + 2
            yield port, box, record, [e for e in logs[box] if lo <= e["t"] <= hi]


def total_readthrough(witness_dir, logs_dir):
    rows = []
    for port, box, record, events in captures(witness_dir, logs_dir):
        row = readthrough(steps_of_log(events), record["transcript"])
        row.update(port=port, box=box.rsplit("-", 1)[-1])
        rows.append(row)
    matched = sum(r["matched"] for r in rows)
    return {"rows": rows, "matched": matched, "of": matched + sum(r["unexplained"] for r in rows)}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    through = sub.add_parser("readthrough")
    through.add_argument("--witness", required=True)
    through.add_argument("--logs", required=True)
    stream = sub.add_parser("stream")
    stream.add_argument("--stream", required=True)
    stream.add_argument("--log", required=True)
    stream.add_argument("--start", type=float, help="window start, UTC seconds of day (default: the whole stream)")
    stream.add_argument("--end", type=float)
    args = parser.parse_args(argv)
    if args.command == "readthrough":
        result = total_readthrough(args.witness, args.logs)
        print("%d of %d read-through utterances matched" % (result["matched"], result["of"]))
        return 0
    events = parse_stream(args.stream)
    on_clock = stream_time_of_day(events)
    times = [on_clock(e) for e in events if "t" in e]
    start = args.start if args.start is not None else min(times)
    end = args.end if args.end is not None else max(times)
    print(json.dumps(match_stream_to_log(parse_log(args.log), events, start, end), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
