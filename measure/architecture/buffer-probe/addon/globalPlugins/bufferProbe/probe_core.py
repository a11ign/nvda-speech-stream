"""The parts of the buffer probe that need no NVDA: flattening speech and summarising fields. Tested without NVDA (A11-800)."""

MAX_FIELDS = 400


def sequence_repr(sequence):
    """A speech sequence as `repr` of the list, the form NVDA's own log and the stream's `raw` use, so `compare.canonical` reads it."""
    return repr(list(sequence))


def summarise_fields(items):
    """What a `getTextWithFields()` result holds, counted and listed: text runs, and each control field's role, name, level and states.

    `items` is a list of `str` and field commands (anything with `.command` and `.field`). Only counts and the first MAX_FIELDS
    descriptors are returned, so a page's dump stays small and holds no more than the hand-written page says.
    """
    text_runs = 0
    text_chars = 0
    controls = []
    format_changes = 0
    for item in items:
        if isinstance(item, str):
            text_runs += 1
            text_chars += len(item)
            continue
        command = getattr(item, "command", None)
        field = getattr(item, "field", None) or {}
        if command == "controlStart" and len(controls) < MAX_FIELDS:
            controls.append(describe_control(field))
        elif command == "formatChange":
            format_changes += 1
    roles = {}
    for control in controls:
        roles[control["role"]] = roles.get(control["role"], 0) + 1
    return {"textRuns": text_runs, "textChars": text_chars, "controlStarts": len(controls), "formatChanges": format_changes, "roles": roles, "controls": controls}


def describe_control(field):
    states = field.get("states") or ()
    return {
        "role": str(getattr(field.get("role"), "name", field.get("role"))),
        "name": field.get("name"),
        "level": field.get("level"),
        "landmark": field.get("landmark"),
        "states": sorted(str(getattr(state, "name", state)) for state in states),
    }
