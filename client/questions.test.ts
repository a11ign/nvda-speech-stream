import assert from "node:assert/strict";
import { afterEach, describe, test } from "node:test";

import { answer, closeAll, connect, fake, fixtureLines, hello, line } from "./fake-addon.ts";
import { parseEvent } from "./protocol.ts";

const askingFocus = (): string => line("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150, focusCommand: true });
const askingNear = (): string => line("hello", { nvda: "2026.3.2", wallClock: 1, commands: true, settleMs: 150, nearLine: true });
const near = (id: number): string => line("near", { id, document: 1, rect: { left: 8, top: 16, width: 640, height: 58 }, text: "Raised", focus: { states: [], rect: null }, ms: 1 });

afterEach(closeAll);

describe("askForFocus", () => {
  test("sends the question and resolves with its own answer, not the add-on's repair", async () => {
    const sent: unknown[] = [];
    const server = await fake((socket) => socket.write(askingFocus()), (socket, message) => {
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
    const server = await fake((socket) => socket.write(askingFocus()), (socket, message) => {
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
    const server = await fake((socket) => socket.write(askingFocus()), (socket) => socket.write(line("dropped", { count: 2, fromSeq: 1, toSeq: 2 })));
    const client = await connect(server);
    await assert.rejects(client.askForFocus(), /events were lost/);
  });

  test("a refusal that names the question rejects it", async () => {
    const server = await fake((socket) => socket.write(askingFocus()), (socket, { id }) => socket.write(line("error", { where: "command", message: "commands are off in the add-on's settings", commandId: id })));
    const client = await connect(server);
    await assert.rejects(client.askForFocus(), /commands are off/);
  });

  test("an older build, whose hello says nothing of it, is not asked", async () => {
    const sent: unknown[] = [];
    const server = await fake((socket) => socket.write(hello()), (_socket, message) => { sent.push(message); });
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
  test("sends the question and resolves with the answer that carries its id", async () => {
    const sent: unknown[] = [];
    const server = await fake((socket) => socket.write(askingNear()), (socket, message) => {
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
    const server = await fake((socket) => socket.write(askingNear()), (socket, message) => {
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
    const server = await fake((socket) => socket.write(askingNear()), () => undefined);
    const client = await connect(server);
    await assert.rejects(client.askNear(30), /timed out after 30 ms waiting for the answer to near question 1/);
  });

  test("an older build, whose hello says nothing of it, is not asked", async () => {
    const sent: unknown[] = [];
    const server = await fake((socket) => socket.write(hello()), (_socket, message) => { sent.push(message); });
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
