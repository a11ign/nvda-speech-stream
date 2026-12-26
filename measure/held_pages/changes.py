"""What still changed on each held page after the hold, on each side (A11-974, the ticket's Decisions of 2026-12-26).

    python3 -I measure/held_pages/changes.py --jobs DIR --out measure/results/held_pages_changes.json

It judges nothing: judge.py and the rule are as committed before the first capture. A `timersHeld` mark lists only the
first changes of each document (20), so the text changes counted here are the listed ones, a lower bound wherever
`unlisted` is above 0. --out holds no page text: an element is named by its tag, id and classes, as the mark names it.
"""

import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import judge

timed_comparison = judge.timed_comparison


def one_capture(capture):
    hold = judge.capture_hold(capture)
    text = [change for change in hold["changes"] if change["text"]]
    return {"changes": hold["unprompted"], "unlisted": hold["unprompted"] - len(hold["changes"]), "text": len(text),
            "textBeforeReadEnded": sum(bool(change["beforeReadEnded"]) for change in text),
            "textElements": sorted({change["element"] for change in text})}


def side_of(captures):
    """One backend's captures of one page. A capture without the mark says nothing and is counted apart."""
    marked = [one_capture(one) for one in captures if judge.capture_hold(one)]
    elements = collections.Counter(name for one in marked for name in one["textElements"])
    spread = {name: [min(one[name] for one in marked), max(one[name] for one in marked)] if marked else None
              for name in ("changes", "unlisted", "text", "textBeforeReadEnded")}
    return {"captures": len(captures), "withoutTheMark": len(captures) - len(marked),
            "capturesWithAChange": sum(one["changes"] > 0 for one in marked),
            "capturesWithATextChange": sum(one["text"] > 0 for one in marked),
            "capturesWithATextChangeBeforeReadEnded": sum(one["textBeforeReadEnded"] > 0 for one in marked),
            "perCapture": spread, "capturesByTextElement": dict(sorted(elements.items()))}


def changes_by_page(captures):
    return {page: {backend: side_of([one for one in captures if one["page"] == page and one["backend"] == backend])
                   for backend in judge.BACKENDS}
            for page in sorted({one["page"] for one in captures})}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    timed_comparison.write_json(args.out, changes_by_page(judge.read_counted([args.jobs])))


if __name__ == "__main__":
    main(sys.argv[1:])
