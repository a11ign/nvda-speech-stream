"""The causes of A11-973's three differences, rebuilt from the captures A11-969 kept.

    python3 -I measure/page_races/causes.py --jobs DIR [DIR ...] --out measure/results/page_races_causes.json

--jobs holds fetched fleet jobs (A11-969's first captures, second captures and recordings). One row for each capture of
ours on the four pages:
  start    whether the buffer refresh was skipped for want of a document, and the first step NVDA spoke one in, with when that step's key was sent.
  route    the reload: whether NVDA spoke the new document before it ran the Tab. `documentMsAfterEnter` is on the add-on's
           clock from the Enter's gesture, `tabSentMsAfterEnter` on the worker's from the Enter's sending.
  escape   the route probe's Escape: whether NVDA ran the focus that followed it before it ran the Control+Home.
  value    the value the difference is about: its number among the page's values, whether guidepup gave it too.
`noDocument` lists every capture of ours, of any page, whose refresh was skipped. --out holds job IDs, times, counts and
yes or no: no page text.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import repeat_comparison
import timed_comparison

PAGES = ("18102", "18104", "18106", "18164")
# The field of each page's difference.
FIELDS = {"18102": "interaction.routeChange.nextFocusAfter", "18104": "interaction.routeChange.headingAfter"}
NO_DOCUMENT = "no browse-mode or focus-mode document"
FOCUS = "gainFocus"


def mark_of(diagnostics, event):
    return next((mark for mark in diagnostics if mark.get("event") == event), None)


def role_of(utterance):
    return (utterance.get("from") or {}).get("role")


def is_focus(utterance):
    return utterance["cause"].get("name") == FOCUS


def spoke_document(utterances):
    return any(role_of(one) == "DOCUMENT" for one in utterances)


def late_after(record, index):
    return [one for one in record.get("late") or [] if one.get("afterStep") == index]


def heard_at(record, index):
    """What NVDA said in a step and, late, after it."""
    return record["steps"][index]["utterances"] + late_after(record, index)


def sent_after(record, index, later):
    return record["steps"][later]["sentAtEpochMs"] - record["steps"][index]["sentAtEpochMs"]


def last_pair(record, first, second):
    """The index of the last `first` key that `second` follows at once, or None."""
    keys = [step["key"].lower() for step in record["steps"]]
    return max((index for index in range(len(keys) - 1) if (keys[index], keys[index + 1]) == (first, second)), default=None)


def first_document_step(record):
    """The first step in or after which NVDA spoke a document, -1 for before the first key, or None."""
    if spoke_document(late_after(record, -1)):
        return -1
    return next((index for index in range(len(record["steps"])) if spoke_document(heard_at(record, index))), None)


def start_of(diagnostics, record):
    skipped = mark_of(diagnostics, "browseBufferRefreshSkipped")
    before = [one for one in late_after(record, -1) if one["cause"].get("kind") == "event"]
    first = first_document_step(record)
    return {
        "refreshSkippedForNoDocument": bool(skipped) and NO_DOCUMENT in (skipped.get("why") or ""),
        "lastFocusBeforeFirstKey": role_of(before[-1]) if before else None,
        "firstDocumentStep": first,
        "firstDocumentSecondsAfterFirstKey": None if first is None else round(sent_after(record, 0, max(first, 0)) / 1000, 1),
        "bufferAtQuiet": (mark_of(diagnostics, "bufferQuiet") or {}).get("buffer"),
        "documentReadyOk": (mark_of(diagnostics, "documentReady") or {}).get("ok"),
    }


def route_of(record):
    """The activation that reloads and the Tab after it. None where no Enter is followed by a Tab, or no document was spoken
    from the Enter to the end of the Tab: the page was not replaced."""
    enter = last_pair(record, "enter", "tab")
    if enter is None:
        return None
    before = [one for one in heard_at(record, enter) if role_of(one) == "DOCUMENT"]
    if not before and not spoke_document(heard_at(record, enter + 1)):
        return None
    return {
        "documentBeforeTabRan": bool(before),
        "documentMsAfterEnter": min((one["ms"] for one in before), default=None),
        "tabSentMsAfterEnter": sent_after(record, enter, enter + 1),
    }


def escape_of(record):
    """The route probe's Escape, the last one Control+Home follows. None where no focus followed it. A focus heard late after
    the Escape's own step was run before the Control+Home was; one heard after the next step came after it, and its `ms` is
    from the Control+Home's gesture, so the time between the two sends is added."""
    escape = last_pair(record, "escape", "control+home")
    if escape is None:
        return None
    sent = sent_after(record, escape, escape + 1)
    before = [one["ms"] for one in heard_at(record, escape) if is_focus(one)]
    after = [one["ms"] + sent for one in late_after(record, escape + 1) if is_focus(one)]
    if not before and not after:
        return None
    return {"focusBeforeControlHomeRan": bool(before), "focusMsAfterEscape": min(before or after), "controlHomeSentMsAfterEscape": sent}


def landmark_focuses(record):
    """The focuses NVDA reported on a landmark, how many followed an Escape of ours, and how long after it."""
    steps = record["steps"]
    escapes = {index for index, step in enumerate(steps) if step["key"].lower() == "escape"}
    found = [(one["ms"], one["afterStep"]) for one in record.get("late") or [] if is_focus(one) and role_of(one) == "LANDMARK"]
    found += [(one["ms"], index) for index, step in enumerate(steps) for one in step["utterances"] if is_focus(one) and role_of(one) == "LANDMARK"]
    after = [ms if index in escapes else ms + sent_after(record, index - 1, index) for ms, index in found if escapes & {index, index - 1}]
    return {"focuses": len(found), "afterAnEscape": len(after), "msAfterEscape": sorted(after)}


def field_value(capture):
    """The capture's value of its page's field, None where the page has none."""
    name = FIELDS.get(capture["page"])
    return capture["parts"].get(name) if name else None


def numbered_values(captures):
    """({page: every value of its field, as text, in the order that numbers them}, {page: those guidepup gave})."""
    values, theirs = {}, {}
    for capture in captures:
        value = field_value(capture)
        if value is None:
            continue
        text = repeat_comparison.text_of(value)
        values.setdefault(capture["page"], set()).add(text)
        if capture["backend"] == "guidepup":
            theirs.setdefault(capture["page"], set()).add(text)
    return {page: sorted(texts) for page, texts in values.items()}, theirs


def value_of(capture, numbers, theirs):
    value = field_value(capture)
    if value is None:
        return None
    text = repeat_comparison.text_of(value)
    return {"number": numbers[capture["page"]].index(text) + 1, "guidepupGaveIt": text in theirs.get(capture["page"], ()),
            "isTheDocument": str(value).endswith("document, read only")}


def captures_of(folders):
    """[(capture, its diagnostics)] of every job in the folders, in order of submission."""
    return [(repeat_comparison.read_capture(job_dir, manifest, entry), timed_comparison.record_of(job_dir, entry).get("diagnostics") or [])
            for folder in folders for manifest, job_dir in repeat_comparison.manifests_of(folder) for entry in manifest["captures"]]


def rebuild(folders):
    found = captures_of(folders)
    numbers, theirs = numbered_values([capture for capture, _ in found])
    rows, no_document, ours = [], [], 0
    for capture, diagnostics in sorted(found, key=lambda one: (one[0]["page"], one[0]["job"])):
        record = mark_of(diagnostics, "ownNvdaRecord")
        if capture["backend"] != "own" or not record or not record.get("steps"):
            continue
        ours += 1
        start = start_of(diagnostics, record)
        if start["refreshSkippedForNoDocument"]:
            no_document.append({"job": capture["job"], "page": capture["page"]})
        if capture["page"] not in PAGES:
            continue
        rows.append({"job": capture["job"], "page": capture["page"], "start": start, "route": route_of(record), "escape": escape_of(record),
                     "landmarkFocuses": landmark_focuses(record), "value": value_of(capture, numbers, theirs)})
    return {"capturesOfOurs": ours, "noDocument": no_document, "captures": rows}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    result = rebuild(args.jobs)
    timed_comparison.write_json(args.out, result)
    print("%d captures of ours, %d with no document, %d rows" % (result["capturesOfOurs"], len(result["noDocument"]), len(result["captures"])))


if __name__ == "__main__":
    main(sys.argv[1:])
