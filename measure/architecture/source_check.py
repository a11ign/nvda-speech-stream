"""How often does a stream `speech` event's `source` object disagree with the words it carries? (A11-800, angle 2)

    python3 -I measure/architecture/source_check.py STREAM.jsonl [STREAM.jsonl ...] [--write FILE]

The stream's `source` is the object the add-on read when NVDA spoke (`caret`, `event` or `focus`). The words may name another
object: a caret on a graphic inside a link is announced as the link. The check is a rough one and says so: it looks only at
utterances that name EXACTLY ONE role word from ROLE_WORDS, and asks whether the source's role is one that makes that word.
Only counts leave this module.
"""

import argparse
import json
import re
import sys

ROLE_WORDS = {
    "button": {"BUTTON", "TOGGLEBUTTON", "SPLITBUTTON", "MENUBUTTON"},
    "link": {"LINK"},
    "edit": {"EDITABLETEXT", "TERMINAL"},
    "heading": {"HEADING"},
    "check box": {"CHECKBOX"},
    "radio button": {"RADIOBUTTON"},
    "combo box": {"COMBOBOX"},
    "list": {"LIST"},
    "graphic": {"GRAPHIC"},
    "table": {"TABLE"},
    "tab": {"TAB"},
    "menu item": {"MENUITEM"},
}


def role_words_in(text):
    lowered = " ".join(text.lower().split())
    return [word for word in ROLE_WORDS if re.search(r"(^|[ ,])" + re.escape(word) + r"($|[ ,])", lowered)]


def check(events):
    """Counts over `speech` events: how many name one role word, and how many of those have a source of another role."""
    counts = {"speech": 0, "oneRoleWord": 0, "sourceMakesTheWord": 0, "sourceDoesNot": 0, "sourceDoesNotByHow": {}, "withSourceName": 0, "sourceNameInWords": 0}
    for event in events:
        if event.get("type") != "speech":
            continue
        counts["speech"] += 1
        source = event.get("source") or {}
        words = role_words_in(event.get("text", ""))
        if len(words) == 1 and source.get("role"):
            counts["oneRoleWord"] += 1
            if source["role"] in ROLE_WORDS[words[0]]:
                counts["sourceMakesTheWord"] += 1
            else:
                counts["sourceDoesNot"] += 1
                how = str(source.get("how"))
                counts["sourceDoesNotByHow"][how] = counts["sourceDoesNotByHow"].get(how, 0) + 1
        name = (source.get("name") or "").strip().lower()
        if name and source.get("how") in ("caret", "focus", "event"):
            counts["withSourceName"] += 1
            if name[:30] in " ".join(event.get("text", "").lower().split()):
                counts["sourceNameInWords"] += 1
    return counts


def merge(parts):
    total = {"speech": 0, "oneRoleWord": 0, "sourceMakesTheWord": 0, "sourceDoesNot": 0, "sourceDoesNotByHow": {}, "withSourceName": 0, "sourceNameInWords": 0}
    for part in parts:
        for key, value in part.items():
            if isinstance(value, dict):
                for how, count in value.items():
                    total[key][how] = total[key].get(how, 0) + count
            else:
                total[key] += value
    return total


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("streams", nargs="+")
    parser.add_argument("--write")
    args = parser.parse_args(argv)
    parts = []
    for path in args.streams:
        with open(path, encoding="utf-8") as handle:
            parts.append(check(json.loads(line) for line in handle if line.strip()))
    total = merge(parts)
    total["share"] = round(total["sourceDoesNot"] / total["oneRoleWord"], 4) if total["oneRoleWord"] else None
    text = json.dumps(total, indent=2) + "\n"
    if args.write:
        with open(args.write, "w", encoding="utf-8") as handle:
            handle.write(text)
    sys.stdout.write(text)


if __name__ == "__main__":
    main(sys.argv[1:])
