"""For each field that decided a page against ours: what each stack read in every capture (A11-966 Decision).

    python3 -I measure/twenty_pages/field_tables.py --jobs DIR --again DIR --result measure/results/twenty_pages.json \\
        --detail detail.json --causes measure/twenty_pages/causes.json --out tables.md

--jobs and --again are the folders together.py judged, --result and --detail what it wrote. --causes holds, for each page and field, one
of the causes (a), (b), (c) and its evidence, written by hand from the raw captures. --out is markdown for the report: it
quotes page text, cut short.
"""

import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import together

repeat_comparison = together.repeat_comparison
timed_comparison = together.timed_comparison

QUOTE = 70
SHOWN_ITEMS = 2
SHORT = {"guidepup": "gp", "own": "ours"}
CAUSES = {"a": "ours reads or sends something different", "b": "ours is faster and looks at the page at another moment",
          "c": "the page or guidepup varies"}


def quoted(value):
    """A short quote: a long one is its first words and its length."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = text.replace("|", "\\|").replace("\n", " ")
    return "“%s”" % text if len(text) <= QUOTE else "“%s…” (%d characters)" % (text[:QUOTE], len(text))


def described(value, base):
    """What one value holds that the reference value does not, and the reverse."""
    if not isinstance(value, list) or not isinstance(base, list):
        return quoted(value)
    said = []
    for sign, items in (("+", timed_comparison.only_in(value, base)), ("−", timed_comparison.only_in(base, value))):
        said += ["%s %s" % (sign, quoted(item)) for item in items[:SHOWN_ITEMS]]
        if len(items) > SHOWN_ITEMS:
            said.append("%s %d more" % (sign, len(items) - SHOWN_ITEMS))
    return "; ".join(said) or "the same items in another order"


def captures_by_page(jobs_dir):
    """{page: [counted capture, with whether its page never loaded]} in order of submission."""
    never = {(manifest["job"], timed_comparison.page_of(entry["page"])): together.never_loaded(job_dir, entry)
             for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir) for entry in manifest["captures"]}
    found = collections.defaultdict(list)
    for capture in repeat_comparison.read_jobs(jobs_dir):
        if repeat_comparison.state_of(capture) == "counted":
            found[capture["page"]].append({**capture, "timedOut": never[(capture["job"], capture["page"])]})
    return found


def deciding_fields(figures):
    """The fields that made the page no match, in either set."""
    names = set()
    for one in (figures, figures.get("again") or {"fields": {}}):
        names |= {name for name, row in one["fields"].items() if row["decidedBy"]}
    return sorted(names)


def variants_of(sets, name):
    """The values the field took, guidepup's commonest first, as text."""
    every = [repeat_comparison.text_of(one["parts"].get(name)) for captures in sets for one in captures]
    theirs = collections.Counter(repeat_comparison.text_of(one["parts"].get(name))
                                 for captures in sets for one in captures if one["backend"] == "guidepup")
    return sorted(dict.fromkeys(every), key=lambda text: -theirs[text])


def field_table(name, sets):
    """Markdown for one field of one page: `sets` is (the first captures, the second)."""
    variants = variants_of(sets, name)
    number = {text: index for index, text in enumerate(variants)}
    def variant_of(capture):
        return number[repeat_comparison.text_of(capture["parts"].get(name))]

    counts = [collections.Counter((one["backend"], variant_of(one)) for one in captures) for captures in sets]
    lines = ["| value | guidepup 1st | ours 1st | guidepup 2nd | ours 2nd | what it holds (against V0) |", "|---|---|---|---|---|---|"]
    base = json.loads(variants[0])
    for index, text in enumerate(variants):
        cells = [str(count[(backend, index)]) for count in counts for backend in timed_comparison.BACKENDS]
        holds = quoted(base) if index == 0 else described(json.loads(text), base)
        lines.append("| V%d | %s | %s |" % (index, " | ".join(cells), holds))
    for label, captures in zip(("1st", "2nd"), sets):
        if not captures:
            continue
        differs = len({variant_of(one) for one in captures if one["backend"] == "guidepup"}) > 1
        each = ", ".join("%s V%d%s" % (SHORT[one["backend"]], variant_of(one),
                                       " †" if one["timedOut"] else "") for one in captures)
        lines.append("")
        lines.append("%s set, each capture in order: %s. guidepup differs from itself: **%s**." % (label, each, "yes" if differs else "no"))
    return "\n".join(lines)


def cause_of(causes, page, name):
    found = causes.get(page, {}).get(name)
    if not found or found["cause"] not in CAUSES:
        raise ValueError("no cause for %s %s" % (page, name))
    return found


def tables(result, first, again, causes):
    """Markdown: the pages grouped by cause, then a table for each deciding field."""
    grouped, body = collections.defaultdict(list), []
    for page, figures in sorted(result["pages"].items()):
        names = deciding_fields(figures)
        if not names:
            continue
        body.append("\n#### %s\n" % page)
        for name in names:
            cause = cause_of(causes, page, name)
            grouped[cause["cause"]].append((page, name))
            body.append("**`%s`**: cause (%s). %s\n" % (name, cause["cause"], cause["evidence"]))
            body.append(field_table(name, (first.get(page, []), again.get(page, []))) + "\n")
    head = ["† marks a capture that logged `%s`.\n" % together.LOAD_TIMEOUT_MARK, "| cause | pages (fields) |", "|---|---|"]
    for letter, meaning in CAUSES.items():
        by_page = collections.defaultdict(list)
        for page, name in grouped[letter]:
            by_page[page].append("`%s`" % name)
        head.append("| (%s) %s | %s |" % (letter, meaning,
                                          "; ".join("%s (%s)" % (page, ", ".join(names)) for page, names in by_page.items()) or "none"))
    return "\n".join(head + body) + "\n"


def only_one_stack(detail):
    """Markdown: every value (line or item) that only one stack gave, by page and field, first captures and second."""
    lines = []
    for label, pages in (("first", detail["first"]["fields"]), ("second", {page: one["fields"] for page, one in detail["again"].items()})):
        lines.append("\n#### In the %s captures" % label)
        for page, fields in sorted(pages.items()):
            for name, found in sorted(fields.items()):
                for side, key in (("ours", "new"), ("guidepup", "missing")):
                    if found[key]:
                        lines.append("- %s `%s`, only %s (%d): %s" % (
                            page, name, side, len(found[key]), "; ".join(quoted(json.loads(text)) for text in found[key])))
    return "\n".join(lines) + "\n"


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("jobs", "again", "result", "detail", "causes", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args(argv)
    with open(args.result, encoding="utf-8") as handle:
        result = json.load(handle)
    with open(args.causes, encoding="utf-8") as handle:
        causes = json.load(handle)
    with open(args.detail, encoding="utf-8") as handle:
        detail = json.load(handle)
    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write("### Why each page did not match\n\n" + tables(result, captures_by_page(args.jobs), captures_by_page(args.again), causes)
                     + "\n### Every value only one stack gave\n" + only_one_stack(detail))


if __name__ == "__main__":
    main(sys.argv[1:])
