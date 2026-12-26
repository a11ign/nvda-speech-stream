"""What was looked at after the result was known (A11-974): which captures the values only guidepup gave come from, and
the three figures without one capture. It decides nothing: the rule and judge.py are as committed before any capture.

    python3 -I measure/held_pages/afterwards.py --jobs DIR --design measure/results/held_pages_design.json \
        --without JOB --out measure/results/held_pages_afterwards.json

--out holds no page text: a capture is named by its job.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import judge

together = judge.together
repeat_comparison = together.repeat_comparison
timed_comparison = together.timed_comparison


def counted_boxes(captures, passes):
    """{page: its counted captures by box}."""
    found = {}
    for page in sorted({one["page"] for one in captures}):
        counted, _ = repeat_comparison.fill_places([one for one in captures if one["page"] == page], passes[page])
        found[page] = together.page_boxes(counted, page)
    return found


def only_guidepup(boxes):
    """One page: how many values only guidepup gave, and {job: how many of them that capture of guidepup gave}."""
    values = [(name, value) for name in together.varying_fields(boxes)
              for value in together.only_values(boxes, name)[1]]
    theirs = [one for box in boxes for one in box[0]]
    by_job = {one["job"]: sum(value in repeat_comparison.values_of([one], name) for name, value in values) for one in theirs}
    return {"values": len(values), "byCapture": {job: count for job, count in sorted(by_job.items()) if count},
            "fromOneCaptureOnly": sum(
                sum(value in repeat_comparison.values_of([one], name) for one in theirs) == 1 for name, value in values)}


def figures(by_page, trials):
    tables = [together.tables_of(boxes)[0] for boxes in by_page.values()]
    return together.together_test(tables, trials)


def without(by_page, job):
    """The same captures with one job's left out."""
    return {page: [tuple([one for one in side if one["job"] != job] for side in box) for box in boxes]
            for page, boxes in by_page.items()}


def look(captures, passes, job, trials=together.TRIALS):
    by_page = counted_boxes(captures, passes)
    less = without(by_page, job)
    return {"decides": "nothing",
            "onlyGuidepupByPage": {page: only_guidepup(boxes) for page, boxes in by_page.items()},
            "without": {"job": job, "together": figures(less, trials),
                        "onlyGuidepupByPage": {page: only_guidepup(boxes)["values"] for page, boxes in less.items()}}}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("jobs", "design", "without", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args(argv)
    found = look(repeat_comparison.read_jobs(args.jobs), together.design_passes(args.design), args.without)
    timed_comparison.write_json(args.out, found)


if __name__ == "__main__":
    main(sys.argv[1:])
