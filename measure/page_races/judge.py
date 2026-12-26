"""The four pages judged by A11-966's rule, what the two new waits cost, and whether each difference is gone (A11-973).

    python3 -I measure/page_races/judge.py --jobs DIR --design measure/results/page_races_design.json --out FILE

--jobs holds the fetched fleet jobs of the compared captures and no others. A page is captured once, 4 of each backend on
each of two boxes, so this is `together.py`'s own judge, tables and test with two boxes a page (`together.compare` takes
one box a page in its first set). --out holds no page text: a value is counted, never written.
"""

import argparse
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "twenty_pages"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import causes
import together

repeat_comparison = together.repeat_comparison
timed_comparison = together.timed_comparison

SAVING_AIM = 0.40
NEXT_FOCUS, HEADING = "interaction.routeChange.nextFocusAfter", "interaction.routeChange.headingAfter"
SKIP_LINK, DOCUMENT_NAME_END, CAROUSEL = "Skip to main content", "document, read only", "Front page carousel"
NO_DOCUMENT_FAULT = "NVDA has no document"
MOVES_FOCUS = ("tab", "shift+tab", "enter", "space", "escape")


def has_skip_or_document(capture):
    value = str(capture["parts"].get(NEXT_FOCUS))
    return SKIP_LINK in value or value.endswith(DOCUMENT_NAME_END)


def has_carousel(capture):
    return CAROUSEL in str(capture["parts"].get(HEADING))


def document_explained(capture, diagnostics):
    """A ready buffer as the quiet wait ended, or a mark or fault that says why there is none."""
    if (causes.mark_of(diagnostics, "bufferQuiet") or {}).get("buffer") == "ready":
        return True
    if (causes.mark_of(diagnostics, "documentFocus") or {}).get("ended") in ("none", "none, in the page"):
        return True
    return NO_DOCUMENT_FAULT in str(capture["failure"])


def new_document_before_tab(diagnostics):
    """The worker saw the page replaced and its new document ready before it sent the Tab, and NVDA's record agrees."""
    route = causes.mark_of(diagnostics, "routeDocument") or {}
    record = causes.mark_of(diagnostics, "ownNvdaRecord")
    heard = causes.route_of(record) if record else None
    return bool(route.get("replaced") and route.get("endedBy") in ("complete", "ready") and heard and heard["documentBeforeTabRan"])


def late_escape_focuses(record):
    """How many times a focus that followed an Escape of ours was run after the Control+Home that came next: in that key's
    step, or in the step of the key after it where that key moves no focus of its own."""
    steps = record["steps"]
    found = 0
    for index in range(len(steps) - 1):
        if (steps[index]["key"].lower(), steps[index + 1]["key"].lower()) != ("escape", "control+home"):
            continue
        after = []
        for later in range(index + 1, min(index + 3, len(steps))):
            if later > index + 1 and steps[later]["key"].lower() in MOVES_FOCUS:
                break
            after += steps[later]["utterances"] + causes.late_after(record, later)
        found += any(causes.is_focus(one) for one in after)
    return found


def focus_ran_before_control_home(diagnostics):
    """The route probe's Escape was answered by a focus, NVDA ran it before the Control+Home, and no later one came."""
    record = causes.mark_of(diagnostics, "ownNvdaRecord")
    answered = causes.escape_of(record) if record else None
    return bool(answered and answered["focusBeforeControlHomeRan"]) and late_escape_focuses(record) == 0


def mechanism(ours, wanted, field, bad_value, held):
    """Gone: none of our counted captures holds the value, every one has the field and shows the order that prevents it, and
    none is missing."""
    counted = [(capture, diagnostics) for capture, diagnostics in ours if repeat_comparison.state_of(capture) == "counted"]
    holding = sum(bad_value(capture) for capture, _ in counted)
    in_order = sum(held(diagnostics) for _, diagnostics in counted)
    with_field = sum(capture["parts"].get(field) is not None for capture, _ in counted)
    return {"captures": len(counted), "holdingTheValue": holding, "mechanismHeld": in_order,
            "gone": len(counted) >= wanted and holding == 0 and in_order == with_field == len(counted)}


def document_mechanism(ours):
    """Over every capture of ours, failed and void ones too."""
    unexplained = [capture["job"] for capture, diagnostics in ours if not document_explained(capture, diagnostics)]
    return {"captures": len(ours), "unexplained": unexplained, "gone": bool(ours) and not unexplained}


def mechanisms(ours, of_page, wanted):
    """Whether each of the three differences is gone, by the design's table."""
    return {
        "noDocument": document_mechanism(ours),
        "18102": mechanism(of_page.get("18102", []), wanted.get("18102", 0), NEXT_FOCUS, has_skip_or_document, new_document_before_tab),
        "18104": mechanism(of_page.get("18104", []), wanted.get("18104", 0), HEADING, has_carousel,
                           focus_ran_before_control_home),
    }


def asked_again(ours):
    """What NVDA answered each time it was asked for its focus again: no object's name, which can be page text."""
    found = []
    for capture, diagnostics in ours:
        mark = causes.mark_of(diagnostics, "documentFocus")
        if not mark or not mark.get("asked"):
            continue
        answers = [{"inDocument": one.get("inDocument"), "role": (one.get("source") or {}).get("role"),
                    "states": (one.get("source") or {}).get("states"), "mode": one.get("mode"), "waitedMs": one.get("waitedMs")}
                   for one in mark.get("answers") or []]
        found.append({"job": capture["job"], "page": capture["page"], "ended": mark.get("ended"),
                      "broughtToFront": mark.get("broughtToFront"), "answers": answers})
    return found


def escape_spans(record):
    """Milliseconds from each Escape that waited for the page to the key sent after it."""
    steps = record["steps"]
    return [steps[index + 1]["sentAtEpochMs"] - step["sentAtEpochMs"]
            for index, step in enumerate(steps[:-1]) if step.get("kind") == "escape"]


def wait_cost(ours):
    """What the wait for the new document and the Escapes' waits cost one page, over our counted captures of it."""
    counted = [diagnostics for capture, diagnostics in ours if repeat_comparison.state_of(capture) == "counted"]
    routes = [mark for mark in (causes.mark_of(one, "routeDocument") for one in counted) if mark]
    escapes = [escape_spans(record) for record in (causes.mark_of(one, "ownNvdaRecord") for one in counted) if record]
    ends = [mark.get("endedBy") or "noWait" for mark in routes]
    return {
        "captures": len(counted),
        "routeMeanSeconds": round(statistics.mean(mark["waitedMs"] for mark in routes) / 1000, 2) if routes else None,
        "routeEndedBy": {name: ends.count(name) for name in sorted(set(ends))},
        "escapesPerCapture": round(statistics.mean(len(one) for one in escapes), 1) if escapes else None,
        "escapeMedianMs": statistics.median(span for one in escapes for span in one) if any(escapes) else None,
        "escapeSecondsPerCapture": round(statistics.mean(sum(one) for one in escapes) / 1000, 2) if escapes else None,
    }


def judge(jobs_dir, design_path, trials=together.TRIALS):
    with open(design_path, encoding="utf-8") as handle:
        design = json.load(handle)
    wanted = together.design_passes(design_path)
    found = causes.captures_of([jobs_dir])
    captures = [capture for capture, _ in found]
    result, _, boxes = together.judge(captures, 2, lambda page: wanted[page] // 2)
    tables = {page: together.tables_of(boxes[page]) for page in result["pages"]}
    ours = [one for one in found if one[0]["backend"] == "own"]
    of_page = {str(row["port"]): [one for one in ours if one[0]["page"] == str(row["port"])] for row in design["pages"]}
    for page, figures in result["pages"].items():
        figures["share"] = round(tables[page][1], 4)
    saving = result["saving"]
    return {
        "pages": result["pages"],
        "missingPages": sorted(set(of_page) - set(result["pages"])),
        "together": together.together_test([tables[page][0] for page in sorted(tables)], trials),
        "trials": trials,
        "saving": saving,
        "savingAim": SAVING_AIM,
        "savingMet": saving["overall"] is not None and saving["overall"] >= SAVING_AIM,
        "mechanisms": mechanisms(ours, of_page, wanted),
        "askedAgain": asked_again(ours),
        "waitCost": {page: wait_cost(rows) for page, rows in sorted(of_page.items())},
        "captures": result["captures"],
        "voidsAndFailures": together.voids_and_failures(result["captures"]),
        "emptyPages": result["emptyPages"],
        "cutShortOnlyOwn": result["cutShortOnlyOwn"],
        "starts": together.capture_marks(jobs_dir),
        "unstartedJobs": repeat_comparison.unstarted_jobs(jobs_dir),
        "workerCodes": sorted({str(capture["workerCode"]) for capture in captures}),
    }


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("jobs", "design", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args(argv)
    result = judge(args.jobs, args.design)
    timed_comparison.write_json(args.out, result)
    print("saving %s; %s" % (result["saving"]["overall"],
                             {name: found["gone"] for name, found in result["mechanisms"].items()}))
    for page, found in result["pages"].items():
        print(page, found["result"], found["share"], "incomplete" if found["incomplete"] else "")


if __name__ == "__main__":
    main(sys.argv[1:])
