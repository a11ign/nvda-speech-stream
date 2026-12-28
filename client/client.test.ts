import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createServer, type Server, type Socket } from "node:net";
import { afterEach, describe, test } from "node:test";
import { SpeechStreamClient } from "./client.ts";
import { EVENT_FIELDS, type EventOf, LineSplitter, parseEvent } from "./protocol.ts";

const fixtureLines = readFileSync(new URL("../test/fixtures/session.jsonl", import.meta.url), "utf8").trim().split("\n");

let seq = 0;
const line = (type: string, fields: Record<string, unknown> = {}, t = 0): string =>
  `${JSON.stringify({ v: 2, seq: ++seq, t, type, ...fields })}\n`;
const hello = (): string => line("hello", { nvda: "2026.1.1", wallClock: 1, commands: true, settleMs: 150 });
const speech = (text: string, t: number): string =>
  line("speech", { raw: `['${text}']`, strings: [text], text, commands: [], priority: "NORMAL", trigger: { kind: "unknown" }, source: { how: "focus", role: null, states: [], name: null, ms: 0 } }, t);

const TOKEN = "session-secret";

interface Fake {
  port: number;
  /** The first line of each connection. */
  auths: string[];
  client(): Promise<Socket>;
}

const open: { server: Server; sockets: Socket[]; client?: SpeechStreamClient }[] = [];

afterEach(async () => {
  for (const item of open.splice(0)) {
    item.client?.close();
    for (const socket of item.sockets) socket.destroy();
    item.server.close();
  }
});

/** A fake add-on, which reads the token before anything else: `onKey` answers each key line the client sends. */
async function fake(onConnect: (socket: Socket) => void, onKey?: (socket: Socket, message: { key: string; id: number }) => void): Promise<Fake> {
  const state = { server: createServer(), sockets: [] as Socket[] };
  const auths: string[] = [];
  open.push(state);
  state.server.on("connection", (socket) => {
    state.sockets.push(socket);
    let buffer = "";
    let authed = false;
    socket.on("data", (chunk) => {
      const lines = (buffer + chunk.toString()).split("\n");
      buffer = lines.pop() ?? "";
      for (const text of lines) {
        if (authed) onKey?.(socket, JSON.parse(text));
        else {
          authed = true;
          auths.push(text);
          onConnect(socket);
        }
      }
    });
    socket.on("error", () => undefined);
  });
  await new Promise<void>((resolve) => state.server.listen(0, "127.0.0.1", resolve));
  const port = (state.server.address() as { port: number }).port;
  return { port, auths, client: async () => state.sockets[0] as Socket };
}

async function connect(fakeServer: Fake, extra = {}): Promise<SpeechStreamClient> {
  const client = await SpeechStreamClient.connect({ port: fakeServer.port, token: TOKEN, heartbeatTimeoutMs: 400, stepTimeoutMs: 1500, ...extra });
  const entry = open[open.length - 1];
  if (entry) entry.client = client;
  return client;
}

/** Answers a key with a gesture, the given utterances and an idle. */
const answer = (...phrases: string[]) => (socket: Socket, { key, id }: { key: string; id: number }) => {
  socket.write(line("gesture", { key, isModifier: false, commandId: id }, 100));
  phrases.forEach((phrase, index) => socket.write(speech(phrase, 150 + index * 5)));
  socket.write(line("idle", { after: seq, commandId: id, settleMs: 150 }, 300));
};

describe("the protocol", () => {
  test("scriptDone, pong and buffer carry the mode NVDA is in, and one without it is refused", () => {
    for (const type of ["scriptDone", "pong", "buffer"]) {
      const event = fixtureLines.map(parseEvent).find((each) => each.type === type) as unknown as Record<string, unknown>;
      assert.ok("mode" in event, type);
      const without = Object.fromEntries(Object.entries(event).filter(([field]) => field !== "mode"));
      assert.throws(() => parseEvent(JSON.stringify(without)), new RegExp(`${type} lacks mode`));
    }
  });

  test("every line of the shared fixture parses, and every event type appears in it", () => {
    const events = fixtureLines.map(parseEvent);
    assert.deepEqual(new Set(events.map((event) => event.type)), new Set(Object.keys(EVENT_FIELDS)));
  });

  test("the fixture shows a build that sends every change, and a change with nothing read", () => {
    const events = fixtureLines.map(parseEvent);
    const hello = events.find((event) => event.type === "hello");
    const change = events.find((event) => event.type === "bufferChange");
    assert.equal(hello?.bufferChanges, true);
    assert.equal(change?.ms, null);
  });

  test("an older build's hello, which says nothing of changes, is still a hello", () => {
    const old = parseEvent(line("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150 }).trim());
    assert.equal(old.type === "hello" && old.bufferChanges, undefined);
  });

  test("a line that is not an event is refused, naming what is wrong", () => {
    assert.throws(() => parseEvent("nope"), /not JSON/);
    assert.throws(() => parseEvent('{"v":2,"seq":1,"t":0}'), /missing type/);
    assert.throws(() => parseEvent('{"v":2,"seq":1,"t":0,"type":"idle"}'), /idle lacks after/);
    assert.throws(() => parseEvent('{"v":1,"seq":1,"t":0,"type":"cancel"}'), /protocol version 1/);
  });

  test("lines are read whole whether they arrive in pieces or together", () => {
    const splitter = new LineSplitter();
    assert.deepEqual(splitter.push('{"a":1}\n{"b"'), ['{"a":1}']);
    assert.deepEqual(splitter.push(':2}\n{"c":3}\n'), ['{"b":2}', '{"c":3}']);
  });

  test("a blank line is kept, and parseEvent refuses it", () => {
    assert.deepEqual(new LineSplitter().push('{"a":1}\n\n'), ['{"a":1}', ""]);
    assert.throws(() => parseEvent(""), /not JSON/);
  });
});

describe("askForFocus", () => {
  const asking = (): string => line("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150, focusCommand: true });

  test("sends the question and resolves with its own answer, not the add-on's repair", async () => {
    const sent: unknown[] = [];
    const server = await fake((socket) => socket.write(asking()), (socket, message) => {
      sent.push(message);
      socket.write(line("focusRetaken", { reason: "setting it was cancelled", id: null, source: null, inDocument: false }));
      socket.write(line("focusRetaken", { reason: "a client asked", id: message.id, source: null, inDocument: true }));
    });
    const client = await connect(server);
    const answer = await client.askForFocus();
    assert.deepEqual(sent, [{ type: "focus", id: 1 }]);
    assert.deepEqual([answer.id, answer.inDocument], [1, true]);
  });

  test("waits its turn behind a key still being pressed", async () => {
    const sent: string[] = [];
    const server = await fake((socket) => socket.write(asking()), (socket, message) => {
      sent.push(message.key ?? "focus");
      if (message.key) setTimeout(() => answer()(socket, message), 20);
      else socket.write(line("focusRetaken", { reason: "a client asked", id: message.id, source: null, inDocument: true }));
    });
    const client = await connect(server);
    const pressed = client.press("tab");
    const asked = client.askForFocus();
    await Promise.all([pressed, asked]);
    assert.deepEqual(sent, ["tab", "focus"]);
  });

  test("lost events reject it, since the answer may be among them", async () => {
    const server = await fake((socket) => socket.write(asking()), (socket) => socket.write(line("dropped", { count: 2, fromSeq: 1, toSeq: 2 })));
    const client = await connect(server);
    await assert.rejects(client.askForFocus(), /events were lost/);
  });

  test("a refusal that names the question rejects it", async () => {
    const server = await fake((socket) => socket.write(asking()), (socket, { id }) => socket.write(line("error", { where: "command", message: "commands are off in the add-on's settings", commandId: id })));
    const client = await connect(server);
    await assert.rejects(client.askForFocus(), /commands are off/);
  });

  test("an older build, whose hello says nothing of it, is not asked", async () => {
    const sent: unknown[] = [];
    const server = await fake((socket) => socket.write(hello()), (_socket, message) => sent.push(message));
    const client = await connect(server);
    await assert.rejects(client.askForFocus(), /takes no question/);
    assert.deepEqual(sent, []);
  });

  test("the fixture's build takes the question, and its repair says what it found", () => {
    const events = fixtureLines.map(parseEvent);
    const first = events.find((event) => event.type === "hello");
    const repair = events.find((event) => event.type === "focusRetaken");
    assert.equal(first?.focusCommand, true);
    assert.deepEqual([repair?.id, repair?.source?.role, repair?.inDocument], [null, "LINK", true]);
  });
});

describe("askNear", () => {
  const asking = (): string => line("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150, nearLine: true });
  const near = (id: number): string => line("near", { id, document: 1, rect: { left: 8, top: 16, width: 640, height: 58 }, text: "Raised", focus: { states: [], rect: null }, ms: 1 });

  test("sends the question and resolves with the answer that carries its id", async () => {
    const sent: unknown[] = [];
    const server = await fake((socket) => socket.write(asking()), (socket, message) => {
      sent.push(message);
      socket.write(near(message.id + 1));
      socket.write(line("focusRetaken", { reason: "a client asked", id: message.id, source: null, inDocument: true }));
      socket.write(near(message.id));
    });
    const client = await connect(server);
    const answer = await client.askNear();
    assert.deepEqual(sent, [{ type: "near", id: 1 }]);
    assert.deepEqual([answer.type, answer.id, answer.rect?.height, answer.text], ["near", 1, 58, "Raised"]);
  });

  test("waits its turn behind a key still being pressed", async () => {
    const sent: string[] = [];
    const server = await fake((socket) => socket.write(asking()), (socket, message) => {
      sent.push(message.key ?? "near");
      if (message.key) setTimeout(() => answer()(socket, message), 20);
      else socket.write(near(message.id));
    });
    const client = await connect(server);
    const pressed = client.press("tab");
    const asked = client.askNear();
    await Promise.all([pressed, asked]);
    assert.deepEqual(sent, ["tab", "near"]);
  });

  test("a question never answered rejects in the time it was given", async () => {
    const server = await fake((socket) => socket.write(asking()), () => undefined);
    const client = await connect(server);
    await assert.rejects(client.askNear(30), /timed out after 30 ms waiting for the answer to near question 1/);
  });

  test("an older build, whose hello says nothing of it, is not asked", async () => {
    const sent: unknown[] = [];
    const server = await fake((socket) => socket.write(hello()), (_socket, message) => sent.push(message));
    const client = await connect(server);
    await assert.rejects(client.askNear(), /takes no question/);
    assert.deepEqual(sent, []);
  });

  test("the fixture's build takes the question, and its answer is read", () => {
    const events = fixtureLines.map(parseEvent);
    assert.equal(events.find((event) => event.type === "hello")?.nearLine, true);
    assert.deepEqual(events.find((event) => event.type === "near")?.rect, { left: 8, top: 16, width: 640, height: 58 });
  });
});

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
    const step = await (await connect(server)).press("f13");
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
    const step = await (await connect(server)).press("tab");
    assert.deepEqual(step.utterances.map((u) => u.text), ["real"]);
  });

  test("an utterance that arrives late, before idle, belongs to the step", async () => {
    const server = await fake(
      (socket) => socket.write(hello()),
      (socket, { key, id }) => {
        socket.write(line("gesture", { key, isModifier: false, commandId: id }, 100));
        socket.write(speech("early", 120));
        setTimeout(() => socket.write(speech("late", 260)), 30);
        setTimeout(() => socket.write(line("idle", { after: seq, commandId: id, settleMs: 150 }, 410)), 80);
      },
    );
    const step = await (await connect(server)).press("tab");
    assert.deepEqual(step.utterances.map((u) => u.text), ["early", "late"]);
  });

  test("two lines in one chunk and one line over two chunks are all read", async () => {
    const server = await fake(
      (socket) => socket.write(hello()),
      (socket, { key, id }) => {
        const gesture = line("gesture", { key, isModifier: false, commandId: id }, 100);
        const utterance = speech("whole", 150);
        const idle = line("idle", { after: seq, commandId: id, settleMs: 150 }, 300);
        socket.write(gesture + utterance.slice(0, 20));
        setTimeout(() => socket.write(utterance.slice(20) + idle), 20);
      },
    );
    const step = await (await connect(server)).press("tab");
    assert.deepEqual(step.utterances.map((u) => u.text), ["whole"]);
  });

  test("the add-on's error for this key rejects it, with the add-on's words", async () => {
    const server = await fake(
      (socket) => socket.write(hello()),
      (socket, { id }) => socket.write(line("error", { where: "command", message: "commands are off in the add-on's settings", commandId: id })),
    );
    await assert.rejects((await connect(server)).press("tab"), /commands are off/);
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
    const server = await fake((socket) => socket.write(hello()), (_socket, message) => sent.push(message));
    const client = await connect(server);
    for (const settleMs of [-1, 5001, 250.5, Number.NaN, Number.POSITIVE_INFINITY]) {
      await assert.rejects(client.press("tab", { settleMs }), /settleMs is a whole number from 0 to 5000/);
    }
    assert.deepEqual(sent, []);
  });

  test("the add-on's own error for a window it refuses ends the step", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, { id }) => socket.write(line("error", { where: "command", message: "settleMs is a whole number", commandId: id })));
    await assert.rejects((await connect(server)).press("tab", { settleMs: 250 }), /command: settleMs is a whole number/);
  });
});

describe("sendKey and onEvent", () => {
  test("sendKey sends at once, even while a step is still running, and returns the command id", async () => {
    const sent: { key: string; id: number }[] = [];
    const server = await fake((socket) => socket.write(hello()), (_socket, message) => sent.push(message));
    const client = await connect(server);
    const first = client.press("NVDA+downArrow").catch(() => undefined); // never answered: the step stays open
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
    const stop = client.onEvent((event) => seen.push(event.type));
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
      socket.write(line("gesture", { key, isModifier: false, commandId: id }, 100) + speech("a", 120) + line("idle", { after: seq, commandId: id, settleMs: 150 }, 300));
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
        const mine = seq;
        socket.write(line("gesture", { key: "x", isModifier: false, commandId: null }, 110));
        socket.write(speech("both", 120));
        socket.write(line("idle", { after: mine + 1, commandId: null, settleMs: 150 }, 300));
      },
    );
    const step = await (await connect(server)).press("tab");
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
    await assert.rejects((await connect(server)).press("tab"), /3 events were lost/);
  });

  test("a key that never reaches idle is a timeout error, not a hang", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, { key, id }) => socket.write(line("gesture", { key, isModifier: false, commandId: id })));
    await assert.rejects((await connect(server, { stepTimeoutMs: 100, heartbeatTimeoutMs: 5000 })).press("tab"), /timed out after 100 ms waiting for idle after key 1/);
  });
});

describe("perform", () => {
  test("one step per chord, in order", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, message) => answer(message.key)(socket, message));
    const steps = await (await connect(server)).perform(["NVDA+downArrow", "h"]);
    assert.deepEqual(steps.map((step) => step.utterances[0]?.text), ["NVDA+downArrow", "h"]);
  });
});

describe("waitUntilIdle", () => {
  test("returns at once when NVDA is quiet", async () => {
    const server = await fake((socket) => socket.write(hello()));
    await (await connect(server)).waitUntilIdle(200);
  });

  test("returns at once again once the idle has arrived", async () => {
    const server = await fake((socket) => {
      socket.write(hello());
      setTimeout(() => socket.write(speech("busy", 1)), 10);
      setTimeout(() => socket.write(line("idle", { after: null, commandId: null, settleMs: 150 }, 2)), 40);
    });
    const client = await connect(server, { stepTimeoutMs: 1500 });
    await new Promise((resolve) => setTimeout(resolve, 20));
    await client.waitUntilIdle(1000); // busy: waits for the idle
    const started = Date.now();
    await client.waitUntilIdle(1000); // quiet now: must not wait for another idle that never comes
    assert.ok(Date.now() - started < 200);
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
    await client.waitUntilIdle(100);
  });

  test("a blank line from the add-on fails the client too", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket) => socket.write("\n"));
    await assert.rejects((await connect(server)).press("tab"), /malformed line/);
  });

  test("a line that is not an event fails the client rather than being skipped", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket) => socket.write("garbage\n"));
    await assert.rejects((await connect(server)).press("tab"), /malformed line/);
  });

  test("nothing listening is a connect error", async () => {
    await assert.rejects(SpeechStreamClient.connect({ port: 1, token: TOKEN, connectTimeoutMs: 500 }), /cannot connect|no hello/);
  });

  test("a server whose first line is not hello is refused", async () => {
    const server = await fake((socket) => socket.write(line("cancel")));
    await assert.rejects(SpeechStreamClient.connect({ port: server.port, token: TOKEN, connectTimeoutMs: 500 }), /not hello/);
  });
});

/** Writes one event and returns its `seq`. */
const emit = (socket: Socket, type: string, fields: Record<string, unknown> = {}): number => {
  socket.write(line(type, fields));
  return seq;
};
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
    await assert.rejects((await connect(server)).pressScript("nope"), /no such key/);
  });

  test("a key whose script never finishes is a timeout naming scriptDone", async () => {
    const server = await fake((socket) => socket.write(hello()), (socket, { key, id }) => emit(socket, "gesture", { key, isModifier: false, commandId: id }));
    await assert.rejects((await connect(server, { stepTimeoutMs: 100, heartbeatTimeoutMs: 5000 })).pressScript("tab"), /waiting for scriptDone after key 1/);
  });
});

describe("waits that end on events", () => {
  async function connected(extra = {}) {
    const server = await fake((socket) => socket.write(hello()));
    const client = await connect(server, { heartbeatTimeoutMs: 5000, ...extra });
    return { client, socket: await server.client() };
  }
  const arrived = () => new Promise((resolve) => setTimeout(resolve, 50));

  test("an event that has already arrived counts, and one at or before afterSeq does not", async () => {
    const { client, socket } = await connected();
    const old = emit(socket, "event", { name: "gainFocus", source: object });
    const mine = emit(socket, "event", { name: "gainFocus", source: object });
    const settled = emit(socket, "settled", { after: null });
    await arrived();
    const event = await client.waitForNvdaEvent(["gainFocus", "valueChange"], { afterSeq: old });
    assert.equal(event.seq, mine);
    assert.equal((await client.waitForSettled({ afterSeq: event.seq })).seq, settled);
    await assert.rejects(client.waitForSettled({ afterSeq: settled, timeoutMs: 80 }), /waiting for settled/);
  });

  test("a buffer wait ends on ready, not on loading", async () => {
    const { client, socket } = await connected();
    const loading = emit(socket, "buffer", { state: "loading", document: 2, mode: null });
    const wait = client.waitForBuffer({ afterSeq: 0 });
    await arrived();
    const ready = emit(socket, "buffer", { state: "ready", document: 2, mode: "browse" });
    assert.ok(loading < ready);
    assert.equal((await wait).seq, ready);
  });

  test("an index wait ends on that index, and a cancel after its utterance rejects it", async () => {
    const { client, socket } = await connected();
    const wait = client.waitForIndex(7, { afterSeq: 0 });
    emit(socket, "cancel"); // the key's own, before the utterance it is waiting for
    emit(socket, "synthSpeak", { indexes: [7] });
    emit(socket, "index", { index: 6 });
    const seven = emit(socket, "index", { index: 7 });
    assert.equal((await wait).seq, seven);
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

// Read through the event's type, so typecheck fails if a field the add-on sends is not declared (A11-1046).
test("the types say the document's API and the hello that announces it", () => {
  const hello = parseEvent(line("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150, documentApi: true })) as EventOf<"hello">;
  const pong = parseEvent(line("pong", { id: 1, mode: null, api: "uia" })) as EventOf<"pong">;
  assert.deepEqual([hello.documentApi, pong.api], [true, "uia"]);
});

test("the types say which speech a key's script made, and the hello that announces it (A11-1046)", () => {
  const hello = parseEvent(line("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150, scriptSpeech: true })) as EventOf<"hello">;
  const said = parseEvent(line("speech", { raw: "", strings: [], text: "", commands: [], priority: "NORMAL", trigger: { kind: "unknown" }, source: {}, inScript: false })) as EventOf<"speech">;
  assert.deepEqual([hello.scriptSpeech, said.inScript], [true, false]);
});
