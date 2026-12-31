import { readFileSync } from "node:fs";
import { createServer, type Socket } from "node:net";

import { SpeechStreamClient } from "./client.ts";
import type { Fake, FakeHandlers, FakeOnConnect, FakeOnKey, Open, TakeLine, WithKeyId, WithPort } from "./fake-addon.types.ts";

export const fixtureLines = readFileSync(new URL("../test/fixtures/session.jsonl", import.meta.url), "utf8").trim().split("\n");

/** The `seq` of the last line made. */
export const made = { seq: 0 };

/** One line of the stream: an event of `type` with `fields`, at time `t` on the add-on's clock. */
export const line = (type: string, fields: Record<string, unknown> = {}, t = 0): string =>
  `${JSON.stringify({ v: 2, seq: ++made.seq, t, type, ...fields })}\n`;
export const hello = (): string => line("hello", { nvda: "2026.1.1", wallClock: 1, commands: true, settleMs: 150 });
/** A `speech` line that says `text` at time `t`. */
export const speech = (text: string, t: number): string =>
  line("speech", { raw: `['${text}']`, strings: [text], text, commands: [], priority: "NORMAL", trigger: { kind: "unknown" }, source: { how: "focus", role: null, states: [], name: null, ms: 0 } }, t);

export const TOKEN = "session-secret";

const open: Open[] = [];

/** Closes every fake add-on made so far, and the client connected to it. */
export async function closeAll(): Promise<void> {
  for (const item of open.splice(0)) close(item);
}

/** Closes one fake add-on: `item` is its server, its sockets and its client. */
function close(item: Open): void {
  item.client?.close();
  for (const socket of item.sockets) socket.destroy();
  item.server.close();
}

/**
 * A fake add-on, which reads the token before anything else.
 * @param onConnect runs once the token has arrived
 * @param onKey answers each later line the client sends
 */
export async function fake(onConnect: FakeOnConnect, onKey?: FakeOnKey): Promise<Fake> {
  const state = { server: createServer(), sockets: [] as Socket[] };
  const auths: string[] = [];
  open.push(state);
  state.server.on("connection", (socket) => {
    state.sockets.push(socket);
    serve(socket, { auths, onConnect, onKey });
  });
  await new Promise<void>((resolve) => state.server.listen(0, "127.0.0.1", resolve));
  const port = (state.server.address() as WithPort).port;
  return { port, auths, client: async () => state.sockets[0] as Socket };
}

/** Takes the token from a new `socket`, and then hands each line on, as `handlers` say. */
function serve(socket: Socket, handlers: FakeHandlers): void {
  let isAuthed = false;
  onLine(socket, (text) => {
    if (isAuthed) handlers.onKey?.(socket, JSON.parse(text));
    else {
      isAuthed = true;
      welcome(socket, text, handlers);
    }
  });
  socket.on("error", () => undefined);
}

/** Calls `take` with each whole line `socket` receives. */
function onLine(socket: Socket, take: TakeLine): void {
  let buffer = "";
  socket.on("data", (chunk) => {
    const lines = (buffer + chunk.toString()).split("\n");
    buffer = lines.pop() ?? "";
    for (const text of lines) take(text);
  });
}

/**
 * The token has arrived.
 * @param socket the client's connection
 * @param auth the line that carried it
 * @param handlers what the fake was told to do
 */
function welcome(socket: Socket, auth: string, handlers: FakeHandlers): void {
  handlers.auths.push(auth);
  handlers.onConnect(socket);
}

/** A client of `fakeServer`, with short timeouts unless `extra` says otherwise. It is closed with the fake. */
export async function connect(fakeServer: Fake, extra = {}): Promise<SpeechStreamClient> {
  const client = await SpeechStreamClient.connect({ port: fakeServer.port, token: TOKEN, heartbeatTimeoutMs: 400, stepTimeoutMs: 1500, ...extra });
  const entry = open.at(-1);
  if (entry) entry.client = client;
  return client;
}

/** Answers a key with a gesture, an utterance for each of `phrases`, and an idle. */
export const answer = (...phrases: string[]) => (socket: Socket, { key, id }: WithKeyId) => {
  socket.write(line("gesture", { key, isModifier: false, commandId: id }, 100));
  for (const [index, phrase] of phrases.entries()) socket.write(speech(phrase, 150 + index * 5));
  socket.write(line("idle", { after: made.seq, commandId: id, settleMs: 150 }, 300));
};
