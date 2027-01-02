"""What the add-on keeps of the tree NVDA had, with the setting `treeRecording` (A11-1139): its bounds, numbering and
packing, and what is asked of each object of a focus chain.

Nothing here imports NVDA: `__init__.py` reads the buffer and finds the chain, and hands the values in.
"""

import base64
import zlib

MAX_BUFFERS = 512  # buffers kept of one document: 64 was what dropped every buffer A11-1139 lost (A11-1296)
MAX_PACKED = 24 * 1024 * 1024  # characters of packed buffers sent in one session
FOCUS_MS = 300.0  # the longest one focus chain is read for, checked before each object
MAX_FOCUS_TEXT = 10_000  # characters kept of one object's text
MAX_TARGETS = 10  # targets kept of one relation


class Kept:
    """What is remembered of one document's buffers."""

    def __init__(self):
        self.key = None  # what the last read was of: see `Buffers.number_of`
        self.number = None  # that read's number, None when a bound left it out
        self.cut = None  # the bound that left it out, `documentFull` or `sessionFull`
        self.count = 0  # buffers of this document that were kept


class Buffers:
    """Numbers and packs the buffers of a session, and holds each until a speech event takes it. Only NVDA's main thread
    touches it."""

    def __init__(self, clock):
        self._clock = clock  # milliseconds
        self._numbers = 0
        self._packed = 0
        self._unsent = []
        self._audience = 0  # moves when a client joins: see `forget`
        self._start_cuts()

    def forget(self):
        """Makes every document's next read a new one, so that a client that has just joined is sent what it names.
        Called from the sender's thread, and only ever counts up."""
        self._audience += 1

    def _start_cuts(self):
        self._cut = {"documentFull": 0, "sessionFull": 0}

    def number_of(self, document, kept, key, read):
        """The number of the buffer `document` has now, or None when a bound leaves it out.

        `key` is whatever tells one state of the buffer from another; `read()` gives its markup, and is called only when the
        key differs from the last read's. What `read` raises is the caller's, and nothing is remembered of that key.
        """
        key = (self._audience, key)
        if key == kept.key:
            return kept.number
        number = cut = None
        if kept.count >= MAX_BUFFERS:
            cut = "documentFull"
        elif self._packed >= MAX_PACKED:
            cut = "sessionFull"
        else:
            number = self._keep(document, kept, read)
            cut = None if number else "sessionFull"  # the one bound that is only known once the markup is packed
        if cut:
            self._cut[cut] += 1
        kept.key, kept.number, kept.cut = key, number, cut
        return number

    def _keep(self, document, kept, read):
        started = self._clock()
        markup = read()
        read_at = self._clock()
        data = markup.encode("utf-8", "surrogatepass")
        packed = base64.b64encode(zlib.compress(data)).decode("ascii")
        packed_at = self._clock()
        if self._packed + len(packed) > MAX_PACKED:
            return None
        self._packed += len(packed)
        self._numbers += 1
        kept.count += 1
        self._unsent.append({
            "number": self._numbers, "document": document, "packed": packed, "bytes": len(data),
            "readMs": round(read_at - started, 3), "packMs": round(packed_at - read_at, 3),
        })
        return self._numbers

    def take(self):
        """The buffers not yet sent, and what the bounds left out since the last take."""
        buffers, cut = self._unsent, self._cut
        self._unsent = []
        self._start_cuts()
        return buffers, cut


def read_chain(chain, read, clock):
    """`read(obj)` of each object of `chain`, the focus first, until FOCUS_MS is spent; `omitted` counts the rest."""
    started = clock()
    objects = []
    for obj in chain:
        if clock() - started >= FOCUS_MS:
            break
        objects.append(read(obj))
    return {"objects": objects, "omitted": len(chain) - len(objects), "ms": round(clock() - started, 3)}


def asks_for_focus(trigger):
    """Whether this speech comes with the focus chain: a focus event's, or NVDA+Tab's."""
    if trigger["kind"] == "event":
        return trigger["name"] in ("gainFocus", "focusEntered")
    return trigger["kind"] == "key" and sorted(trigger["key"].lower().split("+")) == ["nvda", "tab"]


def _ask(answer, field, read):
    """Puts `read()` in `answer[field]`. One question the browser cannot answer is said under `errors`, and the rest are asked."""
    try:
        answer[field] = read()
    except Exception as error:
        answer.setdefault("errors", {})[field] = repr(error)


def read_object(obj, normalize):
    """What the browser answers now of one NVDA object: the raw values, not NVDA's reading of them.

    `normalize` is NVDA's `normalizeIAccessible`, which makes a relation's target an IAccessible2.
    """
    answer = {}
    try:
        acc, child = obj.IAccessibleObject, obj.IAccessibleChildID
    except Exception as error:  # not an IAccessible object, or one that died
        return {"errors": {"object": repr(error)}}
    for field, read in (
        ("msaaRole", lambda: acc.accRole(child)),
        ("msaaStates", lambda: acc.accState(child)),
        ("name", lambda: acc.accName(child)),
        ("value", lambda: acc.accValue(child)),
        ("description", lambda: acc.accDescription(child)),
        ("shortcut", lambda: acc.accKeyboardShortcut(child)),
        ("location", lambda: list(acc.accLocation(child))),  # left, top, width, height on the screen
        ("ia2Role", lambda: acc.role()),
        ("ia2States", lambda: acc.states),
        ("attributes", lambda: acc.attributes),
        ("uniqueID", lambda: acc.uniqueID),
        ("relations", lambda: _relations(obj, normalize)),
    ):
        _ask(answer, field, read)
    if hasattr(obj, "IAccessibleTextObject"):  # an object with no text interface has no `text` at all
        _ask(answer, "text", lambda: _text(obj.IAccessibleTextObject))
    return answer


def _relations(obj, normalize):
    """Each relation's type and its first MAX_TARGETS targets, with how many it has."""
    relations = []
    for relation in obj._IA2Relations:
        count = relation.nTargets
        targets = []
        for index in range(min(count, MAX_TARGETS)):
            target = {}
            _ask(target, "uniqueID", lambda: normalize(relation.target(index)).uniqueID)
            targets.append(target)
        relations.append({"type": relation.relationType, "count": count, "targets": targets})
    return relations


def _text(interface):
    """The object's own text, its caret and its selections, offsets as IAccessibleText counts them."""
    length = interface.nCharacters
    text = {"length": length, "text": interface.text(0, min(length, MAX_FOCUS_TEXT)) if length else ""}
    _ask(text, "caret", lambda: interface.caretOffset)
    _ask(text, "selections", lambda: [list(interface.Selection[index]) for index in range(interface.nSelections)])
    return text
