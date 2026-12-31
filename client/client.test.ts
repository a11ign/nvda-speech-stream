import assert from "node:assert/strict";
import type { Socket } from "node:net";
import { afterEach, describe, test } from "node:test";

import { SpeechStreamClient } from "./client.ts";
import { answer, closeAll, connect, fake, hello, line, made, speech, TOKEN } from "./fake-addon.ts";
import type { WithKeyId } from "./fake-addon.types.ts";

afterEach(closeAll);

describe("press", () => {
  test("resolves at idle with every utterance of the step, not only the first", async () => {
    const server = await fake((socket) => socket.write(hello()), answer("navigation landmark", "Main menu", "link"));
    const client = await connect(server);
    const step = await client.press("tab");
    assert.deepEqual(client.phraseLog(step), ["navigation landmark", "Main menu", "link"]);
    assert.equal(step.gesture.key, "tab");
    assert.equal(step.durationMs, 200);
  });

  test("a silent key still resolves, with no utterances", async () => {
    const server = await fake((socket) => socket.write(hello()), answer());
    const client = await connect(server);
    const step = await client.press("f13");
    assert.deepEqual(step.utterances, []);
  });

  test("an idle left over from the previous step does not end this one", async () => {
    const server = await fake(
      (socket) => socket.write(hello()),
      (socket, { key, id }) => {
        socket.write(line("idle", { after: 1, commandId: id - 1, settleMs: 150 }, 90));
        answer("real")(socket, { key, id });
      },
    );
    const client = await connect(server);
    const step = await client.press("tab");
    assert.deepEqual(step.utterances.map((u) => u.text), ["real"]);
  });

  test("an utterance that arrives late, before idle, belongs to the step", async () => {
    const server = await fake(
      (socket) => socket.write(hello()),
      (socket, { key, id }) => {
        socket.write(line("gesture", { key, isModifier: false, commandId: id }, 100));
        socket.write(speech("early", 120));
        setTimeout(() => socket.write(speech("late", 260)), 30);
        setTimeout(() => socket.write(line("idle", { after: made.seq, commandId: id, settleMs: 150 }, 410)), 80);
      },
    );
    const client = await connect(server);
    const step = await client.press("tab");
    assert.deepEqual(step.utterances.map((u) => u.text), ["early", "late"]);
  });

  test("two lines in one chunk and one line over two chunks are all read", async () => {
    const server = await fake(
      (socket) => socket.write(hello()),
      (socket, { key, id }) => {
        const gesture = line("gesture", { key, isModifier: false, commandId: id }, 100);
        const utterance = speech("whole", 150);
        const idle = line("idle", { after: made.seq, commandId: id, settleMs: 150 }, 300);
        socket.write(gesture + utterance.slice(0, 20));
        setTimeout(() => socket.write(utterance.slice(20) + idle), 20);
      },
    );
    const client = await connect(server);
    const step = await client.press("tab");
    assert.deepEqual(step.utterances.map((u) => u.text), ["whole"]);
  });

  test("the add-on's error for this key rejects it, with the add-on's words", async () => {
    const server = await fake(
      (socket) => socket.write(hello()),
      (socket, { id }) => socket.write(line("error", { where: "command", message: "commands are off in the add-on's settings", commandId: id })),
    );
    const client = await connect(server);
    await assert.rejects(client.press("tab"), /commands are off/);
  });

});

describe("press with a window of its own", () => {
  test("settleMs travels with the key, and a key without one sends none", async () => {
    const sent: Record<string, unknown>[] = [];
    const server = await fake((socket) => socket.write(hello()), (socket, message) => {
      sent.push(message);
      answer("x")(socket, message);
    });
    const client = await connect(server);
    await client.press("tab", { settleMs: 250 });
    await client.press("tab");
    await client.press("enter", { settleMs: 0 });
    assert.deepEqual(sent.map(({ key, settleMs }) => [key, settleMs]), [["tab", 250], ["tab", undefined], ["enter", 0]]);
    assert.ok(!("settleMs" in (sent[1] as object)));
  });

  test("a window that is not a whole number from 0 to 5000 is refused before anything is sent", async () => {
    const sent: unknown[] = [];
    const server = await fake((socket) => socket.write(hello()), (_socket, message) => { sent.push(message); });
    const client = await connect(server);
    for (const settleMs of [-1, 5001, 250.5, NaN, Infinity]) {
      await assert.rejects(client.press("tab", { settleMs }), /settleMs is a whole number from 0 to 5000/);
    }
    assert.deepEqual(sent, []);
  });

  test("the add-on's own error for a window it refuses ends the step", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, { id }) => socket.write(line("error", { where: "command", message: "settleMs is a whole number", commandId: id })));
    const client = await connect(server);
    await assert.rejects(client.press("tab", { settleMs: 250 }), /command: settleMs is a whole number/);
  });
});

describe("sendKey and onEvent", () => {
  test("sendKey sends at once, even while a step is still running, and returns the command id", async () => {
    const sent: WithKeyId[] = [];
    const server = await fake((socket) => socket.write(hello()), (_socket, message) => { sent.push(message); });
    const client = await connect(server);
    const first = ignoreFailure(client.press("NVDA+downArrow"));
    await new Promise((resolve) => setTimeout(resolve, 50));
    const id = client.sendKey("downArrow", { settleMs: 250 });
    await new Promise((resolve) => setTimeout(resolve, 50));
    assert.deepEqual(sent.map((message) => [message.key, message.id]), [["NVDA+downArrow", 1], ["downArrow", id]]);
    assert.equal(id, 2);
    assert.throws(() => client.sendKey("tab", { settleMs: 9999 }), /settleMs is a whole number/);
    client.close();
    await first;
  });

  test("a listener sees every event, heartbeats included, until it is removed", async () => {
    const server = await fake((socket) => socket.write(hello()));
    const client = await connect(server);
    const seen: string[] = [];
    const stop = client.onEvent((event) => { seen.push(event.type); });
    const socket = await server.client();
    socket.write(line("heartbeat") + speech("a", 1));
    await new Promise((resolve) => setTimeout(resolve, 50));
    stop();
    socket.write(line("heartbeat"));
    await new Promise((resolve) => setTimeout(resolve, 50));
    assert.deepEqual(seen, ["heartbeat", "speech"]);
  });
});

describe("a listener that throws", () => {
  test("does not stop the step waiting for an idle in the same chunk", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, { key, id }) => {
      socket.write(line("gesture", { key, isModifier: false, commandId: id }, 100) + speech("a", 120) + line("idle", { after: made.seq, commandId: id, settleMs: 150 }, 300));
    });
    const client = await connect(server);
    client.onEvent(() => {
      throw new Error("a bad listener");
    });
    const step = await client.press("tab");
    assert.deepEqual(client.phraseLog(step), ["a"]);
  });
});

describe("press, when the stream is not tidy", () => {
  test("a key pressed by hand during the step does not leave it waiting for an idle that names another command", async () => {
    const server = await fake(
      (socket) => socket.write(hello()),
      (socket, { key, id }) => {
        socket.write(line("gesture", { key, isModifier: false, commandId: id }, 100));
        const mine = made.seq;
        socket.write(line("gesture", { key: "x", isModifier: false, commandId: null }, 110));
        socket.write(speech("both", 120));
        socket.write(line("idle", { after: mine + 1, commandId: null, settleMs: 150 }, 300));
      },
    );
    const client = await connect(server);
    const step = await client.press("tab");
    assert.deepEqual(step.utterances.map((u) => u.text), ["both"]);
  });

  test("keys pressed together run one after the other, each with its own utterances", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, message) => setTimeout(() => answer(message.key)(socket, message), 20));
    const client = await connect(server);
    const [first, second] = await Promise.all([client.press("a"), client.press("b")]);
    assert.deepEqual([first.utterances[0]?.text, second.utterances[0]?.text], ["a", "b"]);
    assert.ok(first.idle.seq < second.gesture.seq);
  });

  test("events lost to a full buffer reject the step instead of shortening it silently", async () => {
    const server = await fake(
      (socket) => socket.write(hello()),
      (socket, { key, id }) => {
        socket.write(line("gesture", { key, isModifier: false, commandId: id }, 100));
        socket.write(line("dropped", { count: 3, fromSeq: 10, toSeq: 12 }, 110));
      },
    );
    const client = await connect(server);
    await assert.rejects(client.press("tab"), /3 events were lost/);
  });

  test("a key that never reaches idle is a timeout error, not a hang", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, { key, id }) => socket.write(line("gesture", { key, isModifier: false, commandId: id })));
    const client = await connect(server, { stepTimeoutMs: 100, heartbeatTimeoutMs: 5000 });
    await assert.rejects(client.press("tab"), /timed out after 100 ms waiting for idle after key 1/);
  });
});

describe("perform", () => {
  test("one step per chord, in order", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, message) => answer(message.key)(socket, message));
    const client = await connect(server);
    const steps = await client.perform(["NVDA+downArrow", "h"]);
    assert.deepEqual(steps.map((step) => step.utterances[0]?.text), ["NVDA+downArrow", "h"]);
  });
});

describe("waitUntilIdle", () => {
  test("returns at once when NVDA is quiet", async () => {
    const server = await fake((socket) => socket.write(hello()));
    const client = await connect(server);
    await assert.doesNotReject(client.waitUntilIdle(200));
  });

  test("returns at once again once the idle has arrived", async () => {
    const server = await fake((socket) => {
      socket.write(hello());
      setTimeout(() => socket.write(speech("busy", 1)), 10);
      setTimeout(() => socket.write(line("idle", { after: null, commandId: null, settleMs: 150 }, 2)), 40);
    });
    const client = await connect(server, { stepTimeoutMs: 1500 });
    await new Promise((resolve) => setTimeout(resolve, 20));
    await client.waitUntilIdle(1000);
    const started = Date.now();
    await client.waitUntilIdle(1000);
    assert.ok(Date.now() - started < 200, "quiet now: must not wait for another idle that never comes");
  });

  test("waits for the idle after speech that has started", async () => {
    const server = await fake((socket) => {
      socket.write(hello());
      setTimeout(() => socket.write(speech("busy", 1)), 20);
      setTimeout(() => socket.write(line("idle", { after: null, commandId: null, settleMs: 150 }, 2)), 120);
    });
    const client = await connect(server);
    await new Promise((resolve) => setTimeout(resolve, 60));
    const started = Date.now();
    await client.waitUntilIdle(1000);
    assert.ok(Date.now() - started >= 40);
  });
});

describe("a socket that is closed or silent", () => {
  test("a socket that closes rejects the step waiting on it, and every later call", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket) => socket.destroy());
    const client = await connect(server);
    await assert.rejects(client.press("tab"), /closed/);
    await assert.rejects(client.press("tab"), /closed/);
  });

  test("a half-open socket, which sends nothing and never closes, is found by the heartbeat", async () => {
    const server = await fake((socket) => socket.write(hello()), () => undefined);
    const client = await connect(server, { heartbeatTimeoutMs: 120, stepTimeoutMs: 5000 });
    await assert.rejects(client.press("tab"), /half open/);
  });

  test("heartbeats keep a quiet socket alive", async () => {
    const server = await fake((socket) => {
      socket.write(hello());
      const timer = setInterval(() => socket.write(line("heartbeat")), 30);
      socket.on("close", () => clearInterval(timer));
    });
    const client = await connect(server, { heartbeatTimeoutMs: 150 });
    await new Promise((resolve) => setTimeout(resolve, 400));
    await assert.doesNotReject(client.waitUntilIdle(100));
  });

  test("a blank line from the add-on fails the client too", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket) => socket.write("\n"));
    const client = await connect(server);
    await assert.rejects(client.press("tab"), /malformed line/);
  });

  test("a line that is not an event fails the client rather than being skipped", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket) => socket.write("garbage\n"));
    const client = await connect(server);
    await assert.rejects(client.press("tab"), /malformed line/);
  });

  test("nothing listening is a connect error", async () => {
    await assert.rejects(SpeechStreamClient.connect({ port: 1, token: TOKEN, connectTimeoutMs: 500 }), /cannot connect|no hello/);
  });

  test("a server whose first line is not hello is refused", async () => {
    const server = await fake((socket) => socket.write(line("cancel")));
    await assert.rejects(SpeechStreamClient.connect({ port: server.port, token: TOKEN, connectTimeoutMs: 500 }), /not hello/);
  });
});

/**
 * Writes one event and returns its `seq`.
 * @param socket the client's connection
 * @param type the event's type
 * @param fields what it carries besides the envelope
 */
const emit = (socket: Socket, type: string, fields: Record<string, unknown> = {}): number => {
  socket.write(line(type, fields));
  return made.seq;
};
/** A cancel on `socket`, as a key makes one for itself before the utterance that is waited for. */
const emitKeysOwnCancel = (socket: Socket): number => emit(socket, "cancel");
async function connected() {
  const server = await fake((socket) => socket.write(hello()));
  const client = await connect(server, { heartbeatTimeoutMs: 5000 });
  return { client, socket: await server.client() };
}
const arrived = () => new Promise((resolve) => setTimeout(resolve, 50));
/** Waits for `step`, whether it succeeds or not. */
async function ignoreFailure(step: Promise<unknown>): Promise<void> {
  try {
    await step;
  } catch {
    // A step that is never answered fails when the client is closed.
  }
}
const object = { how: "event", role: "LINK", states: [], name: "Home", ms: 0 };

describe("access", () => {
  test("the token is the first line sent", async () => {
    const server = await fake((socket) => socket.write(hello()));
    await connect(server);
    assert.deepEqual(server.auths.map((text) => JSON.parse(text)), [{ type: "auth", token: TOKEN }]);
  });

  test("a refusal is a connect error with the add-on's words", async () => {
    const server = await fake((socket) => socket.end(line("error", { where: "auth", message: "wrong session token", commandId: null })));
    await assert.rejects(connect(server), /refused: wrong session token/);
  });
});

describe("pressScript", () => {
  test("resolves at scriptDone, without an idle, with what was said up to there", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, { key, id }) => {
      const after = emit(socket, "gesture", { key, isModifier: false, commandId: id });
      socket.write(speech("said by the script", 1));
      emit(socket, "scriptDone", { commandId: id, after, mode: "browse" });
      socket.write(speech("later", 2));
    });
    const client = await connect(server);
    const step = await client.pressScript("downArrow");
    assert.deepEqual(step.utterances.map((u) => u.text), ["said by the script"]);
    assert.equal(step.done.after, step.gesture.seq);
  });

  test("the add-on's error for this key rejects it", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, { id }) => emit(socket, "error", { where: "command", message: "no such key", commandId: id }));
    const client = await connect(server);
    await assert.rejects(client.pressScript("nope"), /no such key/);
  });

  test("a key whose script never finishes is a timeout naming scriptDone", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, { key, id }) => emit(socket, "gesture", { key, isModifier: false, commandId: id }));
    const client = await connect(server, { stepTimeoutMs: 100, heartbeatTimeoutMs: 5000 });
    await assert.rejects(client.pressScript("tab"), /waiting for scriptDone after key 1/);
  });
});

describe("waits that end on events", () => {
  test("an event that has already arrived counts, and one at or before afterSeq does not", async () => {
    const { client, socket } = await connected();
    const old = emit(socket, "event", { name: "gainFocus", source: object });
    const mine = emit(socket, "event", { name: "gainFocus", source: object });
    const settled = emit(socket, "settled", { after: null });
    await arrived();
    const event = await client.waitForNvdaEvent(["gainFocus", "valueChange"], { afterSeq: old });
    assert.equal(event.seq, mine);
    const next = await client.waitForSettled({ afterSeq: event.seq });
    assert.equal(next.seq, settled);
    await assert.rejects(client.waitForSettled({ afterSeq: settled, timeoutMs: 80 }), /waiting for settled/);
  });

  test("a buffer wait ends on ready, not on loading", async () => {
    const { client, socket } = await connected();
    const loading = emit(socket, "buffer", { state: "loading", document: 2, mode: null });
    const wait = client.waitForBuffer({ afterSeq: 0 });
    await arrived();
    const ready = emit(socket, "buffer", { state: "ready", document: 2, mode: "browse" });
    assert.ok(loading < ready);
    const ended = await wait;
    assert.equal(ended.seq, ready);
  });

  test("an index wait ends on that index, and a cancel after its utterance rejects it", async () => {
    const { client, socket } = await connected();
    const wait = client.waitForIndex(7, { afterSeq: 0 });
    emitKeysOwnCancel(socket);
    emit(socket, "synthSpeak", { indexes: [7] });
    emit(socket, "index", { index: 6 });
    const seven = emit(socket, "index", { index: 7 });
    const ended = await wait;
    assert.equal(ended.seq, seven);
    const handed = emit(socket, "synthSpeak", { indexes: [8] });
    emit(socket, "cancel");
    await arrived();
    await assert.rejects(client.waitForIndex(8, { afterSeq: handed }), /cancelled before index 8/);
  });

  test("events lost after afterSeq reject the wait", async () => {
    const { client, socket } = await connected();
    socket.write(line("dropped", { count: 2, fromSeq: 40, toSeq: 41 }));
    await arrived();
    await assert.rejects(client.waitForSettled({ afterSeq: 0 }), /2 events were lost/);
  });

  test("ping resolves on its own pong, and times out when the main thread says nothing though heartbeats come", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, message) => {
      const { id } = message;
      if (id === 1) emit(socket, "pong", { id, mode: null });
      else emit(socket, "heartbeat");
    });
    const client = await connect(server, { heartbeatTimeoutMs: 5000 });
    await client.ping(1000);
    await assert.rejects(client.ping(100), /main thread to answer ping 2/);
  });
});
