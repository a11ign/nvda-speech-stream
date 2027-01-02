"""What the add-on records about NVDA's browse-mode buffer (A11-964): its changes, and what it holds as a read starts.

Nothing here imports NVDA: `__init__.py` reads the buffer and hands the values in.
"""

import collections
import threading

COALESCE_MS = 20.0  # changes closer than this are sent as one `bufferChange`
MAX_CHANGES = 200  # changes of one document kept between two speech events
MAX_FIELDS = 5000  # control fields of one snapshot
MAX_TEXT = 100_000  # characters of one snapshot
MAX_KEPT = 60  # different changes of one document whose surroundings are kept
MAX_CHANGED_TEXT = 2000  # characters kept of the text a change took out, and of what it put in
AROUND = 200  # characters kept on each side of a change, in NVDA's offsets


class Document:
    """One document's number and the changes of its buffer. Only NVDA's main thread touches it."""

    def __init__(self):
        self.number = None  # given when the focus is first in it
        self.count = 0
        self._recent = collections.deque(maxlen=MAX_CHANGES)
        self._unreported = 0
        self.around = Around()
        self.tree = None  # a `tree.Kept`, with `treeRecording`

    def counted(self):
        """One more change, of which nothing else is kept."""
        self.count += 1

    def changed(self, t, length):
        self.counted()
        self._unreported += 1
        self._recent.append([round(t, 3), length])

    def take(self):
        """(the changes since the last take as [t, text length], how many older ones did not fit)."""
        recent, omitted = list(self._recent), self._unreported - len(self._recent)
        self._recent.clear()
        self._unreported = 0
        return recent, omitted


class Around:
    """Where one document's text changed, from its first snapshot on (A11-966). Only NVDA's main thread touches it.

    Each different change (offset, text taken out, text put in) is kept once, so one that keeps coming back does not push
    out a later, rarer one. What is kept or counted is handed out by `take`, once.
    """

    def __init__(self):
        self.text = None  # the document's whole text as last read, held from the first snapshot on
        self._seen = set()
        self._start_over()

    def _start_over(self):
        self._records = []
        self._counts = {"repeated": 0, "unchanged": 0, "omitted": 0, "unread": 0}
        self._ms_max = self._ms_sum = 0.0

    def hold(self, text):
        self.text = text

    def compare(self, text):
        """The change from the held text to `text` as (offset, taken out, put in), when it is one to keep, else None.

        `text` is held from here on. The offset is in NVDA's unit.
        """
        old, self.text = self.text, text
        if old == text:
            self._counts["unchanged"] += 1
            return None
        start = _common_start(old, text)
        end = _common_end(old, text, min(len(old), len(text)) - start)
        change = (_utf16_length(old[:start]), old[start:len(old) - end], text[start:len(text) - end])
        if change in self._seen:
            self._counts["repeated"] += 1
        elif len(self._seen) >= MAX_KEPT:
            self._counts["omitted"] += 1
        else:
            self._seen.add(change)
            return change
        return None

    def keep(self, t, change, surroundings):
        """`surroundings` is what `summarise_fields` says of `surrounding_offsets(change)`, or why it could not be read."""
        offset, removed, inserted = change
        self._records.append({
            "t": round(t, 3), "offset": offset,
            "removed": removed[:MAX_CHANGED_TEXT], "removedLength": _utf16_length(removed),
            "inserted": inserted[:MAX_CHANGED_TEXT], "insertedLength": _utf16_length(inserted),
            **surroundings,
        })

    def unread(self):
        """A change whose text could not be read: the next one is compared with the text before both."""
        self._counts["unread"] += 1

    def took(self, ms):
        self._ms_max = max(self._ms_max, ms)
        self._ms_sum += ms

    def take(self):
        """What a speech event says of the changes since the last one."""
        said = {"around": self._records, "aroundCounts": self._counts, "changeMs": {"max": self._ms_max, "sum": round(self._ms_sum, 3)}}
        self._start_over()
        return said


def surrounding_offsets(change, length):
    """The offsets to read around a change, in a text that now has `length` characters in NVDA's unit."""
    offset, _, inserted = change
    end = offset + _utf16_length(inserted[:MAX_CHANGED_TEXT]) + AROUND
    return max(0, offset - AROUND), min(length, end)


def _common_start(old, new):
    """How many characters the two texts share at the start. Halving compares whole slices, far faster than one at a time."""
    low, high = 0, min(len(old), len(new))
    while low < high:
        middle = (low + high + 1) // 2
        if old[low:middle] == new[low:middle]:
            low = middle
        else:
            high = middle - 1
    return low


def _common_end(old, new, most):
    """How many characters the two texts share at the end, `most` at the very most."""
    low, high = 0, most
    while low < high:
        middle = (low + high + 1) // 2
        if old[len(old) - middle:len(old) - low] == new[len(new) - middle:len(new) - low]:
            low = middle
        else:
            high = middle - 1
    return low


class ChangeSender:
    """Sends `bufferChange`: at once when the last one is old enough, and otherwise when `poll` finds it has become so.

    A buffer that never stops changing is therefore still reported, at most once every COALESCE_MS, and the newest count of
    each document is always sent.
    """

    def __init__(self, send, clock, coalesce_ms=COALESCE_MS):
        self._send = send  # send(document, count, ms, **at)
        self._clock = clock
        self._coalesce_ms = coalesce_ms  # 0 where each change must stand at its place among the other events (A11-1296)
        self._lock = threading.Lock()
        self._pending = {}  # document number -> (its newest count, what reading that change took, what held then), not yet sent
        self._sent_at = float("-inf")

    def changed(self, document, count, ms, at=None):
        with self._lock:
            self._pending[document] = (count, ms, at or {})
        self.poll()

    def poll(self):
        with self._lock:
            now = self._clock()
            if not self._pending or now - self._sent_at < self._coalesce_ms:
                return
            self._sent_at = now
            pending, self._pending = self._pending, {}
            for document, (count, ms, at) in pending.items():
                self._send(document, count, ms, **at)


def _utf16_length(text):
    """The length in the unit of NVDA's buffer offsets."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def _name_of(value):
    """An NVDA enum member by its name, anything else as text."""
    return str(getattr(value, "name", value))


def _number(value):
    """NVDA hands a node's identifier over as text."""
    return None if value is None else int(value)


def _describe_control(field, at):
    return {
        "role": _name_of(field.get("role")),
        "name": field.get("name"),
        "level": field.get("level"),
        "landmark": field.get("landmark"),
        "states": sorted(_name_of(state) for state in field.get("states") or ()),
        "docHandle": _number(field.get("controlIdentifier_docHandle")),
        "node": _number(field.get("controlIdentifier_ID")),
        "tag": field.get("IAccessible2::attribute_tag"),
        "id": field.get("IAccessible2::attribute_id"),
        "class": field.get("IAccessible2::attribute_class"),
        "at": at,
        "end": None,
    }


def summarise_fields(items, start=0):
    """A `getTextWithFields()` result as its text and its control fields, each with the offsets it starts and ends at.

    The field summary of `measure/architecture/buffer-probe` with the text and the offsets added. `items` is a list of `str`
    and field commands (anything with `.command` and `.field`). `start` is the offset the items begin at.
    """
    text, offset, controls, open_controls, dropped = [], start, [], [], 0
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
