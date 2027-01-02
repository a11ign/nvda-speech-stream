"""NVDA global plugin: streams what NVDA says and does, tagged with what caused it, as JSON lines. See docs/protocol.md.

This is the only file that imports NVDA. It feeds `stream.py`, and every handler catches its own errors: the add-on must
never break speech. Built into our NVDA 2026.3.2 (`nvda/`); the names it uses from NVDA are listed in NVDA_NAMES and
checked against NVDA's source at NVDA_TAG by `addon/test_nvda_names.py`.
"""

import collections
import contextlib
import ntpath
import os
import threading
import time
import weakref

import globalPluginHandler

from . import collect, recording, stream, tree

# Every NVDA module attribute this file reads. A test checks each against NVDA's source at the tag below, the one we build.
NVDA_TAG = "release-2026.3.2"
NVDA_NAMES = {
    "speech/extensions.py": ["pre_speech", "pre_speechQueued", "speechCanceled"],
    "speech/commands.py": ["IndexCommand"],
    "inputCore.py": ["decide_handleRawKey", "decide_executeGesture", "manager", "emulateGesture", "executeScript"],
    "synthDriverHandler.py": ["synthDoneSpeaking", "synthIndexReached", "pre_synthSpeak"],
    "nvwave.py": ["decide_playWaveFile"],
    "eventHandler.py": ["isPendingEvents", "queueEvent"],
    # a focus NVDA's watchdog took from it: see `_retake_focus`
    "exceptions.py": ["CallCancelled"],
    "watchdog.py": ["isAttemptingRecovery"],
    # the last two say whether a window's app answers: see `answers`
    "winUser.py": ["getForegroundWindow", "getAncestor", "GA_ROOT", "keybd_event", "isHungAppWindow", "getClassName"],
    "winBindings/user32.py": ["MapVirtualKeyEx"],  # a key's scan code: see `with_physical_keys`
    "NVDAObjects/__init__.py": ["objectWithFocus", "_get_parent", "_get_treeInterceptor", "_get_treeInterceptorClass", "shouldCreateTreeInterceptor", "_get_sleepMode", "_get_appModule"],
    # whether NVDA would have a tree interceptor for a document, and has one: see `lost_document`
    "treeInterceptorHandler.py": ["_get_passThrough", "update", "_get_isAlive"],
    "config/__init__.py": ["conf"],
    "appModules/wwahost.py": ["disableBrowseModeByDefault"],  # one of the app modules that set it: the base class has none
    "controlTypes/role.py": ["DOCUMENT"],  # the role of a web document: see `in_document`
    "logHandler.py": ["log"],
    "queueHandler.py": ["eventQueue", "isPendingItems", "queueFunction"],
    "api.py": ["getFocusObject", "getCaretObject", "setFocusObject", "getDesktopObject", "getFocusAncestors"],
    "browseMode.py": ["BrowseModeTreeInterceptor"],  # the documents that have a browse and a focus mode
    "UIAHandler/browseMode.py": ["UIABrowseModeDocument"],  # a web document NVDA reads through UIA: see `_read_api`
    # `passThrough` (from `_get_passThrough` above) says which of the two
    # the source of `isReady` and `isLoading`, and the one place a change to a buffer arrives
    "virtualBuffers/__init__.py": [
        "VirtualBuffer", "loadBuffer", "_get_isReady", "_handleUpdate", "_getFieldIdentifierFromOffset",
        # NVDA's reads of a buffer: its text, its fields and a search for an element (`read`, A11-1296)
        "VirtualBufferTextInfo", "_getTextRange", "_getFieldsInRange", "_iterNodesByAttribs",
    ],
    # where a node of an IAccessible2 buffer is on the screen (`near`, A11-1091)
    "virtualBuffers/gecko_ia2.py": ["Gecko_ia2_TextInfo", "_get_location"],
    "locationHelper.py": ["RectLTWH", "toClient"],
    "NVDAObjects/IAccessible/__init__.py": ["_get_location", "_get_states", "_get__IA2Relations"],  # the same, and the states, of the focus object
    "IAccessibleHandler/__init__.py": ["normalizeIAccessible"],  # a relation's target in the focus chain (A11-1139)
    "NVDAHelper/localLib.py": ["VBuf_getTextInRange"],  # the markup of a whole buffer (A11-1139)
    "textInfos/__init__.py": ["POSITION_ALL", "POSITION_CARET", "UNIT_LINE"],
    "textInfos/offsets.py": ["OffsetsTextInfo", "Offsets", "getTextWithFields", "_get_text", "expand", "move", "collapse", "copy"],  # whose `_startOffset` and `_endOffset` are the buffer's offsets
    "keyboardHandler.py": ["KeyboardInputGesture", "fromName", "getInputHkl", "send"],
    "globalPluginHandler.py": ["GlobalPlugin"],
    "versionInfo.py": ["version"],
}
# The NVDA events whose speech is tagged with them, and which are reported as `event` once NVDA has run them.
EVENTS = (
    "gainFocus", "focusEntered", "valueChange", "documentLoadComplete", "typedCharacter",
    "liveRegionChange", "alert", "nameChange", "stateChange",
)
POLL_SECONDS = 0.01
# A read-through starts with one and then presses the other: the buffer is snapshotted before the other runs.
READ_STARTS_AT = "control+home"
READS_WITH = "downarrow"
ANCESTORS_MAX = 100  # far deeper than a page nests: a chain of parents that loops ends here
MAPVK_VK_TO_VSC = 0  # `MapVirtualKeyEx`: from a virtual key to its scan code; NVDA's `winUser` has no name for it
# The add-on's own repairs of the focus for one foreground window, since a focus was last taken: in an app that stays hung
# each one can freeze NVDA again. One freeze has been seen to need three (A11-1215).
REPAIRS_MAX = 5
GHOST_CLASS = "Ghost"  # the window Windows puts in the place of a hung app's own, titled "... (Not Responding)"


def with_physical_keys(gesture):
    """Gives the gesture, and the modifiers its `send` presses, the scan codes a keyboard sends (A11-1130). NVDA makes a
    key named by text with scan code 0, and adds each modifier with 0 too: a page then reads an empty `code`. NVDA's own
    `send` still runs, so the keys, their order and its wait for them stay NVDA's."""
    import keyboardHandler
    import winUser
    from winBindings import user32

    layout = keyboardHandler.getInputHkl()

    def scan_code(vk, scan):
        return scan or user32.MapVirtualKeyEx(vk, MAPVK_VK_TO_VSC, layout)

    send = gesture.send

    def send_with_scan_codes():
        original = winUser.keybd_event
        winUser.keybd_event = lambda vk, scan, *rest: original(vk, scan_code(vk, scan), *rest)
        try:
            send()
        finally:
            winUser.keybd_event = original

    gesture.scanCode = scan_code(gesture.vkCode, gesture.scanCode)
    gesture.send = send_with_scan_codes
    return gesture


def answers(window):
    """Whether the window's app answers: Windows does not call it hung, and it is not Windows' stand-in for a hung one. NVDA
    makes only a plain window object of a hung one (`NVDAObjects/window/__init__.py`). Neither question sends the app anything."""
    import winUser

    return not winUser.isHungAppWindow(window) and winUser.getClassName(window) != GHOST_CLASS


def state_names(obj):
    return sorted(getattr(state, "name", str(state)) for state in obj.states)


def describe(obj, how):
    """The role, states and name of an NVDA object, how it was found, and the milliseconds reading them took."""
    started = time.perf_counter()
    info = {"how": how, "role": None, "states": [], "name": None}
    try:
        info["role"] = getattr(obj.role, "name", str(obj.role))
        info["states"] = state_names(obj)
        info["name"] = obj.name
    except Exception as error:  # an object that dies mid-read must not break speech
        info["error"] = repr(error)
    info["ms"] = round((time.perf_counter() - started) * 1000.0, 3)
    return info


def is_document(obj):
    return getattr(obj.role, "name", None) == "DOCUMENT"


def nearest_document(obj):
    """The object if it is a web document, else its nearest ancestor that is one, else None."""
    for _ in range(ANCESTORS_MAX):
        if obj is None:
            break
        if is_document(obj):
            return obj
        obj = obj.parent
    return None


def in_document(obj):
    """Whether the object is a web document or inside one."""
    return nearest_document(obj) is not None


def gets_interceptor(document):
    """NVDA's own rule for giving a document a tree interceptor (`treeInterceptorHandler.update`): not for an editable
    document or an `application`, for one. All the web interceptors have a browse mode, so its setting applies."""
    import config

    if document.sleepMode or not document.shouldCreateTreeInterceptor:
        return False
    try:
        document.treeInterceptorClass
    except NotImplementedError:
        return False
    return bool(config.conf["virtualBuffers"]["enableOnPageLoad"]) and not getattr(document.appModule, "disableBrowseModeByDefault", False)


def lost_document(obj):
    """Whether the object is in a document NVDA would read through a tree interceptor and has none for. NVDA is left so when
    its watchdog cancels a parent lookup: `accParent` returns None, the ancestors skip the document (A11-1075). Ask with an
    object just got from Windows: NVDA's own focus object has its parents cached."""
    document = nearest_document(obj)
    return document is not None and document.treeInterceptor is None and gets_interceptor(document)


def is_alive(interceptor):
    """False for an interceptor whose document is gone, which NVDA keeps until the focus moves. NVDA's own `isAlive` is true
    while loading. An object with no `isAlive` at all counts as alive: each of NVDA's browse mode interceptors has one."""
    return getattr(interceptor, "isAlive", True)


def cut_off_from_document(focus, real):
    """Whether NVDA's focus object is held by no document although `real`, the focus just got from Windows, is held by a live
    one. NVDA is left so when its watchdog cancels the question whether a document holds the object: the answer is then no,
    and `setFocusObject` keeps that answer. An object NVDA keeps out of the document gets none when asked again either."""
    interceptor = getattr(real, "treeInterceptor", None)
    return interceptor is not None and is_alive(interceptor) and focus.treeInterceptor is None


def union(locations):
    """The smallest rectangle that holds all of these NVDA locations, as it is sent."""
    left, top = min(box.left for box in locations), min(box.top for box in locations)
    right, bottom = max(box.left + box.width for box in locations), max(box.top + box.height for box in locations)
    return {"left": left, "top": top, "width": right - left, "height": bottom - top}


def document_state(interceptor):
    """`loading`, `ready` or `none`: whether NVDA has the document of this tree interceptor to read."""
    if not is_alive(interceptor):
        return "none"
    loading = getattr(interceptor, "isLoading", False)  # only a virtual buffer loads; other documents are ready at once
    return "loading" if loading else "ready" if interceptor.isReady else "none"


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        import versionInfo

        folder = os.path.dirname(os.path.abspath(__file__))
        settings = stream.load_settings(os.path.join(folder, "settings.json"))
        self._streamer = stream.Streamer(settings, nvda_version=getattr(versionInfo, "version", ""), record_path=os.path.join(folder, settings["recordPath"]))
        self._streamer.on_command = self._queue_command
        self._streamer.on_ping = self._queue_ping
        self._tracker = stream.IdleTracker(self._streamer, self._busy, on_main=self._on_main, loading=self._loading)
        self._pending_raw = None
        self._contexts = []
        self._keys = collections.deque()  # the client's keys whose marker has not run yet, oldest first: NVDA runs them in this order
        self._hand_key = None  # the hand-pressed key whose script is running now
        self._scripts_running = 0  # keys' scripts on the stack now: speech made meanwhile is what a script itself said
        self._command_id = None
        self._command_settle = None
        self._emulated_key = None
        self._buffer = ("none", None)
        self._document = 0
        self._interceptor = None
        self._recording = settings["bufferRecording"]  # off, none of the buffer recording runs
        self._read_armed = False
        self._tree = tree.Buffers(self._streamer.now) if settings["treeRecording"] else None  # off, nothing of it is read
        self._tree_before = None  # the buffer as the last key's script found it
        if self._tree:
            self._streamer.on_client = self._tree.forget
        self._last_mode = None  # as last read on the main thread, for what happens off it
        self._unnoted = 0  # how deep in a read of the buffer we are: see `_inside_a_read`
        self._reads_cut = 0  # reads the session's bound left out, not yet said
        self._changes = recording.ChangeSender(
            lambda document, count, ms, **at: self._streamer.emit("bufferChange", document=document, count=count, ms=ms, **at),
            self._streamer.now, **({"coalesce_ms": 0.0} if self._tree else {}),
        )
        self._unwraps = []
        self._froze = False
        self._awaiting_answer = False  # the focus was looked at or taken while the app in front was hung (A11-1257)
        self._repair_queued = False  # the add-on's own repair is waiting in NVDA's queue
        self._repairs, self._repair_window = 0, None  # the repairs asked for that window since a focus was last taken
        self._nvda_set_focus = None  # NVDA's own `setFocusObject`, once ours is in its place
        self._collector = collect.MainThreadCollector(lambda func: self._queue("collect", func))
        self._stopped = threading.Event()
        self._hooks = []
        self._guard("_handleUpdate", self._wrap_updates)  # before the stream starts: its `hello` says whether changes are sent
        if self._tree and self._guard("eventOrder", self._watch_order):
            self._streamer.hello["eventOrder"] = True  # every key and read is sent (A11-1296): an older build sends neither
        self._streamer.hello["focusCommand"] = True  # a client may ask for the focus again (A11-973)
        self._streamer.hello["documentApi"] = True  # `buffer` and `pong` say which API the document is read through (A11-1046)
        self._streamer.hello["scriptSpeech"] = True  # `speech` says whether a key's script made it, in `inScript` (A11-1046)
        self._streamer.hello["nearLine"] = True  # a client may ask what is near the next line (A11-1091)
        try:
            self._streamer.start()
            self._register()  # last: nothing else is hooked into NVDA unless everything before it worked
        except Exception:
            self._unwrap_all()  # `terminate` is never called on a plugin that did not start
            raise
        self._collector.start()  # only with the poll that collects in its place
        threading.Thread(target=self._poll, name="nvdaSpeechStreamIdle", daemon=True).start()

    # --- wiring -------------------------------------------------------------------------------------------------

    def _register(self):
        import inputCore
        import nvwave
        import synthDriverHandler
        from speech import extensions

        for point, handler in (
            (extensions.pre_speech, self._on_pre_speech),
            (extensions.pre_speechQueued, self._on_queued),
            (extensions.speechCanceled, self._on_canceled),
            (inputCore.decide_executeGesture, self._on_gesture),
            (nvwave.decide_playWaveFile, self._on_wave),
            (synthDriverHandler.pre_synthSpeak, self._on_synth_speak),
            (synthDriverHandler.synthIndexReached, self._on_index),
            (synthDriverHandler.synthDoneSpeaking, self._on_audio_done),
        ):
            point.register(handler)
            self._hooks.append((point, handler))
        # Last, and each on its own: without them speech is still streamed.
        self._guard("setFocusObject", self._wrap_set_focus)

    def _replace(self, owner, name, replacement):
        """Puts `replacement` in the place of one of NVDA's functions, until `terminate`."""
        original = getattr(owner, name)
        setattr(owner, name, replacement)
        self._unwraps.append(lambda: setattr(owner, name, original))

    def _wrap_updates(self):
        """NVDA has no extension point for a change to a buffer, so its one method that receives them is wrapped."""
        import virtualBuffers

        buffers = virtualBuffers.VirtualBuffer
        original = buffers._handleUpdate
        plugin = self

        def handle_update(buffer):
            original(buffer)  # NVDA's own first, and outside our guard: what it raises is NVDA's
            plugin._guard("_handleUpdate", plugin._changed, buffer)

        self._replace(buffers, "_handleUpdate", handle_update)
        # Only now: a client takes silence after this for a buffer that did not change (A11-969).
        self._streamer.hello["bufferChanges"] = True

    # --- the order of events (A11-1296, `treeRecording`) -------------------------------------------------------

    def _watch_order(self):
        """Hooks NVDA's keyboard and its reads of a buffer, each undone with the wraps. True once all of them are on."""
        import inputCore
        import virtualBuffers

        raw_keys = inputCore.decide_handleRawKey
        raw_keys.register(self._on_raw_key)
        self._unwraps.append(lambda: raw_keys.unregister(self._on_raw_key))
        self._wrap_range_read(virtualBuffers.VirtualBufferTextInfo, "_getTextRange", "text")
        self._wrap_range_read(virtualBuffers.VirtualBufferTextInfo, "_getFieldsInRange", "fields")
        self._wrap_search(virtualBuffers.VirtualBuffer)
        return True

    def _wrap_range_read(self, owner, name, kind):
        original = getattr(owner, name)
        plugin = self

        def read(info, start, end):
            started = plugin._streamer.now()
            with plugin._inside_a_read():  # a table cell's headers are read from inside its fields: part of that read
                result = original(info, start, end)  # NVDA's own first: what it raises is NVDA's
            plugin._guard("read", plugin._note_read, kind, info.obj, started, start, end)
            return result

        self._replace(owner, name, read)

    def _wrap_search(self, owner):
        original = owner._iterNodesByAttribs
        plugin = self

        def search(buffer, attribs, direction="next", pos=None, nodeType=None):
            found = original(buffer, attribs, direction, pos, nodeType)
            return plugin._searched(buffer, found, pos)

        self._replace(owner, "_iterNodesByAttribs", search)

    def _searched(self, buffer, found, pos):
        """NVDA's search, each step of it noted: from where it started to the end of what it found."""
        while True:
            started = self._streamer.now()
            item = next(found, None)
            self._guard("read", self._note_search, buffer, started, pos, item)
            if item is None:
                return
            yield item

    def _note_search(self, buffer, started, pos, item):
        origin = None if pos is None else pos._startOffset
        if item is None:
            start, end = origin, None
        else:  # a search goes backwards too: the range is whatever lies between where it began and what it found
            found = item.textInfo
            start = None if origin is None else min(origin, found._startOffset)
            end = found._endOffset if origin is None else max(origin, found._endOffset)
        self._note_read("search", buffer, started, start, end)

    def _note_read(self, kind, buffer, started, start, end):
        if self._unnoted:
            return
        document = self._document_of(buffer)
        kept = self._streamer.add_read(
            started, self._streamer.now() - started, start, end,
            kind=kind, document=document.number, changes=document.count, mode=self._last_mode,
        )
        if not kept:
            self._reads_cut += 1

    @contextlib.contextmanager
    def _inside_a_read(self):
        """No read made inside is noted: the add-on's own are not NVDA's, and NVDA's inside another are part of it."""
        self._unnoted += 1
        try:
            yield
        finally:
            self._unnoted -= 1

    def _on_raw_key(self, vkCode=None, scanCode=None, extended=None, pressed=None, injected=None, **_):
        """On the keyboard hook's thread, so the mode is the one last read."""
        self._guard(
            "decide_handleRawKey", self._streamer.emit, "rawKey", vkCode=vkCode, scanCode=scanCode,
            extended=extended, injected=injected, pressed=pressed, mode=self._last_mode,
        )
        return True  # a Decider: True lets the key go on, and this one never blocks

    def _at_mode(self, on_main=True):
        """The `mode` an event carries with `treeRecording`, and nothing without it."""
        if not self._tree:
            return {}
        return {"mode": self._mode() if on_main else self._last_mode}

    def terminate(self):
        self._stopped.set()
        self._collector.stop()
        for point, handler in self._hooks:
            try:
                point.unregister(handler)
            except Exception:
                pass
        self._unwrap_all()
        self._streamer.stop()
        super().terminate()

    def _unwrap_all(self):
        while self._unwraps:  # each once, the last put on first: `terminate` may be asked twice
            self._unwraps.pop()()

    def _guard(self, where, func, *args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as error:
            try:
                # An id only while a key is being emulated: a handler failing later must not fail that key's step.
                self._streamer.emit("error", where=where, message=repr(error), commandId=self._command_id)
            except Exception:
                pass
            try:
                from logHandler import log

                log.warning(f"nvdaSpeechStream: {where} failed: {error!r}")  # an event alone reaches only a connected client
            except Exception:
                pass
            return None

    def _queue(self, where, func, *args):
        """Run `func` on NVDA's main thread, after everything already queued there."""
        import queueHandler

        queueHandler.queueFunction(queueHandler.eventQueue, self._guard, where, func, *args)

    def _busy(self):
        import eventHandler
        import queueHandler

        return bool(eventHandler.isPendingEvents()) or bool(queueHandler.isPendingItems(queueHandler.eventQueue))

    def _on_main(self, check):
        self._queue("idle", check)

    def _poll(self):
        while not self._stopped.wait(POLL_SECONDS):
            self._guard("idle", self._tracker.poll)
            self._guard("bufferChange", self._changes.poll)
            self._guard("focus", self._watch_for_recovery)
            self._guard("focus", self._watch_for_answer)
            self._guard("collect", self._collector.poll)

    # --- a focus NVDA lost (A11-964) ----------------------------------------------------------------------------

    def _wrap_set_focus(self):
        """When NVDA's watchdog cancels a COM call inside `setFocusObject`, NVDA logs the `gainFocus` as an error and drops it
        before any plugin sees it. It then has no focus object, and so no document, until the focus moves again."""
        import api
        import exceptions

        original = self._nvda_set_focus = api.setFocusObject
        plugin = self

        def set_focus(obj):
            try:
                taken = original(obj)
            except exceptions.CallCancelled:
                plugin._guard("setFocusObject", plugin._retake_focus, "setting it was cancelled")
                raise  # NVDA's to log, as before
            if taken:
                plugin._repairs = 0
            return taken

        self._replace(api, "setFocusObject", set_focus)

    def _watch_for_recovery(self):
        """On the poll thread, which runs while NVDA's main thread is stuck: a cancelled call may have been anywhere on the way
        to a focus event, so once NVDA has recovered the focus is looked at."""
        import watchdog

        if watchdog.isAttemptingRecovery:
            self._froze = True
        elif self._froze:
            self._froze = False
            self._queue("focus", self._check_focus)

    def _note_a_hung_app(self):
        """Call before Windows is asked where the focus is: a hung app is answered for with a plain window, its own or the
        stand-in's, and no recovery follows when it answers, so `_watch_for_answer` has to (A11-1257)."""
        import winUser

        foreground = winUser.getForegroundWindow()
        if foreground and not answers(foreground):
            self._awaiting_answer = True

    def _watch_for_answer(self):
        """On the poll thread: once the window in front answers again, the focus is looked at once more."""
        import winUser

        if not self._awaiting_answer:
            return
        foreground = winUser.getForegroundWindow()
        if foreground and answers(foreground):
            self._awaiting_answer = False  # before the check is queued: it may find the app hung again
            self._queue("focus", self._check_focus)

    def _check_focus(self):
        import eventHandler
        import winUser

        foreground = winUser.getForegroundWindow()
        if not foreground:
            return
        self._guard("focus", self._note_a_hung_app)
        if eventHandler.isPendingEvents("gainFocus"):  # a focus is on its way: look again once NVDA has run it
            self._queue("focus", self._check_focus)
            return
        reason = self._lost_to_a_freeze(foreground)
        if reason:
            self._retake_focus(reason)

    def _lost_to_a_freeze(self, foreground):
        """Why NVDA's focus has to be taken again, or None when a freeze lost nothing."""
        import api
        import winUser

        focus = api.getFocusObject()
        if focus is None or winUser.getAncestor(focus.windowHandle, winUser.GA_ROOT) != foreground:
            return "the foreground window has no focus object after a freeze"
        real = api.getDesktopObject().objectWithFocus()  # one object for both questions: Windows is asked once
        if lost_document(real):
            return "the document was lost in a freeze"
        if cut_off_from_document(focus, real):
            return "the focus was cut off from its document in a freeze"
        return None

    def _retake_focus(self, reason):
        """Queues one repair of the add-on's own, unless one is waiting already or the window has had `REPAIRS_MAX`."""
        import winUser
        from logHandler import log

        if self._repair_queued:
            return
        window = winUser.getForegroundWindow()
        if window != self._repair_window:
            self._repairs, self._repair_window = 0, window
        self._repairs += 1
        if self._repairs <= REPAIRS_MAX:
            self._queue("focus", self._repair_focus, reason)  # queued: by then NVDA has left its recovery
            self._repair_queued = True
        elif self._repairs == REPAIRS_MAX + 1:
            log.info(f"nvdaSpeechStream: {reason}: not taking the focus again, after {REPAIRS_MAX} repairs for window {window}")

    def _repair_focus(self, reason):
        self._repair_queued = False  # first: a repair that fails must not stop the next one
        self._queue_real_focus(reason)

    def _queue_real_focus(self, reason, command_id=None):
        """What NVDA itself does at start: asks Windows where the focus is, and queues that as a `gainFocus`. `focusRetaken`
        is sent whether or not there is an object, so a client that asked (`command_id`) always has its answer. The event is
        queued before the object is read, so reading a slow page does not hold the repair up; it cannot run until we return."""
        import api
        import eventHandler
        from logHandler import log

        self._guard("focus", self._note_a_hung_app)
        obj = self._guard("focus", lambda: api.getDesktopObject().objectWithFocus())
        found = obj is not None
        if found:
            eventHandler.queueEvent("gainFocus", obj)
            self._guard("focus", self._drop_cut_off_ancestors, obj)
        log.info(f"nvdaSpeechStream: {reason}: " + ("taking the focus again" if found else "no focus object was found to take"))
        self._streamer.emit(
            "focusRetaken", reason=reason, id=command_id, source=describe(obj, "focus") if found else None,
            inDocument=found and bool(self._guard("focus", in_document, obj)),
        )

    def _drop_cut_off_ancestors(self, obj):
        """For a lost document, puts NVDA's focus on the desktop, as NVDA does at its start. A `gainFocus` alone repairs nothing:
        `setFocusObject` finds the object in its old focus and keeps those ancestors. NVDA's own function, not our wrapper: taking
        the desktop must not start the count of repairs again."""
        import api
        from logHandler import log

        if lost_document(obj):
            log.info("nvdaSpeechStream: the focus's document is lost, walking all of its ancestors again")
            (self._nvda_set_focus or api.setFocusObject)(api.getDesktopObject())

    # --- what NVDA tells us -------------------------------------------------------------------------------------

    def _on_pre_speech(self, speechSequence=None, **_):
        self._guard("pre_speech", self._store_raw, speechSequence)

    def _store_raw(self, sequence):
        self._pending_raw = stream.serialise_sequence(sequence)[0]

    def _on_queued(self, speechSequence=None, priority=None, **_):
        self._guard("pre_speechQueued", self._send_speech, speechSequence, priority)

    def _send_speech(self, sequence, priority):
        raw, self._pending_raw = self._pending_raw, None
        _, text, commands = stream.serialise_sequence(sequence)
        trigger, source = self._resolve()
        read = self._recording and self._guard("buffer", self._buffer_now)
        if read:
            source["buffer"] = read
        snapshot = self._guard("snapshot", self._take_snapshot_of_key, trigger)
        if snapshot:
            source["snapshot"] = snapshot
        if self._tree:
            self._guard("tree", self._add_tree, source)
            if tree.asks_for_focus(trigger):
                self._guard("focusChain", self._add_focus_chain, source)
        self._tracker.note("speech")  # first: a poll between the two must not send an idle that this speech then re-arms
        # NVDA has by now rewritten each string for its symbol level and speech dictionaries: what is heard, and what NVDA Remote sends.
        strings = [item for item in sequence if isinstance(item, str) and item]
        self._streamer.emit("speech", raw=raw, strings=strings, text=text, commands=commands, priority=getattr(priority, "name", str(priority)), trigger=trigger, source=source, inScript=self._scripts_running > 0, **self._at_mode())

    def _on_canceled(self, **_):
        self._guard("speechCanceled", self._send_cancel)

    def _send_cancel(self):
        self._tracker.note("cancel")
        self._streamer.emit("cancel")

    def _on_wave(self, fileName=None, **_):
        self._guard("decide_playWaveFile", self._send_sound, fileName)
        return True  # a Decider: True lets the sound play, and this one never blocks

    def _send_sound(self, path):
        """NVDA speaks nothing for a change between browse and focus mode: it plays a sound, and only for a change."""
        self._tracker.note("sound")
        self._streamer.emit("sound", file=ntpath.basename(str(path)))

    def _on_synth_speak(self, speechSequence=None, **_):
        self._guard("pre_synthSpeak", self._send_synth_speak, speechSequence)

    def _send_synth_speak(self, sequence):
        self._streamer.emit("synthSpeak", indexes=[item.index for item in sequence if type(item).__name__ == "IndexCommand"])

    def _on_index(self, index=None, **_):
        self._guard("synthIndexReached", self._streamer.emit, "index", index=index)

    def _on_audio_done(self, **_):
        self._guard("synthDoneSpeaking", self._streamer.emit, "audioDone")

    # --- keys ---------------------------------------------------------------------------------------------------

    def _on_gesture(self, gesture=None, **_):
        self._guard("decide_executeGesture", self._send_gesture, gesture)
        return True  # a Decider: True lets the gesture run, and this one never blocks

    def _send_gesture(self, gesture):
        command_id, self._command_id = self._command_id, None
        settle_ms, self._command_settle = self._command_settle, None
        identifiers = list(getattr(gesture, "identifiers", []) or [])
        key = identifiers[-1].split(":", 1)[-1] if identifiers else getattr(gesture, "displayName", "")
        is_modifier = bool(getattr(gesture, "isModifier", False))
        event = self._streamer.emit("gesture", key=key, isModifier=is_modifier, commandId=command_id, **self._at_mode(on_main=command_id is not None))
        self._tracker.note("gesture", event["seq"], command_id, settle_ms)
        pressed = {"kind": "key", "key": key, "commandId": command_id, "seq": event["seq"], "isModifier": is_modifier}
        if self._recording and not is_modifier:
            self._guard("snapshot", self._watch_for_read, pressed)
        if not is_modifier:
            self._tree_before = None  # a key NVDA has no script for must not pass on the key's before it
        if command_id is not None:
            self._keys.append(pressed)
            self._emulated_key = pressed  # `_press` queues its marker once NVDA has queued the script
        if command_id is not None or not is_modifier:
            self._mark_around_script(gesture, pressed, by_hand=command_id is None)

    def _mark_around_script(self, gesture, pressed, by_hand):
        """`executeScript` is NVDA's own place to act around a key's script. What is said during the call is what the script
        said: a trigger of kind `key` also covers what an event handler says between the key and the script, such as a
        browser's notice (A11-1046).

        It also ends a key pressed by hand. NVDA queues that script only after the decider has returned, from the keyboard
        hook's thread, so no marker queued here is sure to run after it."""
        execute = gesture.executeScript

        def marked(script):
            if by_hand:
                self._hand_key = pressed
            if self._tree and not pressed["isModifier"]:  # here, on NVDA's main thread, and not in the decider, which a hand's key is not on
                self._tree_before = self._guard("tree", self._tree_state_before, pressed)
            self._scripts_running += 1
            try:
                execute(script)
            finally:
                self._scripts_running -= 1
                if by_hand:
                    self._hand_key = None
                    self._guard("scriptDone", self._script_done, pressed)

        gesture.executeScript = marked

    def _script_done(self, pressed):
        """The key's script has finished, and everything since its context began is that script's doing."""
        if pressed in self._keys:
            self._keys.remove(pressed)
        self._streamer.emit("scriptDone", commandId=pressed["commandId"], after=pressed["seq"], mode=self._mode())
        self._tracker.note("scriptDone")

    # --- the buffer (A11-964) -----------------------------------------------------------------------------------

    def _document_of(self, interceptor):
        """What is recorded of this interceptor's document."""
        document = getattr(interceptor, "_speechStreamDocument", None)
        if document is None:
            document = interceptor._speechStreamDocument = recording.Document()
        return document

    def _focused_document(self, interceptor):
        """The same, of the focused interceptor: it is numbered here, each time the focus has come to it from another."""
        document = self._document_of(interceptor)
        if self._interceptor is None or self._interceptor() is not interceptor:
            self._interceptor = weakref.ref(interceptor)
            self._document += 1
            document.number = self._document
        return document

    def _text_length(self, buffer):
        import textInfos

        return buffer.makeTextInfo(textInfos.POSITION_ALL)._endOffset

    def _cursor_offset(self, buffer):
        import textInfos

        return buffer.makeTextInfo(textInfos.POSITION_CARET)._startOffset

    def _focused_buffer(self):
        """The focused document when it is a virtual buffer that can be read, else None."""
        import api
        import virtualBuffers

        interceptor = getattr(api.getFocusObject(), "treeInterceptor", None)
        if not isinstance(interceptor, virtualBuffers.VirtualBuffer) or document_state(interceptor) != "ready":
            return None
        return interceptor

    def _changed(self, buffer):
        if not buffer.VBufHandle:  # NVDA's own method did nothing: the buffer was unloaded after this was queued
            return
        import api

        focused = getattr(api.getFocusObject(), "treeInterceptor", None) is buffer
        document = self._focused_document(buffer) if focused else self._document_of(buffer)
        ms = None
        if self._recording:
            ms = self._record_change(buffer, document)
        else:
            document.counted()  # no text and no length are read
        if document.number is not None:  # one the focus has never been in has no number a client could know it by
            self._changes.changed(document.number, document.count, ms, self._at_mode())

    def _record_change(self, buffer, document):
        """Keeps what `bufferRecording` keeps of one change, and returns the milliseconds that took."""
        started = time.perf_counter()
        with self._inside_a_read():
            document.changed(self._streamer.now(), self._text_length(buffer))
            if document.around.text is not None:
                self._guard("around", self._record_around, buffer, document.around)
        ms = round((time.perf_counter() - started) * 1000.0, 3)
        document.around.took(ms)
        return ms

    def _whole_text(self, buffer):
        import textInfos

        return buffer.makeTextInfo(textInfos.POSITION_ALL).text

    def _hold_text(self, buffer, around):
        """Holds the text the next changes are compared with. When it cannot be read the snapshot stays, and says why none will be."""
        try:
            around.hold(self._whole_text(buffer))
        except Exception as error:
            around.hold(None)  # an earlier read's text would make a change of everything since
            return {"aroundError": repr(error)}
        return {}

    def _record_around(self, buffer, around):
        """What changed, and what surrounds it now. A read that fails is counted or kept with the change, so a capture says so."""
        try:
            text = self._whole_text(buffer)
        except Exception:
            around.unread()
            raise
        change = around.compare(text)
        if change:
            around.keep(self._streamer.now(), change, self._surroundings(buffer, change))

    def _surroundings(self, buffer, change):
        import textInfos.offsets

        try:
            start, end = recording.surrounding_offsets(change, self._text_length(buffer))
            items = buffer.makeTextInfo(textInfos.offsets.Offsets(start, end)).getTextWithFields()
            return {"at": start, **recording.summarise_fields(items, start)}
        except Exception as error:
            return {"error": repr(error)}

    def _buffer_now(self):
        """What a speech event says of the buffer: the cursor, and the changes since the last speech event."""
        started = time.perf_counter()
        buffer = self._focused_buffer()
        if buffer is None:
            return None
        document = self._focused_document(buffer)
        offset = self._cursor_offset(buffer)
        since, omitted = document.take()
        return {
            "document": document.number, "t": round(self._streamer.now(), 3), "changes": document.count, "since": since,
            "omitted": omitted, "offset": offset, **document.around.take(), "ms": round((time.perf_counter() - started) * 1000.0, 3),
        }

    def _watch_for_read(self, pressed):
        """Before a key runs: the first `downArrow` of a client after a `control+home` takes the buffer as the read finds it."""
        key = pressed["key"].lower()
        # A client's key is emulated on NVDA's main thread, where the buffer may be read; a hand's is not.
        if key == READ_STARTS_AT:
            self._read_armed = True
        elif key == READS_WITH and self._read_armed and pressed["commandId"] is not None:
            self._read_armed = False
            pressed["snapshot"] = self._snapshot()

    def _snapshot(self):
        """The buffer's text, fields and cursor, or why they could not be read: a read with no snapshot says so."""
        started = time.perf_counter()
        try:
            with self._inside_a_read():
                snapshot = self._read_snapshot()
        except Exception as error:
            snapshot = {"error": repr(error)}
        snapshot["ms"] = round((time.perf_counter() - started) * 1000.0, 3)
        return snapshot

    def _read_snapshot(self):
        import textInfos

        buffer = self._focused_buffer()
        if buffer is None:
            return {"error": "the focus has no ready virtual buffer"}
        snapshot = recording.summarise_fields(buffer.makeTextInfo(textInfos.POSITION_ALL).getTextWithFields())
        document = self._document_of(buffer)
        snapshot.update(self._hold_text(buffer, document.around))
        snapshot["changes"] = document.count
        snapshot["offset"] = self._cursor_offset(buffer)
        snapshot["t"] = round(self._streamer.now(), 3)
        return snapshot

    def _take_snapshot_of_key(self, trigger):
        """The snapshot of the key that caused this speech, once: its first speech carries it."""
        for pressed in self._keys:
            if pressed["commandId"] == trigger.get("commandId"):
                return pressed.pop("snapshot", None)
        return None

    # --- the tree NVDA had (A11-1139, `treeRecording`) ----------------------------------------------------------

    def _tree_state(self):
        """The focused buffer as it is now: its number, cursor and document. None with no ready virtual buffer, and `error`
        where it could not be read."""
        started = time.perf_counter()
        try:
            state = self._read_tree_state()
        except Exception as error:
            state = {"error": repr(error)}
        if state:
            state["ms"] = round((time.perf_counter() - started) * 1000.0, 3)
        return state

    def _read_tree_state(self):
        buffer = self._focused_buffer()
        if buffer is None:
            return None
        document = self._focused_document(buffer)
        if document.tree is None:
            document.tree = tree.Kept()
        length = self._text_length(buffer)
        # The handle and the length too: a buffer NVDA loads again keeps its document and its count of changes.
        key = (getattr(buffer.VBufHandle, "value", buffer.VBufHandle), document.count, length)
        number = self._tree.number_of(document.number, document.tree, key, lambda: self._markup(buffer, length))
        left_out = {"cut": document.tree.cut} if number is None else {}
        return {
            "buffer": number, "document": document.number, "t": round(self._streamer.now(), 3), "changes": document.count,
            "offset": self._cursor_offset(buffer), "docHandle": buffer.rootDocHandle, "rootID": buffer.rootID, **left_out,
        }

    def _tree_state_before(self, pressed):
        state = self._tree_state()
        if state:
            state["key"] = pressed["seq"]  # the key's `gesture`: speech after its script carries the same state
        return state

    def _markup(self, buffer, length):
        """The whole buffer as NVDA's own `_getFieldsInRange` asks for it, before it is parsed."""
        import NVDAHelper.localLib

        return (NVDAHelper.localLib.VBuf_getTextInRange(buffer.VBufHandle, 0, length, True) or "") if length else ""

    def _add_tree(self, source):
        now = self._tree_state()
        buffers, cut = self._tree.take()
        reads_cut, self._reads_cut = self._reads_cut, 0
        source["tree"] = {"before": self._tree_before, "now": now, "buffers": buffers, "cut": cut, "readsCut": reads_cut}

    def _add_focus_chain(self, source):
        """The focus object and each of its ancestors up to the outermost document, as the browser answers them now."""
        import api
        import IAccessibleHandler

        chain = [api.getFocusObject(), *reversed(api.getFocusAncestors())]
        documents = [index for index, obj in enumerate(chain) if self._guard("focusChain", is_document, obj)]
        if documents:
            chain = chain[:documents[-1] + 1]  # a frame's document is not the last: the page's is
        source["focus"] = tree.read_chain(chain, lambda obj: tree.read_object(obj, IAccessibleHandler.normalizeIAccessible), self._streamer.now)

    # --- what caused it, and which object it came from ----------------------------------------------------------

    def _resolve(self):
        """What caused this speech, and which object it came from, labelled with how that object was found."""
        import api

        if self._contexts:
            name, obj = self._contexts[-1]
            return {"kind": "event", "name": name}, describe(obj, "event")
        pressed = self._hand_key or (self._keys[0] if self._keys else None)
        if pressed:
            caret = api.getCaretObject()
            how = "caret" if caret is not api.getFocusObject() else "focus"
            return {name: pressed[name] for name in ("kind", "key", "commandId")}, describe(getattr(caret, "currentNVDAObject", caret), how)
        return {"kind": "unknown"}, describe(api.getFocusObject(), "focus")

    def _run_event(self, name, obj, nextHandler):
        self._contexts.append((name, obj))
        try:
            nextHandler()
        finally:
            self._contexts.pop()
            self._guard("event_" + name, self._send_event, name, obj)

    def _send_event(self, name, obj):
        self._streamer.emit("event", name=name, source=describe(obj, "event"), **self._at_mode())
        self._tracker.note("event")

    def _loading(self):
        """Run on the main thread. Reports the focused document's buffer when it changes, and answers whether it is loading."""
        return self._guard("buffer", self._watch_buffer) == "loading"

    def _watch_buffer(self):
        import api

        interceptor = getattr(api.getFocusObject(), "treeInterceptor", None)
        if interceptor is None or not is_alive(interceptor):
            buffer = ("none", None)
        else:
            number = self._focused_document(interceptor).number
            buffer = (document_state(interceptor), number)
        if buffer != self._buffer:
            self._buffer = buffer
            self._streamer.emit("buffer", state=buffer[0], document=buffer[1], mode=self._mode(), api=self._api())
            self._tracker.note("buffer")
        return buffer[0]

    def _api(self):
        """Run on the main thread. What NVDA reads the focused document through, `virtualBuffer` (IAccessible2) or `uia`, and
        None where there is no document or it is neither."""
        return self._guard("api", self._read_api)

    def _read_api(self):
        import api
        import virtualBuffers
        from UIAHandler.browseMode import UIABrowseModeDocument

        interceptor = getattr(api.getFocusObject(), "treeInterceptor", None)
        if not is_alive(interceptor):
            return None
        if isinstance(interceptor, virtualBuffers.VirtualBuffer):
            return "virtualBuffer"
        return "uia" if isinstance(interceptor, UIABrowseModeDocument) else None

    def _mode(self):
        """Run on the main thread. The mode NVDA is in, `browse` or `focus`, or None where the focus has no ready document."""
        self._last_mode = self._guard("mode", self._read_mode)
        return self._last_mode

    def _read_mode(self):
        """Read from NVDA's state: its mode sound is silent when the mode matches the last one it reported."""
        import api
        import browseMode

        interceptor = getattr(api.getFocusObject(), "treeInterceptor", None)
        if not isinstance(interceptor, browseMode.BrowseModeTreeInterceptor) or document_state(interceptor) != "ready":
            return None
        return "focus" if interceptor.passThrough else "browse"

    # --- what is near the next line (A11-1091) --------------------------------------------------------------------

    def _send_near(self, command_id):
        """Where the caret's line and the next one are on screen, what the next one says, and the focus object's states and
        place, so that a client can tell whether what a page changed is near what its next key reads. It copies the caret's
        TextInfo and never sets a selection: NVDA scrolls and speaks only when one is set (`cursorManager.py`,
        `browseMode.py` `_set_selection`)."""
        started = time.perf_counter()
        answer = {"document": None, "rect": None, "text": None, "focus": None}
        try:
            with self._inside_a_read():
                self._read_near(answer)
        except Exception as error:  # the client is always answered
            answer["reason"] = repr(error)
        self._streamer.emit("near", id=command_id, ms=round((time.perf_counter() - started) * 1000.0, 3), **answer)

    def _read_near(self, answer):
        """Fills `answer` as far as it can be read, and raises where it cannot."""
        buffer = self._focused_buffer()
        answer["focus"] = self._focus_now(buffer)
        if buffer is None:
            answer["reason"] = "the focus has no ready virtual buffer"
            return
        answer["document"] = self._focused_document(buffer).number
        line, following = self._lines_ahead(buffer)
        answer["text"] = None if following is None else following.text  # first: kept when a place cannot be asked for
        lines = [line] if following is None else [line, following]
        answer["rect"], whole_document = self._place_of(buffer, lines)
        if whole_document:
            answer["wholeDocument"] = True
        if answer["rect"] is None:
            answer["reason"] = "no node of these lines has a place on screen"

    def _lines_ahead(self, buffer):
        """The caret's line, and the line after it or None on the last one, as NVDA's own line moves find them."""
        import textInfos

        line = buffer.makeTextInfo(textInfos.POSITION_CARET)
        line.expand(textInfos.UNIT_LINE)
        following = line.copy()
        following.collapse()
        if not following.move(textInfos.UNIT_LINE, 1):
            return line, None
        following.expand(textInfos.UNIT_LINE)
        return line, following

    def _place_of(self, buffer, lines):
        """The rectangle around the nodes at both ends of each line, in the client pixels of the document's window, or None
        when none of them has a size; and whether one of those nodes is the document. A node is the element NVDA's buffer
        holds there (`_get_location` in `gecko_ia2.py` asks the browser for it, so it is where the element is now), and what
        stands between two lines is inside. Text standing directly in the body is held by the document, so its rectangle is
        the whole document's: a client then waits for a change anywhere on the page, and never reads too early."""
        import textInfos.offsets

        ends = [offset for line in lines for offset in (line._startOffset, max(line._startOffset, line._endOffset - 1))]
        infos = [buffer.makeTextInfo(textInfos.offsets.Offsets(offset, offset)) for offset in dict.fromkeys(ends)]
        held = [(info, info.location) for info in infos]
        sized = [(info, place) for info, place in held if place.width > 0 and place.height > 0]
        if not sized:
            return None, False
        document = (buffer.rootDocHandle, buffer.rootID)
        whole = any(info._getFieldIdentifierFromOffset(info._startOffset) == document for info, _ in sized)
        return union([place.toClient(buffer.rootDocHandle) for _, place in sized]), whole

    def _focus_now(self, buffer):
        """The focus object's states and place: a browser is asked for both now, so neither waits for the buffer."""
        import api

        focus = {"states": [], "rect": None}
        try:
            obj = api.getFocusObject()
            focus["states"] = state_names(obj)
            location = obj.location
            if location:
                focus["rect"] = union([location.toClient(obj.windowHandle if buffer is None else buffer.rootDocHandle)])
        except Exception as error:  # an object that dies mid-read must not lose the line
            focus["error"] = repr(error)
        return focus

    # --- what a client asks (keys, `focus` and `near` only when settings.json turns `commands` on) -----------------

    def _queue_ping(self, ping_id):
        """Answered from NVDA's main thread, so a frozen NVDA does not answer. The heartbeat comes from another thread."""
        self._queue("ping", self._pong, ping_id)

    def _pong(self, ping_id):
        self._streamer.emit("pong", id=ping_id, mode=self._mode(), api=self._api())

    def _queue_command(self, message):
        if message.get("type") == "focus":  # presses nothing and is not held to once, unlike the add-on's own repair
            self._queue("focus", self._queue_real_focus, "a client asked", message.get("id"))
        elif message.get("type") == "near":  # presses nothing either
            self._queue("near", self._send_near, message.get("id"))
        else:
            self._queue("command", self._press, message)

    def _press(self, message):
        import inputCore
        import keyboardHandler

        self._command_id = message.get("id")  # the gesture's decider takes it, and so its window
        self._command_settle = message.get("settleMs")
        self._emulated_key = None
        try:
            if message.get("type") != "key" or not isinstance(message.get("key"), str):
                raise ValueError("unknown command " + repr(message))
            inputCore.manager.emulateGesture(with_physical_keys(keyboardHandler.KeyboardInputGesture.fromName(message["key"])))
        except Exception as error:
            if self._emulated_key in self._keys:
                self._keys.remove(self._emulated_key)
            self._streamer.emit("error", where="command", message=repr(error), commandId=message.get("id"))
        else:
            if self._emulated_key:
                self._queue("scriptDone", self._script_done, self._emulated_key)
        finally:
            self._command_id = None  # a key that never ran must not mark the next, hand-pressed one
            self._command_settle = None
            self._emulated_key = None


def _event_handler(name):
    def handler(self, obj, nextHandler, *args, **kwargs):
        self._run_event(name, obj, nextHandler)

    handler.__name__ = "event_" + name
    return handler


for _name in EVENTS:
    setattr(GlobalPlugin, "event_" + _name, _event_handler(_name))
