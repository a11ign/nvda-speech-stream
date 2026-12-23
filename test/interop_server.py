"""A real add-on core (stream.py) answering keys like NVDA would, for the Node client's interop test. Prints its port, then runs until stdin closes."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "addon"))
from nvda_stubs import load_stream  # noqa: E402

stream = load_stream()
streamer = stream.Streamer({**stream.DEFAULTS, "port": 0, "commands": True, "token": "interop-token", "heartbeatMs": 200}, nvda_version="interop")


def on_command(message):
    gesture = streamer.emit("gesture", key=message["key"], isModifier=False, commandId=message["id"])
    for phrase in ("landmark context", message["key"]):
        streamer.emit("speech", raw=repr([phrase]), strings=[phrase], text=phrase, commands=[], priority="NORMAL", trigger={"kind": "key", "key": message["key"], "commandId": message["id"]}, source={"how": "focus", "role": "LINK", "states": [], "name": phrase, "ms": 0.1})
    streamer.emit("scriptDone", commandId=message["id"], after=gesture["seq"], mode="browse")
    time.sleep(0.01)
    streamer.emit("idle", after=gesture["seq"], commandId=message["id"], settleMs=150)


streamer.on_command = on_command
streamer.on_ping = lambda ping_id: streamer.emit("pong", id=ping_id, mode=None)
streamer.start()
print(streamer.port, flush=True)
sys.stdin.read()
streamer.stop()
