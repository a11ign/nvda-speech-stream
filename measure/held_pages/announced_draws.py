"""Do our NVDA and guidepup draw `routeChange.announced` alike on five pages? (A11-1035)

    python3 -I measure/held_pages/announced_draws.py design --boxes NAME [NAME ...] --serve serve.json --out FILE
        [--ticket KEY] [--worker VERSION] [--trial-core SHA] [--ports PORT [PORT ...]]
    python3 -I measure/held_pages/announced_draws.py judge --design FILE --jobs DIR --out FILE [--detail FILE]

`design` lays out one pair (a capture by each reader, back to back) for each page on each of 8 boxes. The ticket, release,
trial core and pages default to A11-1035's; A11-1041 names its own. `judge` reads the fetched jobs, one capture each, takes
the pages from the design, and applies RULE. --out holds no page text: a value that is not one of KEPT is written as
`text A`, `text B` and so on, per page. --detail holds the words and is never committed.
"""

import argparse
import collections
import fractions
import itertools
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forty_pages

repeat_comparison = forty_pages.repeat_comparison
timed_comparison = forty_pages.timed_comparison
READERS = forty_pages.BACKENDS

TICKET = "A11-1035"
WORKER = "0.30.25"
TRIAL_CORE = "bec407aaf5a0923bccb845ffa3b05acccd55d080"
PORTS = (18114, 18122, 18123, 18157, 18176)
PAIRS_A_PAGE = 8
FEWEST_BOXES = 8
MOST_BOXES = 10
NEVER = tuple("a11y-worker-%d" % number for number in (2, 3, 4, 5))
CUT = 60
# NVDA's own words that the ticket quotes, and Edge's notification: the only values written as they are.
KEPT = ("", "Loading page", "Loading complete", "visited")
POOLED_ABOVE = fractions.Fraction(5, 100)
PAGE_BELOW = fractions.Fraction(1, 100)
FEWEST_VALUES = 6
EIGHT_DESIGN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "held_pages_eight_design.json")
NOT_GIVEN = "not given"

RULE = [
    "The value is the recorded `announced`, cut to its first 60 characters. An empty string is a value. A capture with no "
    "`announced` (probe skipped or in error), or one that failed or was void, gives no value.",
    "Page test: Fisher's exact test, two-sided, on the table reader by value with as many columns as there are values. p "
    "is the sum of the probabilities of every table with the same margins that is no more probable than the observed one.",
    "Pooled test: the statistic is the sum over pages and values of (guidepup's count - ours)^2 / (both counts). The two "
    "readers are swapped within each pair, so within page and box. All swaps are counted exactly, page by page, and the "
    "five distributions combined. A pair with one value missing is left out of this test and stays in the page test.",
    "Answer: `same draw` when the pooled p is above 0.05 and no page's p is below 0.01. Otherwise `differs`, naming each "
    "page below 0.01. If there is none, say `no single page below 0.01` and name the page that adds most to the statistic.",
    "Too few: a page with fewer than 6 values from either reader is named as `too few` beside the answer.",
    "Fixed second reading: the same two tests with timed-out activations taken out as no value. It does not change the "
    "answer. If it would give another one, the answer line says so.",
]


def turns_of(queues, ports=PORTS):
    """{box: the reader that goes first in each of its pairs}. Each page has guidepup first in half of its pairs, and the
    first reader changes from pair to pair down a box's queue, broken as few times as that balance allows."""
    half = PAIRS_A_PAGE // 2
    # {(guidepup's first turns of each page, the box's last first reader): (breaks, the first readers so far)}
    best = {((0,) * len(ports), None): (0, ())}
    for queue in queues.values():
        for turn, port in enumerate(queue):
            found = {}
            for ((firsts, last), (breaks, chosen)), reader in itertools.product(best.items(), READERS):
                counts = list(firsts)
                counts[ports.index(port)] += reader == READERS[0]
                key, cost = (tuple(counts), reader), breaks + (turn > 0 and reader == last)
                if max(counts) <= half and (key not in found or cost < found[key][0]):
                    found[key] = (cost, chosen + (reader,))
            best = found
    ends = [end for (firsts, _), end in best.items() if firsts == (half,) * len(ports)]
    if not ends:
        raise ValueError("no turns give every page %d first turns of each reader" % half)
    chosen = iter(min(ends)[1])
    return {box: [next(chosen) for _ in queue] for box, queue in queues.items()}


def layout(boxes, ports=PORTS):
    """The pairs, 8 a page, in the order they are submitted: every box's first pair, then every box's second, and so on."""
    if len(set(boxes)) != len(boxes) or not FEWEST_BOXES <= len(boxes) <= MOST_BOXES:
        raise ValueError("%d to %d different boxes, not %s" % (FEWEST_BOXES, MOST_BOXES, boxes))
    if set(boxes) & set(NEVER):
        raise ValueError("never %s" % ", ".join(sorted(set(boxes) & set(NEVER))))
    pages_of = collections.defaultdict(set)
    # Each page takes the next 8 boxes round the list, so no box has it twice and the boxes' loads differ by one at most.
    for place in range(len(ports) * PAIRS_A_PAGE):
        pages_of[boxes[place % len(boxes)]].add(ports[place // PAIRS_A_PAGE])
    # The page order is rotated from box to box.
    queues = {box: sorted(pages_of[box], key=lambda port: (ports.index(port) - number) % len(ports))
              for number, box in enumerate(boxes)}
    firsts = turns_of(queues, ports)
    pairs = []
    for turn in range(max(len(queue) for queue in queues.values())):
        for box in boxes:
            if turn < len(queues[box]):
                pairs.append({"box": box, "port": queues[box][turn], "turn": turn + 1, "first": firsts[box][turn]})
    return pairs


def design(boxes, serve, held, ticket=TICKET, worker=WORKER, trial_core=TRIAL_CORE, ports=PORTS):
    """The design file. It refuses a page served otherwise than A11-1033's design had it."""
    served = {row["port"]: row for row in serve["pages"]}
    known = {row["port"]: row for row in held["pages"]}
    for port in ports:
        if served[port]["served"] != known[port]["served"]:
            raise ValueError("page %d is not served as A11-1033's design had it" % port)
    return {"ticket": ticket, "worker": worker, "trialCore": trial_core, "comparedBuild": held["comparedBuild"],
            "body": held["body"], "pages": [{name: known[port][name] for name in ("port", "served", "url")} for port in ports],
            "boxes": list(boxes), "pairs": layout(boxes, ports), "rule": RULE}


def port_of(page):
    return int(page.split("/")[0])


def ports_of(design_file):
    return tuple(row["port"] for row in design_file["pages"])


def route_cause(record):
    """Why an empty `announced` is empty, from the route lines of the `interaction` mark's `sweepLog`."""
    logs = [mark.get("sweepLog") or [] for mark in record.get("diagnostics") or [] if mark.get("event") == "interaction"]
    lines = logs[-1] if logs else []
    errors = [line for line in lines if line.startswith("route ERROR")]
    if errors:
        return "timeout" if "timed out" in errors[-1] else "error"
    said = [line for line in lines if line.startswith('route "')]
    if not said:
        return "not traced"
    # The worker leaves the link's own words out of `after`, and keeps them in `heard=`.
    return "left out" if " heard=" in said[-1] else "nothing heard"


def route_step(record):
    """The route activation in our reader's own record: the last activation, since a page can have earlier ones."""
    steps = [step for mark in record.get("diagnostics") or [] if mark.get("event") == "ownNvdaRecord"
             for step in mark.get("steps") or [] if step.get("kind") == "activation"]
    return steps[-1] if steps else None


class Labels:
    """A page's values under names that hold no page text."""

    def __init__(self):
        self.words = collections.defaultdict(dict)

    def of(self, port, text):
        cut = text[:CUT]
        if cut in KEPT:
            return cut
        names = self.words[port]
        if cut not in names:
            names[cut] = "text %s" % chr(ord("A") + len(names))
        return names[cut]


def own_record(record, port, labels, measured):
    """Our reader's first two phrases of the route activation, with their times. Where the route was not measured (no
    value, a timeout or another error) the last activation there can be another one's."""
    step = route_step(record) if measured else None
    if step is None:
        return {"first": NOT_GIVEN, "second": NOT_GIVEN, "cancels": NOT_GIVEN, "endingEvent": NOT_GIVEN}
    said = [{"value": labels.of(port, one["phrase"]), "length": len(one["phrase"]), "ms": one.get("ms"),
             "how": (one.get("from") or {}).get("how")} for one in (step.get("utterances") or [])[:2]]
    said += [None] * (2 - len(said))
    return {"first": said[0], "second": said[1], "cancels": step.get("cancels"), "endingEvent": step.get("endingEvent")}


def row_of(capture, record, labels):
    """One capture's row, with no page text."""
    port = port_of(capture["page"])
    state = repeat_comparison.state_of(capture)
    announced = ((record.get("interaction") or {}).get("routeChange") or {}).get("announced")
    if state != "counted":
        announced = None
    row = {"port": port, "box": capture["box"], "reader": capture["backend"], "job": capture["job"], "state": state,
           "workerCode": capture["workerCode"], "value": None, "length": None, "cause": None}
    cause = route_cause(record)
    if announced is not None:
        row.update(value=labels.of(port, announced), length=len(announced), cause=cause if announced == "" else None)
    if capture["backend"] == "own":
        row.update(own_record(record, port, labels, measured=announced is not None and cause not in ("timeout", "error")))
    else:
        first = None if row["value"] is None else {"value": row["value"], "ms": NOT_GIVEN, "how": NOT_GIVEN}
        row.update(first=first, second=NOT_GIVEN, cancels=NOT_GIVEN, endingEvent=NOT_GIVEN)
    return row


def refusal(manifest, design_file):
    """Why a job is not one of this comparison's, or None."""
    reader = manifest["body"].get("screenReaderBackend")
    if reader not in READERS or manifest["body"] != {**design_file["body"], "screenReaderBackend": reader}:
        return "%s did not send the design's body" % manifest["job"]
    if (manifest.get("trial") or {}).get("version") != design_file["worker"]:
        return "%s was not captured on worker %s" % (manifest["job"], design_file["worker"])
    if len(manifest["pages"]) != 1 or len(manifest["captures"]) > 1:
        return "%s is not a job of one capture" % manifest["job"]
    asked = {timed_comparison.page_of(row["url"]) for row in design_file["pages"]}
    if timed_comparison.page_of(manifest["pages"][0]) not in asked:
        return "%s: the page is not the design's" % manifest["job"]
    if any((entry.get("box") or manifest["boxes"][0]["name"]) not in design_file["boxes"] for entry in manifest["captures"]):
        return "%s: the box is not the design's" % manifest["job"]
    return None


def read_rows(design_file, jobs_dir):
    """(one row a capture, numbered by its try; the labels). A page takes one capture of each reader on a box, and at
    most one second try, only where the first gave no value."""
    labels, rows, tries = Labels(), [], collections.defaultdict(list)
    for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir):
        reason = refusal(manifest, design_file)
        if reason:
            raise ValueError(reason)
        for entry in manifest["captures"]:
            capture = repeat_comparison.read_capture(job_dir, manifest, entry)
            row = row_of(capture, timed_comparison.record_of(job_dir, entry), labels)
            earlier = tries[(row["port"], row["box"], row["reader"])]
            if len(earlier) > 1 or any(one["value"] is not None for one in earlier):
                raise ValueError("%s: a capture too many of page %d on %s" % (row["job"], row["port"], row["box"]))
            earlier.append(row)
            rows.append({**row, "pass": len(earlier)})
    codes = sorted({row["workerCode"] for row in rows if row["workerCode"]})
    if len(codes) > 1:
        raise ValueError("more than one worker code: %s" % ", ".join(codes))
    for port in ports_of(design_file):
        boxes = {row["box"] for row in rows if row["port"] == port}
        if len(boxes) > PAIRS_A_PAGE:
            raise ValueError("page %d has pairs on %d boxes, more than %d" % (port, len(boxes), PAIRS_A_PAGE))
    return rows, labels


def fisher(first, second):
    """Fisher's exact p, two-sided, of two rows of counts over the same columns."""
    columns = [a + b for a, b in zip(first, second)]
    size = sum(first)

    def weight(row):
        return math.prod(math.comb(total, count) for total, count in zip(columns, row))

    observed = weight(first)
    as_likely = 0
    for row in itertools.product(*(range(total + 1) for total in columns)):
        if sum(row) == size and weight(row) <= observed:
            as_likely += weight(row)
    return fractions.Fraction(as_likely, math.comb(sum(columns), size))


def statistic(pairs):
    """Sum over values of (guidepup's count - ours)^2 / (both counts), over one page's (guidepup, ours) pairs."""
    theirs, ours = (collections.Counter(pair[side] for pair in pairs) for side in (0, 1))
    return sum((fractions.Fraction((theirs[value] - ours[value]) ** 2, theirs[value] + ours[value])
                for value in set(theirs) | set(ours)), fractions.Fraction(0))


def swaps_of(pairs):
    """{statistic: how many of the 2^n ways to swap a page's pairs give it}."""
    found = collections.Counter()
    for swapped in itertools.product((False, True), repeat=len(pairs)):
        found[statistic([pair[::-1] if swap else pair for pair, swap in zip(pairs, swapped)])] += 1
    return found


def pooled(pairs_of_pages):
    """(the observed statistic, its exact p) over {page: pairs}."""
    total = {fractions.Fraction(0): 1}
    for pairs in pairs_of_pages.values():
        combined = collections.Counter()
        for (so_far, ways), (value, more) in itertools.product(total.items(), swaps_of(pairs).items()):
            combined[so_far + value] += ways * more
        total = combined
    observed = sum((statistic(pairs) for pairs in pairs_of_pages.values()), fractions.Fraction(0))
    as_far = sum(ways for value, ways in total.items() if value >= observed)
    return observed, fractions.Fraction(as_far, sum(total.values()))


def own_disagreement(values):
    """Of all pairs of one reader's captures of a page, how many differ."""
    return {"differ": sum(a != b for a, b in itertools.combinations(values, 2)), "of": math.comb(len(values), 2)}


def values_of(rows, without_timeouts):
    """{(port, box, reader): value} of the captures that gave one."""
    return {(row["port"], row["box"], row["reader"]): row["value"] for row in rows
            if row["value"] is not None and not (without_timeouts and row["cause"] == "timeout")}


def page_reading(values, port):
    """One page's table, p and disagreements, and its pairs for the pooled test."""
    boxes = sorted({box for (page, box, _) in values if page == port})
    given = {reader: [values[(port, box, reader)] for box in boxes if (port, box, reader) in values] for reader in READERS}
    columns = sorted(set(given["guidepup"]) | set(given["own"]))
    table = {reader: {value: given[reader].count(value) for value in columns} for reader in READERS}
    page = {"table": table,
            "p": fisher(*(list(table[reader].values()) for reader in READERS)),
            "selfDisagreement": {reader: own_disagreement(given[reader]) for reader in READERS},
            "tooFew": min(len(found) for found in given.values()) < FEWEST_VALUES}
    pairs = [(values[(port, box, "guidepup")], values[(port, box, "own")]) for box in boxes
             if all((port, box, reader) in values for reader in READERS)]
    return page, pairs


def reading(rows, without_timeouts=False, ports=PORTS):
    """Both tests and the answer over the rows."""
    values = values_of(rows, without_timeouts)
    pages, pairs = {}, {}
    for port in ports:
        pages[port], pairs[port] = page_reading(values, port)
    observed, p = pooled(pairs)
    below = [port for port in ports if pages[port]["p"] < PAGE_BELOW]
    # Compared as fractions, written as numbers.
    for page in pages.values():
        page["p"] = float(page["p"])
    found = {"pages": pages, "pooled": {"p": float(p), "statistic": float(observed),
                                        "pairs": sum(len(one) for one in pairs.values())},
             "answer": "same draw" if p > POOLED_ABOVE and not below else "differs", "named": below,
             "tooFew": [port for port in ports if pages[port]["tooFew"]]}
    if found["answer"] == "differs" and not below:
        found["addsMost"] = max(ports, key=lambda port: statistic(pairs[port]))
    return found


def answer_line(main_reading, second):
    """The answer in one line, with what the ticket's rule puts beside it."""
    line = "`%s`" % main_reading["answer"]
    if main_reading["answer"] == "differs":
        if main_reading["named"]:
            line += " on %s" % ", ".join(map(str, main_reading["named"]))
        else:
            line += ", no single page below 0.01 (%d adds most)" % main_reading["addsMost"]
    if main_reading["tooFew"]:
        line += "; too few on %s" % ", ".join(map(str, main_reading["tooFew"]))
    if (second["answer"], second["named"]) != (main_reading["answer"], main_reading["named"]):
        named = " on %s" % ", ".join(map(str, second["named"])) if second["named"] else ""
        line += ", and `%s`%s without the timed-out activations" % (second["answer"], named)
        if second["tooFew"]:
            line += " (too few then on %s)" % ", ".join(map(str, second["tooFew"]))
    return line


def judge(design_file, jobs_dir):
    """(the result, with no page text; the detail, with it)."""
    rows, labels = read_rows(design_file, jobs_dir)
    ports = ports_of(design_file)
    main_reading, second = reading(rows, ports=ports), reading(rows, without_timeouts=True, ports=ports)
    result = {"ticket": design_file["ticket"], "answer": answer_line(main_reading, second), "reading": main_reading,
              "withoutTimeouts": second, "captures": rows}
    detail = {port: {name: text for text, name in names.items()} for port, names in labels.words.items()}
    return result, detail


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("design")
    one.add_argument("--boxes", nargs="+", required=True)
    one.add_argument("--serve", required=True)
    one.add_argument("--out", required=True)
    one.add_argument("--ticket", default=TICKET)
    one.add_argument("--worker", default=WORKER)
    one.add_argument("--trial-core", default=TRIAL_CORE)
    one.add_argument("--ports", nargs="+", type=int, default=PORTS)
    two = commands.add_parser("judge")
    for name in ("design", "jobs", "out"):
        two.add_argument("--" + name, required=True)
    two.add_argument("--detail")
    args = parser.parse_args(argv)
    if args.command == "design":
        result = design(args.boxes, forty_pages.read_json(args.serve), forty_pages.read_json(EIGHT_DESIGN),
                        ticket=args.ticket, worker=args.worker, trial_core=args.trial_core, ports=tuple(args.ports))
        timed_comparison.write_json(args.out, result)
    else:
        result, detail = judge(forty_pages.read_json(args.design), args.jobs)
        timed_comparison.write_json(args.out, result)
        if args.detail:
            timed_comparison.write_json(args.detail, detail)
        print(result["answer"])


if __name__ == "__main__":
    main(sys.argv[1:])
