"""The add-on's core: events, the bounded sender, the socket, the idle tracker. No NVDA needed."""

import json
import re
import socket
import sys
import tempfile
import time
import unittest
from pathlib import Path

from nvda_stubs import load_stream

stream = load_stream()
FIXTURE = Path(__file__).resolve().parent.parent / "test" / "fixtures" / "session.jsonl"


TOKEN = "session-secret"
AUTH = b'{"type":"auth","token":"session-secret"}\n'


def make(**overrides):
    settings = {**stream.DEFAULTS, "port": 0, "heartbeatMs": 50, "token": TOKEN, **overrides}
    return stream.Streamer(settings, nvda_version="2026.1.1")


def connect(case, streamer):
    """A client that has shown the token and read its hello: events before that are not its own."""
    client = socket.create_connection(("127.0.0.1", streamer.port))
    case.addCleanup(client.close)
    client.sendall(AUTH)
    hello = read_events(client, 1)
    case.assertEqual(hello[0]["type"], "hello")
    return client, hello


def read_events(sock, count, timeout=3.0):
    sock.settimeout(timeout)
    buffer, events = b"", []
    while len(events) < count:
        chunk = sock.recv(65536)
        if not chunk:
            break
        buffer += chunk
        *lines, buffer = buffer.split(b"\n")
        events += [json.loads(line) for line in lines]
    return events


class Fixture(unittest.TestCase):
    def test_every_fixture_line_is_a_valid_event_and_every_type_appears(self):
        events = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([stream.validate_event(event) for event in events], [None] * len(events))
        self.assertEqual({event["type"] for event in events}, set(stream.EVENT_FIELDS))

    def test_validate_names_what_is_wrong(self):
        self.assertEqual(stream.validate_event({"v": 1, "seq": 1, "t": 0}), "missing type")
        self.assertEqual(stream.validate_event({"v": 1, "seq": 1, "t": 0, "type": "idle"}), "idle lacks after")
        self.assertEqual(stream.validate_event({"v": 1, "seq": 1, "t": 0, "type": "nope"}), "unknown type nope")


class BufferRecording(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent / "globalPlugins" / "nvdaSpeechStream"))
        self.addCleanup(sys.path.pop, 0)
        import recording

        self.recording = recording
        self.now, self.sent = 0.0, []
        self.sender = recording.ChangeSender(lambda document, count, ms: self.sent.append((self.now, document, count)), lambda: self.now)

    def test_changes_less_than_20_ms_apart_are_one_event_with_the_newest_count(self):
        for self.now, count in ((0.0, 1), (5.0, 2), (12.0, 3)):
            self.sender.changed(1, count, 0.1)
        self.now = 19.0
        self.sender.poll()
        self.assertEqual(self.sent, [(0.0, 1, 1)])
        self.now = 20.0
        self.sender.poll()
        self.sender.poll()
        self.assertEqual(self.sent, [(0.0, 1, 1), (20.0, 1, 3)])

    def test_a_buffer_that_never_stops_is_still_reported_and_each_document_keeps_its_count(self):
        for step in range(10):
            self.now = step * 15.0
            self.sender.changed(1, step + 1, 0.1)
        self.assertGreater(len(self.sent), 3)
        self.sender.changed(2, 1, 0.1)
        self.now += 20.0
        self.sender.poll()
        self.assertEqual({(document, count) for _, document, count in self.sent[-2:]}, {(1, 10), (2, 1)})

    def test_changes_that_do_not_fit_are_counted(self):
        document = self.recording.Document()
        for number in range(self.recording.MAX_CHANGES + 3):
            document.changed(float(number), number)
        recent, omitted = document.take()
        self.assertEqual((len(recent), omitted, recent[0], document.count), (200, 3, [3.0, 3], 203))
        self.assertEqual(document.take(), ([], 0))


class Settings(unittest.TestCase):
    def test_a_missing_or_broken_file_means_the_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(stream.load_settings(Path(folder) / "absent.json"), stream.DEFAULTS)
            broken = Path(folder) / "broken.json"
            broken.write_text("{nope", encoding="utf-8")
            self.assertEqual(stream.load_settings(broken), stream.DEFAULTS)

    def test_a_value_of_the_wrong_type_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"commands": True, "settleMs": "fast", "record": 1}), encoding="utf-8")
            loaded = stream.load_settings(path)
            self.assertIs(loaded["commands"], True)
            self.assertEqual(loaded["settleMs"], stream.DEFAULTS["settleMs"])
            self.assertIs(loaded["record"], False)


class Clamp(unittest.TestCase):
    def test_a_zero_buffer_or_heartbeat_is_raised_to_one(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"bufferLimit": 0, "heartbeatMs": 0, "settleMs": -5}), encoding="utf-8")
            loaded = stream.load_settings(path)
        self.assertEqual((loaded["bufferLimit"], loaded["heartbeatMs"], loaded["settleMs"]), (1, 1, 0))


class Command:
    def __init__(self, multiplier):
        self.multiplier = multiplier
        self._private = "hidden"
        self.odd = object()


class Serialise(unittest.TestCase):
    def test_raw_is_the_repr_text_joins_strings_and_commands_list_their_fields(self):
        sequence = ["navigation landmark", Command(1.5), "", "Main"]
        raw, text, commands = stream.serialise_sequence(sequence)
        self.assertEqual(raw, repr(sequence))
        self.assertEqual(text, "navigation landmark Main")
        self.assertEqual(commands[0]["command"], "Command")
        self.assertEqual(commands[0]["multiplier"], 1.5)
        self.assertNotIn("_private", commands[0])
        self.assertIsInstance(commands[0]["odd"], str)


class Sending(unittest.TestCase):
    def setUp(self):
        self.streamer = make()
        self.addCleanup(self.streamer.stop)

    def test_a_client_gets_hello_first_then_every_event_in_order(self):
        self.streamer.start()
        client, hello = connect(self, self.streamer)
        self.streamer.emit("cancel")
        self.streamer.emit("audioDone")
        events = hello + [e for e in read_events(client, 3) if e["type"] != "heartbeat"]
        self.assertEqual([e["type"] for e in events][:3], ["hello", "cancel", "audioDone"])
        self.assertEqual(events[0]["nvda"], "2026.1.1")
        self.assertEqual([stream.validate_event(e) for e in events], [None] * len(events))
        self.assertLess(events[1]["seq"], events[2]["seq"])

    def test_seq_follows_queue_order_when_two_threads_emit(self):
        import threading

        streamer = make(bufferLimit=100000)
        self.addCleanup(streamer.stop)
        threads = [threading.Thread(target=lambda: [streamer.emit("cancel") for _ in range(3000)]) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        seqs = [event["seq"] for event in streamer._queue]
        self.assertEqual(seqs, sorted(seqs))

    def test_a_bad_record_path_is_an_error_event_and_streaming_goes_on(self):
        with tempfile.TemporaryDirectory() as folder:
            streamer = stream.Streamer({**stream.DEFAULTS, "port": 0, "record": True, "token": TOKEN}, record_path=str(Path(folder) / "absent" / "stream.jsonl"))
            self.addCleanup(streamer.stop)
            streamer.start()
            self.assertIsNotNone(streamer.port)
            client, _ = connect(self, streamer)
            streamer.emit("audioDone")
            self.assertIn("audioDone", [e["type"] for e in read_events(client, 2)])

    def test_a_lone_surrogate_from_a_page_is_sent_and_takes_nothing_else_with_it(self):
        self.streamer.start()
        client, _ = connect(self, self.streamer)
        self.streamer.emit("sound", file="half \ud800")
        self.streamer.emit("audioDone")
        events = [e for e in read_events(client, 2) if e["type"] != "heartbeat"]
        self.assertEqual([e["type"] for e in events], ["sound", "audioDone"])
        self.assertEqual(events[0]["file"], "half \ud800")

    def test_an_error_while_sending_does_not_end_the_sender(self):
        self.streamer.start()
        client, _ = connect(self, self.streamer)
        self.streamer.emit("speech", raw=object(), text="", commands=[], priority="", trigger={}, source={})  # not JSON-able
        self.streamer.emit("audioDone")
        types = [e["type"] for e in read_events(client, 3, timeout=3)]
        self.assertIn("audioDone", types)
        self.assertIn("error", types)

    def test_a_new_client_does_not_get_events_from_before_its_hello(self):
        streamer = make()
        self.addCleanup(streamer.stop)
        old, new = socket.socketpair()
        self.addCleanup(old.close)
        self.addCleanup(new.close)
        streamer.emit("cancel")
        streamer._fresh.append(new)
        streamer._send_once()
        old.settimeout(1)
        self.assertEqual(json.loads(old.recv(65536).split(b"\n")[0])["type"], "hello")
        old.setblocking(False)
        with self.assertRaises(BlockingIOError):
            old.recv(65536)  # the earlier cancel was not sent to it

    def test_the_socket_is_bound_to_loopback_only(self):
        self.streamer.start()
        self.assertEqual(self.streamer._server.getsockname()[0], "127.0.0.1")

    def test_an_idle_stream_sends_heartbeats(self):
        self.streamer.start()
        client, _ = connect(self, self.streamer)
        self.assertIn("heartbeat", [e["type"] for e in read_events(client, 3)])

    def test_a_full_buffer_drops_the_oldest_and_says_how_many(self):
        streamer = make(bufferLimit=3)
        self.addCleanup(streamer.stop)
        for _ in range(5):
            streamer.emit("cancel")
        batch, _ = streamer._take()
        self.assertEqual([e["type"] for e in batch], ["dropped", "cancel", "cancel", "cancel"])
        dropped = batch[0]
        self.assertEqual((dropped["count"], dropped["fromSeq"], dropped["toSeq"]), (2, 2, 3))
        self.assertEqual([e["seq"] for e in batch[1:]], [4, 5, 6])

    def test_emit_never_waits_for_a_client_that_does_not_read(self):
        self.streamer.start()
        client, _ = connect(self, self.streamer)
        started = time.perf_counter()
        for _ in range(20000):
            self.streamer.emit("speech", raw="x" * 200, text="x", commands=[], priority="NORMAL", trigger={}, source={})
        self.assertLess(time.perf_counter() - started, 2.0)

    def test_a_key_while_commands_are_off_is_an_error_event_not_a_press(self):
        self.streamer.start()
        seen = []
        self.streamer.on_command = seen.append
        client, _ = connect(self, self.streamer)
        client.sendall(b'{"type":"key","key":"tab","id":4}\n')
        errors = [e for e in read_events(client, 3) if e["type"] == "error"]
        self.assertEqual(seen, [])
        self.assertEqual((errors[0]["where"], errors[0]["commandId"]), ("command", 4))

    def test_a_key_while_commands_are_on_reaches_the_handler_and_a_bad_line_is_an_error(self):
        streamer = make(commands=True)
        self.addCleanup(streamer.stop)
        seen = []
        streamer.on_command = seen.append
        streamer.start()
        client, _ = connect(self, streamer)
        client.sendall(b'{"type":"key","key":"tab","id":4}\nnot json\n')
        errors = [e for e in read_events(client, 3) if e["type"] == "error"]
        self.assertEqual(seen, [{"type": "key", "key": "tab", "id": 4}])
        self.assertEqual(errors[0]["message"], "not a JSON line")

    def test_a_settle_that_is_not_a_whole_number_from_0_to_5000_is_an_error_naming_the_key(self):
        streamer = make(commands=True)
        self.addCleanup(streamer.stop)
        seen = []
        streamer.on_command = seen.append
        streamer.start()
        client, _ = connect(self, streamer)
        bad = ["-1", "5001", "250.5", '"250"', "true", "null"]
        for n, value in enumerate(bad):
            client.sendall(('{"type":"key","key":"tab","id":%d,"settleMs":%s}\n' % (n + 1, value)).encode())
        client.sendall(b'{"type":"key","key":"tab","id":9,"settleMs":0}\n{"type":"key","key":"tab","id":10,"settleMs":5000}\n')
        errors = [e for e in read_events(client, len(bad) + 1) if e["type"] == "error"]
        self.assertEqual([e["commandId"] for e in errors], [1, 2, 3, 4, 5, 6])
        self.assertTrue(all("settleMs" in e["message"] for e in errors))
        self.assertEqual([m["id"] for m in seen], [9, 10])  # the two edges are accepted, and only they reach the handler

    def test_a_json_line_that_is_not_an_object_is_an_error_not_a_dead_reader(self):
        self.streamer.start()
        client, _ = connect(self, self.streamer)
        client.sendall(b'[]\n"text"\n3\nnull\n')
        errors = [e for e in read_events(client, 4) if e["type"] == "error"]
        self.assertEqual([e["message"] for e in errors], ["a command is a JSON object"] * 4)
        client.sendall(b'{"type":"key","key":"a","id":1}\n')  # the reader is still alive
        self.assertTrue([e for e in read_events(client, 1) if e["type"] == "error"])

    def test_record_writes_the_same_lines_to_a_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "stream.jsonl"
            streamer = stream.Streamer({**stream.DEFAULTS, "port": 0, "record": True, "heartbeatMs": 50}, record_path=str(path))
            streamer.start()
            streamer.emit("audioDone")
            for _ in range(100):
                if "audioDone" in path.read_text(encoding="utf-8"):
                    break
                time.sleep(0.02)
            streamer.stop()
            types = [json.loads(line)["type"] for line in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(types[:2], ["hello", "audioDone"])

    def test_a_port_in_use_is_an_error_event_and_the_streamer_still_runs(self):
        taken = socket.socket()
        taken.bind(("127.0.0.1", 0))
        taken.listen(1)
        self.addCleanup(taken.close)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "stream.jsonl"
            streamer = stream.Streamer({**stream.DEFAULTS, "port": taken.getsockname()[1], "record": True, "heartbeatMs": 50}, record_path=str(path))
            streamer.start()
            for _ in range(100):
                if "listen" in path.read_text(encoding="utf-8"):
                    break
                time.sleep(0.02)
            streamer.stop()
            errors = [e for e in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if e["type"] == "error"]
            self.assertEqual([e["where"] for e in errors], ["listen"])


class Access(unittest.TestCase):
    def open(self, streamer, first):
        streamer.start()
        client = socket.create_connection(("127.0.0.1", streamer.port))
        self.addCleanup(client.close)
        client.sendall(first)
        return client

    def refused(self, first, token=TOKEN):
        streamer = make(token=token, commands=True)
        self.addCleanup(streamer.stop)
        seen = []
        streamer.on_command = seen.append
        client = self.open(streamer, first)
        events = read_events(client, 2)  # one error, then the socket closes: a second read ends at once
        self.assertEqual([(e["type"], e["where"]) for e in events], [("error", "auth")])
        self.assertNotIn(TOKEN, events[0]["message"])
        self.assertEqual((seen, streamer._clients, streamer._fresh), ([], [], []))
        return events[0]["message"]

    def test_a_wrong_token_is_refused_and_what_followed_it_is_not_run(self):
        self.assertEqual(self.refused(b'{"type":"auth","token":"guess"}\n{"type":"key","key":"tab","id":1}\n'), "wrong session token")

    def test_a_key_before_the_token_is_refused_not_pressed(self):
        self.assertIn("first line", self.refused(b'{"type":"key","key":"tab","id":1}\n' + AUTH))

    def test_a_first_line_that_is_not_json_or_has_no_token_is_refused(self):
        for first in (b"nope\n", b"[]\n", b'{"type":"auth"}\n', b'{"type":"auth","token":5}\n'):
            with self.subTest(first=first):
                self.assertIn("first line", self.refused(first))

    def test_with_no_token_in_the_settings_nobody_is_let_in(self):
        self.assertIn("no session token", self.refused(b'{"type":"auth","token":""}\n', token=""))

    def test_a_connection_that_never_shows_its_token_is_closed_and_gets_no_event(self):
        limit = stream.AUTH_TIMEOUT_S
        stream.AUTH_TIMEOUT_S = 0.2
        self.addCleanup(setattr, stream, "AUTH_TIMEOUT_S", limit)
        streamer = make()
        self.addCleanup(streamer.stop)
        client = self.open(streamer, b"")
        streamer.emit("audioDone")
        self.assertEqual([e["type"] for e in read_events(client, 2)], ["error"])

    def test_a_line_that_never_ends_is_refused_before_it_fills_memory(self):
        streamer = make()
        self.addCleanup(streamer.stop)
        client = self.open(streamer, b"x" * (stream.AUTH_LINE_LIMIT + 1))
        started = time.monotonic()
        self.assertEqual([e["type"] for e in read_events(client, 2)], ["error"])
        self.assertLess(time.monotonic() - started, stream.AUTH_TIMEOUT_S)

    def test_a_ping_is_taken_while_commands_are_off(self):
        streamer = make()
        self.addCleanup(streamer.stop)
        pings, keys = [], []
        streamer.on_ping, streamer.on_command = pings.append, keys.append
        streamer.start()
        client, _ = connect(self, streamer)
        client.sendall(b'{"type":"ping","id":9}\n')
        deadline = time.time() + 3
        while time.time() < deadline and not pings:
            time.sleep(0.01)
        self.assertEqual((pings, keys), ([9], []))


class Clock:
    def __init__(self):
        self.ms = 0.0

    def __call__(self):
        return self.ms


class OnMain(unittest.TestCase):
    """The tracker decides on NVDA's main thread, which here is a list of checks the test runs by hand."""

    def setUp(self):
        self.streamer = stream.Streamer({**stream.DEFAULTS, "port": 0}, clock=Clock())
        self.busy, self.loading, self.checks = False, False, []
        self.tracker = stream.IdleTracker(self.streamer, lambda: self.busy, settle_ms=0, on_main=self.checks.append, loading=lambda: self.loading)

    def types(self):
        return [e["type"] for e in self.streamer._queue]

    def test_nothing_is_sent_until_the_main_thread_runs_the_check_so_a_frozen_one_never_settles(self):
        self.tracker.note("gesture", seq=2)
        self.tracker.poll()
        self.tracker.poll()
        self.assertEqual((self.types(), len(self.checks)), ([], 1))  # one check at a time
        self.checks.pop()()
        self.assertEqual(self.types(), ["settled", "idle"])

    def test_work_that_arrived_before_the_check_ran_holds_it_back(self):
        self.tracker.note("event")
        self.tracker.poll()
        self.busy = True
        self.checks.pop()()
        self.assertEqual(self.types(), [])

    def test_a_loading_buffer_is_watched_until_it_is_done_and_there_is_no_idle_before(self):
        self.loading = True
        self.tracker.note("speech")
        for _ in range(3):
            self.tracker.poll()
            self.checks.pop()()
        self.assertEqual(self.types(), ["settled"])
        self.loading = False
        self.tracker.poll()
        self.checks.pop()()
        self.assertEqual(self.types(), ["settled", "idle"])


class SilentEvents(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.streamer = stream.Streamer({**stream.DEFAULTS, "port": 0}, clock=self.clock)
        self.tracker = stream.IdleTracker(self.streamer, lambda: False, settle_ms=150)

    def types(self):
        return [e["type"] for e in self.streamer._queue]

    def test_events_that_say_nothing_do_not_hold_idle_off(self):
        self.tracker.note("gesture", seq=2)
        for ms in (0, 100, 200):
            self.clock.ms = ms
            self.tracker.note("event")
            self.tracker.poll()
        self.assertEqual(self.types(), ["settled", "settled", "settled", "idle"])

    def test_a_silent_event_alone_is_settled_and_owes_no_idle(self):
        self.tracker.note("event")
        self.clock.ms = 1000
        self.tracker.poll()
        self.tracker.poll()
        self.assertEqual(self.types(), ["settled"])


class Idle(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.streamer = stream.Streamer({**stream.DEFAULTS, "port": 0}, clock=self.clock)
        self.busy = False
        self.tracker = stream.IdleTracker(self.streamer, lambda: self.busy, settle_ms=150)

    def types(self):
        return [e["type"] for e in self.streamer._queue]

    def test_a_silent_step_still_gets_settled_and_idle(self):
        self.tracker.note("gesture", seq=2, command_id=9)
        self.tracker.poll()
        self.assertEqual(self.types(), ["settled"])
        self.clock.ms = 149
        self.tracker.poll()
        self.assertEqual(self.types(), ["settled"])
        self.clock.ms = 150
        self.tracker.poll()
        idle = list(self.streamer._queue)[-1]
        self.assertEqual((idle["type"], idle["after"], idle["commandId"], idle["settleMs"]), ("idle", 2, 9, 150))

    def test_a_key_may_bring_its_own_window_for_its_step_only(self):
        self.tracker.note("gesture", seq=2, command_id=1, settle_ms=250)
        self.tracker.poll()
        self.clock.ms = 200
        self.tracker.poll()
        self.assertEqual(self.types(), ["settled"])  # 150 ms would have fired by now
        self.clock.ms = 250
        self.tracker.poll()
        self.assertEqual(list(self.streamer._queue)[-1]["settleMs"], 250)
        self.clock.ms = 300
        self.tracker.note("gesture", seq=5, command_id=2)  # no window of its own: the setting applies again
        self.tracker.poll()
        self.clock.ms = 450
        self.tracker.poll()
        idles = [e for e in self.streamer._queue if e["type"] == "idle"]
        self.assertEqual([e["settleMs"] for e in idles], [250, 150])

    def test_speech_after_the_step_uses_the_setting_not_the_last_keys_window(self):
        self.tracker.note("gesture", seq=2, command_id=1, settle_ms=0)
        self.tracker.poll()
        self.tracker.note("speech", seq=3)  # nobody pressed anything: a focus announcement
        self.clock.ms = 100
        self.tracker.poll()
        self.assertEqual(self.types().count("idle"), 1)  # 0 ms would have fired at once; the setting needs 150
        self.clock.ms = 150
        self.tracker.poll()
        self.assertEqual([e["settleMs"] for e in self.streamer._queue if e["type"] == "idle"], [0, 150])

    def test_a_hand_pressed_key_or_a_modifier_does_not_shorten_a_step_already_running(self):
        self.tracker.note("gesture", seq=2, command_id=1, settle_ms=1000)
        self.clock.ms = 10
        self.tracker.note("gesture", seq=3)  # no command id
        self.clock.ms = 500
        self.tracker.poll()
        self.assertNotIn("idle", self.types())
        self.clock.ms = 1010
        self.tracker.poll()
        self.assertEqual([e["settleMs"] for e in self.streamer._queue if e["type"] == "idle"], [1000])

    def test_a_window_of_0_ends_the_step_at_once(self):
        self.tracker.note("gesture", seq=2, command_id=1, settle_ms=0)
        self.tracker.poll()
        self.assertEqual(self.types(), ["settled", "idle"])

    def test_a_late_utterance_inside_the_window_pushes_idle_back(self):
        self.tracker.note("gesture", seq=2)
        self.clock.ms = 100
        self.tracker.note("speech", seq=3)
        self.clock.ms = 200
        self.tracker.poll()
        self.assertNotIn("idle", self.types())
        self.clock.ms = 250
        self.tracker.poll()
        self.assertEqual(self.types().count("idle"), 1)

    def test_nothing_is_settled_while_nvda_has_events_queued(self):
        self.tracker.note("gesture", seq=2)
        self.busy = True
        self.clock.ms = 5000
        self.tracker.poll()
        self.assertEqual(self.types(), [])
        self.busy = False
        self.tracker.poll()
        self.assertEqual(self.types(), ["settled", "idle"])

    def test_a_cancelled_step_ends_in_idle_and_idle_is_sent_once(self):
        self.tracker.note("gesture", seq=2)
        self.tracker.note("cancel", seq=3)
        self.clock.ms = 300
        self.tracker.poll()
        self.tracker.poll()
        self.assertEqual(self.types(), ["settled", "idle"])


class Fields(unittest.TestCase):
    def test_the_field_table_is_the_node_clients(self):
        source = (Path(__file__).resolve().parent.parent / "client" / "protocol.ts").read_text(encoding="utf-8")
        table = source.split("export const EVENT_FIELDS = {", 1)[1].split("} as const", 1)[0]
        node = {name: re.findall(r'"(\w+)"', fields) for name, fields in re.findall(r"(\w+): \[([^\]]*)\]", table)}
        self.assertEqual(stream.EVENT_FIELDS, node)

if __name__ == "__main__":
    unittest.main()
