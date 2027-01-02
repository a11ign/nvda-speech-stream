"""Stand-ins for the NVDA modules the add-on imports, so its tests run on any machine. They model only what the add-on touches."""

import sys
import types


class Action:
    def __init__(self):
        self.handlers = []

    def register(self, handler):
        self.handlers.append(handler)

    def unregister(self, handler):
        self.handlers.remove(handler)

    def notify(self, **kwargs):
        for handler in list(self.handlers):
            handler(**kwargs)


class Decider(Action):
    def decide(self, **kwargs):
        return all(handler(**kwargs) is not False for handler in list(self.handlers))


class Named:
    def __init__(self, name):
        self.name = name


class Obj:
    # NVDA's defaults: an object may have a tree interceptor, and has no class to make one of.
    sleepMode, shouldCreateTreeInterceptor, treeInterceptor, appModule = False, True, None, None

    @property
    def treeInterceptorClass(self):
        raise NotImplementedError

    def __init__(self, name, role="LINK", states=("FOCUSABLE",), parent=None, location=None, windowHandle=1):
        self.name, self.role, self.states = name, Named(role), [Named(state) for state in states]
        self.parent = parent
        self.location, self.windowHandle = location, windowHandle


class Rect:
    """NVDA's `RectLTWH`: a place on the screen. `ORIGINS` says where each window's client area starts."""

    ORIGINS = {1: (100, 50), 2: (300, 200)}

    def __init__(self, left, top, width, height):
        self.left, self.top, self.width, self.height = left, top, width, height

    def toClient(self, hwnd):
        x, y = self.ORIGINS[hwnd]
        return Rect(self.left - x, self.top - y, self.width, self.height)


class Node:
    """One element of a page as the browser holds it. NVDA makes a fresh object of it each time it asks."""

    def __init__(self, role, name="", parent=None, **traits):
        self.role, self.name, self.parent, self.traits = role, name, parent, traits

    def holds(self, node):
        return node is not None and (node is self or self.holds(node.parent))

    def is_in_application(self):
        return self.role == "APPLICATION" or (self.parent is not None and self.parent.is_in_application())


class WebObject(Obj):
    """NVDA's object of a node: equal to another of the same node, its parent looked up once and then kept, its tree
    interceptor looked up until `setFocusObject` sets it."""

    def __init__(self, nvda, node):
        self.nvda, self.node = nvda, node
        self.role, self.name, self.states = Named(node.role), node.name, []
        self.location, self.windowHandle = None, 1
        self.__dict__.update(node.traits)

    def __eq__(self, other):
        return isinstance(other, WebObject) and other.node is self.node

    __hash__ = object.__hash__

    @property
    def parent(self):
        if "_parent" not in self.__dict__:
            node = self.nvda.parent_of(self.node)
            self._parent = node and WebObject(self.nvda, node)
        return self._parent

    container = parent

    @property
    def treeInterceptorClass(self):
        return VirtualBuffer

    @property
    def treeInterceptor(self):
        if "_interceptor" in self.__dict__:
            return self._interceptor
        return self.nvda.interceptor_of(self.node)

    @treeInterceptor.setter
    def treeInterceptor(self, interceptor):
        self._interceptor = interceptor


class BrowseModeTreeInterceptor:
    """NVDA's base of the documents that have a browse and a focus mode."""


class UIABrowseModeDocument(BrowseModeTreeInterceptor):
    """NVDA's web document read through UIA."""
    isReady = True
    passThrough = False


class TextInfo:
    """What the add-on reads of an NVDA offsets TextInfo."""

    def __init__(self, buffer, position):
        length = utf16_length("".join(item for item in buffer.items if isinstance(item, str)))
        if isinstance(position, Offsets):
            self._startOffset, self._endOffset = position.startOffset, position.endOffset
        else:
            self._startOffset, self._endOffset = (buffer.caret, buffer.caret) if position == "caret" else (0, length)
        self._items, self._buffer = buffer.items, buffer

    def copy(self):
        return TextInfo(self._buffer, Offsets(self._startOffset, self._endOffset))

    def collapse(self):
        self._endOffset = self._startOffset

    def _line_at(self, offset):
        """Where the line holding this offset starts and ends: a line here ends after its newline."""
        start = 0
        for line in "".join(item for item in self._items if isinstance(item, str)).splitlines(keepends=True):
            end = start + utf16_length(line)
            if offset < end:
                return start, end
            start = end
        return start, start

    def expand(self, unit):
        assert unit == "line"
        self._startOffset, self._endOffset = self._line_at(self._startOffset)

    def move(self, unit, direction):
        """Forward only, to the next line's start: like NVDA's, it does not move from the last line, and returns 0."""
        assert unit == "line" and direction == 1
        end = self._line_at(self._startOffset)[1]
        if end >= utf16_length("".join(item for item in self._items if isinstance(item, str))):
            return 0
        self._startOffset = self._endOffset = end
        return 1

    def _getFieldIdentifierFromOffset(self, offset):
        """The innermost node at this offset. Its ID is where it is in `places`, but the document's own is `rootID`."""
        nodes = [(end - start, index) for index, (start, end, _) in enumerate(self._buffer.places) if start <= offset < end]
        if not nodes:
            raise LookupError("no node at offset %d" % offset)
        index = min(nodes)[1]
        return self._buffer.rootDocHandle, self._buffer.rootID if index == self._buffer.document_node else index

    @property
    def location(self):
        """The place of the innermost node at this range's start, as NVDA's IAccessible2 buffer asks the browser for it."""
        ID = self._getFieldIdentifierFromOffset(self._startOffset)[1]
        return self._buffer.places[self._buffer.document_node if ID == self._buffer.rootID else ID][2]

    @property
    def obj(self):
        return self._buffer

    @property
    def text(self):
        return self._getTextRange(self._startOffset, self._endOffset)

    def getTextWithFields(self):
        return self._getFieldsInRange(self._startOffset, self._endOffset)

    def _getTextRange(self, start, end):
        return "".join(item for item in self.items_in(start, end) if isinstance(item, str))

    def _getFieldsInRange(self, start, end):
        if self._buffer.header_cell:  # NVDA reads a table cell's header text while it reads the fields
            self._buffer.makeTextInfo(Offsets(*self._buffer.header_cell)).text
        return self.items_in(start, end)

    def items_in(self, start, end):
        """The items of this range, and like NVDA's the start and end of each control that reaches into it."""
        items, offset, open_controls = [], 0, []
        for item in self._items:
            if isinstance(item, str):
                encoded = item.encode("utf-16-le", "surrogatepass")
                first, last = max(start - offset, 0), max(end - offset, 0)
                part = encoded[first * 2:last * 2].decode("utf-16-le", "surrogatepass")
                offset += len(encoded) // 2
                if part:
                    items.append(part)
            elif item.command == "controlStart":
                open_controls.append((len(items), offset))
                items.append(item)
            else:
                index, started = open_controls.pop()
                if started < end and offset > start:
                    items.append(item)
                else:
                    del items[index:]  # the control ends before the range or starts after it
        return items


class Offsets:
    def __init__(self, startOffset, endOffset):
        self.startOffset, self.endOffset = startOffset, endOffset


def utf16_length(text):
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


class VirtualBuffer(BrowseModeTreeInterceptor):
    """NVDA's buffer of a web document: its text and fields, its cursor, and the method a change arrives in."""

    isLoading, isReady, passThrough, VBufHandle = False, True, False, 1
    rootDocHandle, rootID = 1, -1
    document_node = None  # which of `places` is the document itself
    header_cell = None  # the offsets of a header NVDA reads with every read of the fields
    markup_reads = 0  # how often the whole buffer's markup was asked for

    def __init__(self, items=("Home",), caret=0, places=()):
        self.items, self.caret, self.updates = list(items), caret, 0
        self.places = list(places)  # (start, end, Rect) of each node

    def makeTextInfo(self, position):
        return TextInfo(self, position)

    def _handleUpdate(self):
        self.updates += 1

    def _iterNodesByAttribs(self, attribs, direction="next", pos=None, nodeType=None):
        """Yields a found item for each of `places` that starts after `pos`."""
        origin = None if pos is None else pos._startOffset
        ordered = self.places[::-1] if direction == "previous" else self.places
        for start, end, _ in ordered:
            if origin is None or (start < origin if direction == "previous" else start > origin):
                yield types.SimpleNamespace(textInfo=self.makeTextInfo(Offsets(start, end)))


class CallCancelled(Exception):
    pass


class Nvda:
    """One fake NVDA: the modules, the queues and the objects a test steers."""

    def __init__(self):
        self.pending_events = False
        self.queue = []
        self.focus = Obj("Home")
        self.caret = self.focus
        self.emulated = []
        self.scripts = {}  # key name -> what its script does, queued as NVDA queues a script
        self.queued_events, self.logged, self.warned = [], [], []
        self.real_focus, self.foreground, self.cancel_focus = Obj("editor"), 1, False
        self.markup_of = None  # buffer handle -> the buffer whose markup `VBuf_getTextInRange` gives
        self.ancestors, self.interceptors = [], []  # the focus's ancestors, and the running tree interceptors
        self.cancel_parent_of = None  # a node whose next parent lookup the watchdog cancels
        self.cancel_containment_of = None  # a node whose interceptor's next "is this in you" question the watchdog cancels
        self.cancel_object_with_focus = False  # the watchdog cancels the next `objectWithFocus`
        self.hung_windows = set()  # the windows whose app Windows calls hung
        self.window_classes = {}  # window -> its class, where it is not a browser's own
        self.pending_gain_focus = False  # a `gainFocus` is in NVDA's queue and has not run
        self.modules = self._modules()

    def _modules(self):
        nvda = self
        module = lambda name, **attrs: types.SimpleNamespace(__name__=name, **attrs)  # noqa: E731
        extensions = module("speech.extensions", pre_speech=Action(), pre_speechQueued=Action(), speechCanceled=Action())
        manager = module("manager", emulateGesture=lambda gesture: nvda.emulated.append(gesture) or nvda.on_emulate(gesture))
        input_core = module("inputCore", decide_executeGesture=Decider(), decide_handleRawKey=Decider(), manager=manager)
        keyboard = module("keyboardHandler", KeyboardInputGesture=module("KeyboardInputGesture", fromName=lambda name: Gesture(name)), getInputHkl=lambda: 0)
        user32 = module("winBindings.user32", MapVirtualKeyEx=lambda code, kind, layout: 0)
        win_bindings = types.ModuleType("winBindings")
        win_bindings.user32 = user32
        queue = module("queueHandler", eventQueue=nvda.queue, isPendingItems=lambda q: bool(q), queueFunction=lambda q, f, *a, **k: q.append((f, a, k)))
        event_handler = module("eventHandler", isPendingEvents=lambda name=None, *a: nvda.pending_gain_focus if name == "gainFocus" else nvda.pending_events, queueEvent=lambda name, obj: nvda.queued_events.append((name, obj)))
        desktop = module("desktop", windowHandle=0, objectWithFocus=nvda.object_with_focus)
        api = module("api", getFocusObject=lambda: nvda.focus, getCaretObject=lambda: nvda.caret, getDesktopObject=lambda: desktop, setFocusObject=nvda.set_focus, getFocusAncestors=lambda: nvda.ancestors)
        plugin = module("globalPluginHandler", GlobalPlugin=GlobalPlugin)
        synth = module("synthDriverHandler", synthDoneSpeaking=Action(), synthIndexReached=Action(), pre_synthSpeak=Action())
        nvwave = module("nvwave", decide_playWaveFile=Decider())
        offsets = module("textInfos.offsets", Offsets=Offsets)
        uia_browse_mode = module("UIAHandler.browseMode", UIABrowseModeDocument=UIABrowseModeDocument)
        uia_handler = types.ModuleType("UIAHandler")
        uia_handler.browseMode = uia_browse_mode
        speech = types.ModuleType("speech")
        speech.extensions = extensions
        local_lib = module("NVDAHelper.localLib", VBuf_getTextInRange=nvda.text_in_range)
        nvda_helper = types.ModuleType("NVDAHelper")
        nvda_helper.localLib = local_lib
        return {
            "NVDAHelper": nvda_helper, "NVDAHelper.localLib": local_lib,
            "IAccessibleHandler": module("IAccessibleHandler", normalizeIAccessible=lambda target: target),
            "speech": speech, "speech.extensions": extensions, "UIAHandler": uia_handler, "UIAHandler.browseMode": uia_browse_mode, "inputCore": input_core, "keyboardHandler": keyboard,
            "queueHandler": queue, "eventHandler": event_handler, "api": api, "globalPluginHandler": plugin,
            "synthDriverHandler": synth, "nvwave": nvwave,
            "exceptions": module("exceptions", CallCancelled=CallCancelled),
            "watchdog": module("watchdog", isAttemptingRecovery=False),
            "winBindings": win_bindings, "winBindings.user32": user32,
            "winUser": module("winUser", keybd_event=lambda *args: None, GA_ROOT=2, getForegroundWindow=lambda: nvda.foreground, getAncestor=lambda hwnd, flags: hwnd, isHungAppWindow=lambda hwnd: hwnd in nvda.hung_windows, getClassName=lambda hwnd: nvda.window_classes.get(hwnd, "Chrome_WidgetWin_1")),
            "logHandler": module("logHandler", log=module("log", info=nvda.logged.append, warning=nvda.warned.append)),
            "config": module("config", conf={"virtualBuffers": {"enableOnPageLoad": True}}),
            "textInfos": module("textInfos", POSITION_ALL="all", POSITION_CARET="caret", UNIT_LINE="line", offsets=offsets), "textInfos.offsets": offsets,
            "virtualBuffers": module("virtualBuffers", VirtualBuffer=VirtualBuffer, VirtualBufferTextInfo=TextInfo), "browseMode": module("browseMode", BrowseModeTreeInterceptor=BrowseModeTreeInterceptor), "versionInfo": module("versionInfo", version="2026.3.2"),
        }

    def text_in_range(self, handle, start, end, markup):
        """NVDA's `VBuf_getTextInRange` over the focused buffer: its text between the offsets, in one element when asked."""
        buffer = self.markup_of or self.focus.treeInterceptor
        buffer.markup_reads += 1
        assert buffer.VBufHandle == handle
        info = buffer.makeTextInfo(Offsets(start, end))  # not through `text`: the DLL is asked, not NVDA's own read
        text = "".join(item for item in info.items_in(start, end) if isinstance(item, str))
        return "<control>%s</control>" % text if markup else text

    def object_with_focus(self):
        if self.cancel_object_with_focus:
            self.cancel_object_with_focus = False
            raise CallCancelled("COM call cancelled")
        return WebObject(self, self.real_focus) if isinstance(self.real_focus, Node) else self.real_focus

    def interceptor_of(self, node):
        """The running interceptor whose document holds the node. None for a node in an `application`, which NVDA keeps out."""
        if node.is_in_application():
            return None
        return next((each for each in self.interceptors if each.root.holds(node)), None)

    def set_focus(self, obj):
        """NVDA's `api.setFocusObject`: the watchdog can cancel a COM call inside it."""
        if self.cancel_focus:
            raise CallCancelled("COM call cancelled")
        if isinstance(obj, WebObject):
            self._walk_ancestors(obj)
        else:
            self.ancestors = []
        self.focus = obj
        return True

    def _walk_ancestors(self, obj):
        """Up from the object until one is in the old focus line, whose ancestors are then reused; each new document gets
        its interceptor, and the object is told which holds it."""
        old = self.ancestors + [self.focus]
        kept, new, each = [], [], obj
        while each is not None:
            match = next((index for index in reversed(range(len(old))) if each == old[index]), None)
            if match is not None:
                kept = old[: match + 1]
                break
            new.insert(0, each)
            each = each.container
        self.ancestors = (kept + new)[:-1]
        for each in new:
            if each.role.name == "DOCUMENT" and each.shouldCreateTreeInterceptor and each.treeInterceptor is None:
                buffer = VirtualBuffer()
                buffer.root = each.node
                self.interceptors.append(buffer)
        if obj.node is self.cancel_containment_of:  # as `ChromeVBuf.__contains__`: a COM call that fails means "not in it"
            self.cancel_containment_of, obj.treeInterceptor = None, None
        else:
            obj.treeInterceptor = self.interceptor_of(obj.node)

    def parent_of(self, node):
        """As `accParent` does: a cancelled lookup returns None, and NVDA falls back to the window, past the document."""
        if node is not self.cancel_parent_of:
            return node.parent
        self.cancel_parent_of = None
        while node.parent is not None:
            node = node.parent
        return node

    def on_emulate(self, gesture):
        """What the fake NVDA does with an emulated key, like NVDA's executeGesture: run the deciders, then queue the script."""
        self.modules["inputCore"].decide_executeGesture.decide(gesture=gesture)
        script = self.scripts.get(gesture.displayName)
        if script:
            self.queue.append((lambda: gesture.executeScript(script), (), {}))

    def run_queue(self):
        while self.queue:
            func, args, kwargs = self.queue.pop(0)
            func(*args, **kwargs)

    def install(self):
        self._saved = {name: sys.modules.get(name) for name in self.modules}
        sys.modules.update(self.modules)

    def uninstall(self):
        for name, old in self._saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old
        for name in [n for n in sys.modules if n.startswith("nvdaSpeechStream") or n == "globalPlugins"]:
            del sys.modules[name]


class GlobalPlugin:
    def terminate(self):
        pass


class Gesture:
    isModifier = False
    vkCode, scanCode = 0, 0

    def __init__(self, name):
        self.identifiers = ["kb:" + name]
        self.displayName = name

    def executeScript(self, script):
        script()

    def send(self):
        pass


def load_stream():
    """The add-on's core module, loaded on its own (it imports no NVDA)."""
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parent / "globalPlugins" / "nvdaSpeechStream" / "stream.py"
    spec = importlib.util.spec_from_file_location("nvda_speech_stream_core", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
