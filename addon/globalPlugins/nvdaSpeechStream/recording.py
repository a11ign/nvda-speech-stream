"""What the add-on records about NVDA's browse-mode buffer (A11-964): its changes, and what it holds as a read starts.

Nothing here imports NVDA: `__init__.py` reads the buffer and hands the values in.
"""

import collections
import threading

COALESCE_MS = 20.0  # changes closer than this are sent as one `bufferChange`
MAX_CHANGES = 200  # changes of one document kept between two speech events
MAX_FIELDS = 400  # control fields of one snapshot
MAX_TEXT = 100_000  # characters of one snapshot


class Document:
    """One document's number and the changes of its buffer. Only NVDA's main thread touches it."""

    def __init__(self):
        self.number = None  # given when the focus is first in it
        self.count = 0
        self._recent = collections.deque(maxlen=MAX_CHANGES)
        self._unreported = 0

    def changed(self, t, length):
        self.count += 1
        self._unreported += 1
        self._recent.append([round(t, 3), length])

    def take(self):
        """(the changes since the last take as [t, text length], how many older ones did not fit)."""
        recent, omitted = list(self._recent), self._unreported - len(self._recent)
        self._recent.clear()
        self._unreported = 0
        return recent, omitted


class ChangeSender:
    """Sends `bufferChange`: at once when the last one is old enough, and otherwise when `poll` finds it has become so.

    A buffer that never stops changing is therefore still reported, at most once every COALESCE_MS, and the newest count of
    each document is always sent.
    """

    def __init__(self, send, clock):
        self._send = send  # send(document, count, ms)
        self._clock = clock
        self._lock = threading.Lock()
        self._pending = {}  # document number -> (its newest count, what reading that change took), not yet sent
        self._sent_at = float("-inf")

    def changed(self, document, count, ms):
        with self._lock:
            self._pending[document] = (count, ms)
        self.poll()

    def poll(self):
        with self._lock:
            now = self._clock()
            if not self._pending or now - self._sent_at < COALESCE_MS:
                return
            self._sent_at = now
            pending, self._pending = self._pending, {}
            for document, (count, ms) in pending.items():
                self._send(document, count, ms)


def _utf16_length(text):
    """The length in the unit of NVDA's buffer offsets."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def _name_of(value):
    """An NVDA enum member by its name, anything else as text."""
    return str(getattr(value, "name", value))


def _describe_control(field, at):
    return {
        "role": _name_of(field.get("role")),
        "name": field.get("name"),
        "level": field.get("level"),
        "landmark": field.get("landmark"),
        "states": sorted(_name_of(state) for state in field.get("states") or ()),
        "at": at,
        "end": None,
    }


def summarise_fields(items):
    """A `getTextWithFields()` result as its text and its control fields, each with the offsets it starts and ends at.

    The field summary of `measure/architecture/buffer_probe` with the text and the offsets added. `items` is a list of `str`
    and field commands (anything with `.command` and `.field`).
    """
    text, offset, controls, open_controls, dropped = [], 0, [], [], 0
    for item in items:
        if isinstance(item, str):
            text.append(item)
            offset += _utf16_length(item)
            continue
        command = getattr(item, "command", None)
        if command == "controlStart":
            control = None
            if len(controls) < MAX_FIELDS:
                control = _describe_control(getattr(item, "field", None) or {}, offset)
                controls.append(control)
            else:
                dropped += 1
            open_controls.append(control)
        elif command == "controlEnd" and open_controls:
            control = open_controls.pop()
            if control:
                control["end"] = offset
    whole = "".join(text)
    return {"text": whole[:MAX_TEXT], "textTruncated": len(whole) > MAX_TEXT, "controls": controls, "controlsDropped": dropped}
