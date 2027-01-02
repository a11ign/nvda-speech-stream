"""The add-on's core: events, the bounded sender, the local socket and the idle tracker.

Nothing here imports NVDA, so the unit tests run anywhere. `__init__.py` is the only file that touches NVDA, and it
only feeds this module. Every line sent is one JSON object ending in a newline; `docs/protocol.md` describes them.
"""

import collections
import hmac
import json
import socket
import threading
import time

PROTOCOL_VERSION = 2
HOST = "127.0.0.1"
SETTLE_MS_MAX = 5000  # the longest quiet window a key may ask for
AUTH_TIMEOUT_S = 5.0  # a connection that has not shown its token by then is closed
AUTH_LINE_LIMIT = 4096
SEND_TIMEOUT_S = 0.5  # a client that does not read must not stall the others for long
MAX_READ_EVENTS = 20_000  # `read` events of one session; a run of like reads is one of them
TREE_SEND_TIMEOUT_S = 5.0  # with `treeRecording` one event may hold a whole buffer, and a client dropped over it loses it

DEFAULTS = {
    "port": 6850,
    "commands": False,
    "record": False,
    "recordPath": "stream.jsonl",
    "settleMs": 150,
    "bufferLimit": 5000,
    "heartbeatMs": 1000,
    "bufferRecording": False,  # the buffer's changes, the cursor and the snapshot a read-through starts with (A11-964)
    "treeRecording": False,  # the whole buffer's markup and the focus chain, on speech (A11-1139)
    "token": "",  # the session's secret: no client is let in without it, and none at all while it is empty
}

# The fields every event type carries besides v, seq, t and type. The Node client and the fixtures use the same table.
EVENT_FIELDS = {
    "hello": ["nvda", "wallClock", "commands", "settleMs"],
    "gesture": ["key", "isModifier", "commandId"],
    "speech": ["raw", "strings", "text", "commands", "priority", "trigger", "source"],
    "scriptDone": ["commandId", "after", "mode"],
    "cancel": [],
    "event": ["name", "source"],
    "buffer": ["state", "document", "mode"],
    "bufferChange": ["document", "count", "ms"],
    "rawKey": ["vkCode", "scanCode", "extended", "injected", "pressed", "mode"],
    "read": ["kind", "document", "changes", "start", "end", "ms", "count", "mode"],
    "focusRetaken": ["reason"],
    "near": ["id", "document", "rect", "text", "focus", "ms"],
    "sound": ["file"],
    "synthSpeak": ["indexes"],
    "index": ["index"],
    "pong": ["id", "mode"],
    "settled": ["after"],
    "idle": ["after", "commandId", "settleMs"],
    "audioDone": [],
    "dropped": ["count", "fromSeq", "toSeq"],
    "heartbeat": [],
    "error": ["where", "message", "commandId"],
}


def load_settings(path):
    """The settings file's values over the defaults. A missing or broken file means the defaults: never an error."""
    settings = dict(DEFAULTS)
    try:
        with open(path, encoding="utf-8") as handle:
            loaded = json.load(handle)
    except (OSError, ValueError):
        return settings
    if isinstance(loaded, dict):
        for key, default in DEFAULTS.items():
            if key in loaded and type(loaded[key]) is type(default):
                settings[key] = loaded[key]
    for key in ("bufferLimit", "heartbeatMs"):
        settings[key] = max(1, settings[key])  # 0 would make the queue pop from nothing, or the sender spin
    settings["settleMs"] = max(0, settings["settleMs"])
    return settings


def valid_settle(value):
    """True for a whole number of milliseconds from 0 to SETTLE_MS_MAX. A bool is not one, and neither is 150.0."""
    return type(value) is int and 0 <= value <= SETTLE_MS_MAX


def validate_event(event):
    """Names what is wrong with an event, or returns None. One check for the fixtures, the tests and the add-on's own output."""
    for key in ("v", "seq", "t", "type"):
        if key not in event:
            return "missing " + key
    if event["type"] not in EVENT_FIELDS:
        return "unknown type " + str(event["type"])
    for key in EVENT_FIELDS[event["type"]]:
        if key not in event:
            return event["type"] + " lacks " + key
    return None


def _of_both(choose, one, other):
    """`choose` (min or max) of two offsets, either of which may be None for none."""
    known = [offset for offset in (one, other) if offset is not None]
    return choose(known) if known else None


def _plain(value):
    return value if isinstance(value, (str, int, float, bool)) or value is None else repr(value)


def serialise_sequence(sequence):
    """(raw, text, commands) of one speech sequence.

    `raw` is the sequence's repr, taken before NVDA adds language-change commands and drops empty strings, so it is not
    byte-for-byte what NVDA's `Speaking [...]` log line holds (see docs/protocol.md). `text` joins the strings with one space. `commands` lists every non-string item with its public fields.
    """
    items = list(sequence)
    commands = []
    for item in items:
        if isinstance(item, str):
            continue
        fields = {name: _plain(value) for name, value in getattr(item, "__dict__", {}).items() if not name.startswith("_")}
        commands.append({"command": type(item).__name__, **fields})
    text = " ".join(item for item in items if isinstance(item, str) and item)
    return repr(sequence), text, commands


class Streamer:
    """Builds events and sends them. NVDA's threads only append to a bounded queue; one sender thread does every write."""

    def __init__(self, settings, nvda_version="", clock=None, wall=None, record_path=None):
        self.settings = settings
        self._clock = clock or (lambda: time.perf_counter() * 1000.0)
        self._wall = wall or time.time
        self._nvda_version = nvda_version
        self._record_path = record_path
        self._cv = threading.Condition()
        self._queue = collections.deque()
        self._seq = 0
        self._run = None  # the `read` event being gathered: it is numbered once something else happens
        self._read_events = 0
        self._lost = []
        self._clients = []
        self._fresh = []
        self._stop = threading.Event()
        self._threads = []
        self._server = None
        self._record = None
        self.on_command = None
        self.on_ping = None
        self.on_client = None  # a client has been registered: what was sent only once before it, it has not had
        self.hello = self._build("hello", nvda=nvda_version, wallClock=self._wall(), commands=settings["commands"], settleMs=settings["settleMs"])

    def now(self):
        return self._clock()

    @property
    def port(self):
        return self._server.getsockname()[1] if self._server else None

    def _build(self, event_type, **fields):
        with self._cv:
            self._seq += 1
            return {"v": PROTOCOL_VERSION, "seq": self._seq, "t": round(self._clock(), 3), "type": event_type, **fields}

    def emit(self, event_type, **fields):
        """Queue one event for sending and return it. Never blocks on a client, never raises on a full queue."""
        with self._cv:  # reentrant: building and queueing under one hold keeps `seq` in queue order across threads
            self._end_run()
            event = self._enqueue(self._build(event_type, **fields))
            self._cv.notify()
        return event

    def _enqueue(self, event):
        if len(self._queue) >= self.settings["bufferLimit"]:
            self._lost.append(self._queue.popleft()["seq"])
        self._queue.append(event)
        return event

    def add_read(self, started, ms, start, end, **like):
        """One read of the buffer, begun at `started`. Reads with the same `like` fields and nothing between them are one
        `read` event: its `t` is the first one's, `start` to `end` covers them all, `ms` is their sum and `count` says how
        many. False when the session's bound left this one out."""
        with self._cv:
            run = self._run
            if run and all(run[name] == value for name, value in like.items()):
                run.update(start=_of_both(min, run["start"], start), end=_of_both(max, run["end"], end), ms=run["ms"] + ms, count=run["count"] + 1)
                return True
            self._end_run()
            if self._read_events >= MAX_READ_EVENTS:
                return False
            self._read_events += 1
            self._run = {"t": round(started, 3), "start": start, "end": end, "ms": ms, "count": 1, **like}
        return True

    def _end_run(self):
        """Queues the `read` event being gathered. Call with the lock held."""
        run, self._run = self._run, None
        if run:
            self._enqueue({**self._build("read", **run), "t": run["t"], "ms": round(run["ms"], 3)})

    def _take(self):
        with self._cv:
            if not self._queue and not self._fresh and not self._stop.is_set():
                self._cv.wait(self.settings["heartbeatMs"] / 1000.0)
            if not self._queue:  # with nothing else to send, reads nothing has followed are not held for longer
                self._end_run()
            batch, self._queue = list(self._queue), collections.deque()
            fresh, self._fresh = self._fresh, []
            lost, self._lost = self._lost, []
        if lost:
            batch.insert(0, {"v": PROTOCOL_VERSION, "seq": lost[-1], "t": round(self._clock(), 3), "type": "dropped", "count": len(lost), "fromSeq": lost[0], "toSeq": lost[-1]})
        if not batch and not fresh and not self._stop.is_set():
            batch = [self._build("heartbeat")]
        return batch, fresh

    def _write(self, data):
        for client in list(self._clients):
            try:
                client.sendall(data)
            except OSError:
                self._clients.remove(client)
                _close(client)
        if self._record:
            self._record.write(data.decode("utf-8"))
            self._record.flush()

    def _sender(self):
        while not self._stop.is_set():
            try:
                self._send_once()
            except Exception as error:  # a full disk or a bad value must not end the stream
                self.emit("error", where="sender", message=repr(error), commandId=None)
                time.sleep(0.1)

    def _encode(self, event):
        """One line, or an empty string and an error event when this one event cannot be written: the rest of the batch still goes."""
        try:
            line = json.dumps(event, ensure_ascii=False) + "\n"
            try:
                line.encode("utf-8")
            except UnicodeEncodeError:  # a lone surrogate in a page's text: escaped, it is still JSON and loses nothing
                line = json.dumps(event) + "\n"
            return line
        except (TypeError, ValueError) as error:
            self.emit("error", where="encode", message=f"{event.get('type')} seq {event.get('seq')}: {error}", commandId=None)
            return ""

    def _send_once(self):
        batch, fresh = self._take()
        lines = [self._encode(event) for event in batch]
        if any(lines):  # events before a client's hello are not its own: they go to the clients already registered
            self._write("".join(lines).encode("utf-8"))
        hello = (json.dumps(self.hello) + "\n").encode("utf-8")
        for client in fresh:
            try:
                client.sendall(hello)
                self._clients.append(client)
                if self.on_client:
                    self.on_client()
            except OSError:
                _close(client)

    def start(self):
        """Open the record file and the socket, start the threads. A port in use is an error event, not an exception."""
        try:
            if self.settings["record"] and self._record_path:
                self._record = open(self._record_path, "a", encoding="utf-8")
                self._record.write(json.dumps(self.hello) + "\n")
        except OSError as error:
            self.emit("error", where="record", message=str(error), commandId=None)
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            # On Windows SO_REUSEADDR lets a second process share the port, so a port in use would go unnoticed.
            exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
            server.setsockopt(socket.SOL_SOCKET, exclusive or socket.SO_REUSEADDR, 1)
            server.bind((HOST, self.settings["port"]))
            server.listen(4)
            server.settimeout(0.2)
            self._server = server
            self._spawn(self._accept)
        except OSError as error:
            _close(server)
            self.emit("error", where="listen", message=str(error), commandId=None)
        self._spawn(self._sender)

    def _spawn(self, target, *args):
        thread = threading.Thread(target=target, args=args, name="nvdaSpeechStream", daemon=True)
        thread.start()
        self._threads.append(thread)

    def _accept(self):
        while not self._stop.is_set():
            try:
                client, _ = self._server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            client.settimeout(TREE_SEND_TIMEOUT_S if self.settings["treeRecording"] else SEND_TIMEOUT_S)
            self._spawn(self._serve, client)

    def _serve(self, client):
        """One connection: its token first, then its messages. Nothing is sent to it, the `hello` included, until the token is right."""
        lines = _Lines(client, self._stop, deadline=time.monotonic() + AUTH_TIMEOUT_S)
        refusal = self._refusal(next(lines, None))
        if refusal:
            self._refuse(client, refusal)
            return
        with self._cv:
            self._fresh.append(client)
            self._cv.notify()
        lines.deadline = None
        for line in lines:
            self._command(line)

    def _refusal(self, line):
        """Why this first line does not let a client in, or None. The words never hold the token, ours or the client's."""
        token = self.settings["token"]
        if not token:
            return "the add-on has no session token in its settings, so it lets no client in"
        try:
            message = json.loads(line) if line is not None else None
        except ValueError:
            message = None
        if not isinstance(message, dict) or message.get("type") != "auth" or not isinstance(message.get("token"), str):
            return "the first line must be {\"type\":\"auth\",\"token\":...}"
        if not hmac.compare_digest(message["token"].encode("utf-8", "surrogatepass"), token.encode("utf-8", "surrogatepass")):
            return "wrong session token"
        return None

    def _refuse(self, client, reason):
        # seq 0: it goes to this connection only, so it must not leave a gap in the numbers the other clients count.
        event = {"v": PROTOCOL_VERSION, "seq": 0, "t": round(self._clock(), 3), "type": "error", "where": "auth", "message": reason, "commandId": None}
        try:
            client.sendall((json.dumps(event) + "\n").encode("utf-8"))
        except OSError:
            pass
        _close(client)

    def _command(self, line):
        command_id = None
        try:
            message = json.loads(line)
            if not isinstance(message, dict):
                raise ValueError("a command is a JSON object")
            command_id = message.get("id")
            if message.get("type") == "ping":  # reads nothing and presses nothing, so it needs no `commands`
                if self.on_ping:
                    self.on_ping(command_id)
                return
            if not self.settings["commands"]:
                raise PermissionError("commands are off in the add-on's settings")
            if "settleMs" in message and not valid_settle(message["settleMs"]):
                raise ValueError("settleMs is a whole number from 0 to %d, got %r" % (SETTLE_MS_MAX, message["settleMs"]))
            if message.get("type") in ("focus", "near") and type(command_id) is not int:  # `null` is the add-on's own repair
                raise ValueError("a %s question's id is a whole number, got %r" % (message["type"], command_id))
            if self.on_command:
                self.on_command(message)
        except PermissionError as error:
            self.emit("error", where="command", message=str(error), commandId=command_id)
        except ValueError as error:  # includes a line that is not JSON
            text = "not a JSON line" if isinstance(error, json.JSONDecodeError) else str(error)
            self.emit("error", where="command", message=text, commandId=command_id)

    def stop(self):
        self._stop.set()
        with self._cv:
            self._cv.notify_all()
        for client in self._clients + self._fresh:
            _close(client)
        if self._server:
            _close(self._server)
        for thread in self._threads:
            thread.join(0.7)
        if self._record:
            self._record.close()


class _Lines:
    """A socket's lines. It ends when the socket closes, the add-on stops, or `deadline` passes or a line outgrows it before auth."""

    def __init__(self, sock, stop, deadline):
        self._sock = sock
        self._stop = stop
        self.deadline = deadline
        self._buffer = b""
        self._ready = collections.deque()

    def __iter__(self):
        return self

    def __next__(self):
        while not self._ready:
            if self._stop.is_set() or self._expired():
                raise StopIteration
            try:
                chunk = self._sock.recv(4096)
            except socket.timeout:
                continue
            except OSError:
                raise StopIteration
            if not chunk:
                raise StopIteration
            *lines, self._buffer = (self._buffer + chunk).split(b"\n")
            self._ready.extend(lines)
        return self._ready.popleft()

    def _expired(self):
        if self.deadline is None:
            return False
        return time.monotonic() > self.deadline or len(self._buffer) > AUTH_LINE_LIMIT


def _close(sock):
    try:
        sock.close()
    except OSError:
        pass


class IdleTracker:
    """Decides when NVDA has finished: `settled` when its event queue is empty, `idle` after a quiet window as well.

    `note` is called for everything NVDA does. All of it earns a new `settled`; only a gesture, speech or a cancel owes an
    `idle` and restarts its window, so that a page firing silent events cannot hold `idle` off for ever. `poll` runs every few
    milliseconds on a thread of its own and only peeks at two queues through `busy`. What it sends is decided by `_confirm`,
    which `on_main` runs on NVDA's main thread: there nothing else can be running, so an empty queue is not just the gap while
    a script or an event handler runs. A frozen main thread therefore never settles. `loading` is asked there too, and while it
    answers True the tracker keeps watching, because a buffer finishes loading with nothing else to announce it. A gesture may
    bring its own window (`settle_ms`, from a key command's `settleMs`): it holds for that step only, and `idle` reports the
    value it used.
    """

    SPOKEN = ("gesture", "speech", "cancel")

    def __init__(self, streamer, busy, settle_ms=None, on_main=None, loading=None):
        self._streamer = streamer
        self._busy = busy
        self._on_main = on_main or (lambda check: check())
        self._loading = loading or (lambda: False)
        self._default_settle_ms = settle_ms if settle_ms is not None else streamer.settings["settleMs"]
        self._settle_ms = self._default_settle_ms
        self._lock = threading.RLock()
        self._idle_owed = False
        self._settled_owed = False
        self._watching = False  # a buffer was loading at the last check
        self._checking = False
        self._last_activity = 0.0
        self._after = None
        self._command_id = None

    def note(self, kind, seq=None, command_id=None, settle_ms=None):
        with self._lock:
            self._settled_owed = True
            if kind not in self.SPOKEN:
                return
            was_owed = self._idle_owed
            self._idle_owed = True
            self._last_activity = self._streamer.now()
            if kind == "gesture":
                self._after, self._command_id = seq, command_id
                # A key of the client without a window of its own takes the setting. A hand-pressed key or a modifier (no command id)
                # leaves the window of a step already running alone: it must not shorten what the client asked for.
                if settle_ms is not None:
                    self._settle_ms = settle_ms
                elif command_id is not None or not was_owed:
                    self._settle_ms = self._default_settle_ms

    def poll(self):
        with self._lock:
            owed = self._idle_owed or self._settled_owed or self._watching
            if not owed or self._checking or self._busy():
                return
            self._checking = True
        try:
            self._on_main(self._confirm)
        except Exception:
            self._checking = False
            raise

    def _confirm(self):
        try:
            loading = self._loading()
            with self._lock:
                self._watching = loading
                if self._busy():
                    return
                if self._settled_owed:
                    self._settled_owed = False
                    self._streamer.emit("settled", after=self._after)
                if self._idle_owed and not loading and self._streamer.now() - self._last_activity >= self._settle_ms:
                    self._idle_owed = False
                    self._streamer.emit("idle", after=self._after, commandId=self._command_id, settleMs=self._settle_ms)
                    self._settle_ms = self._default_settle_ms  # a key's window is for its step only
        finally:
            self._checking = False
