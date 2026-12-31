import { createServer, type Server, type Socket } from "node:net";

import type { AddonState, Message, WithPort } from "./fake.types.ts";

/**
 * A stand-in for the add-on, for the drive's tests: it answers each key with a gesture, the scripted utterances and an idle, sends
 * heartbeats, and can be killed, restarted and suspended by `FakeHelper`. Its events are what `docs/protocol.md` lists, nothing more.
 */
export class FakeAddon {
  readonly server: Server;
  readonly sockets = new Set<Socket>();
  /** What a test or `FakeHelper` changes to make the add-on behave another way. */
  readonly state: AddonState = { suspension: "none", accepting: true, utterances: ["first", "second"] };
  readonly settleSeen: (number | undefined)[] = [];
  readonly keysSeen: string[] = [];
  private seq = 0;
  private readonly timer: NodeJS.Timeout;

  constructor() {
    this.server = createServer((socket) => this.accept(socket));
    this.timer = setInterval(() => {
      if (this.state.suspension !== "dead") for (const socket of this.sockets) socket.write(this.line("heartbeat"));
    }, 60);
  }

  async listen(): Promise<number> {
    await new Promise<void>((resolve) => this.server.listen(0, "127.0.0.1", resolve));
    return (this.server.address() as WithPort).port;
  }

  line(type: string, fields: Record<string, unknown> = {}): string {
    return `${JSON.stringify({ v: 2, seq: ++this.seq, t: performance.now(), type, ...fields })}\n`;
  }

  private accept(socket: Socket): void {
    if (!this.state.accepting) {
      socket.destroy();
      return;
    }
    this.sockets.add(socket);
    socket.on("error", () => undefined).on("close", () => this.sockets.delete(socket));
    this.readMessages(socket);
  }

  private readMessages(socket: Socket): void {
    let buffer = "";
    socket.on("data", (chunk) => {
      const lines = (buffer + chunk.toString()).split("\n");
      buffer = lines.pop() ?? "";
      for (const text of lines) if (text) this.onMessage(socket, JSON.parse(text) as Message);
    });
  }

  /** The add-on reads the token, the first `message` on a `socket`, before anything else; the fake takes any. */
  private onMessage(socket: Socket, message: Message): void {
    if (message.type !== "auth") this.onKey(socket, message);
    else if (this.state.suspension !== "dead") socket.write(this.line("hello", { nvda: "fake", wallClock: 1, commands: true, settleMs: 150 }));
  }

  private onKey(socket: Socket, message: Message): void {
    this.keysSeen.push(message.key);
    this.settleSeen.push(message.settleMs);
    if (this.state.suspension === "dead") return;
    socket.write(this.line("gesture", { key: message.key, isModifier: false, commandId: message.id }));
    const after = this.seq;
    setTimeout(() => {
      if (this.state.suspension === "dead" || socket.destroyed) return;
      if (this.state.suspension === "none") for (const text of this.state.utterances) socket.write(this.line("speech", { raw: `['${text}']`, strings: [text], text, commands: [], priority: "NORMAL", trigger: { kind: "key", key: message.key, commandId: message.id }, source: { how: "focus", role: null, states: [], name: null, ms: 0 } }));
      socket.write(this.line("idle", { after, commandId: message.id, settleMs: message.settleMs ?? 150 }));
    }, 40);
  }

  async close(): Promise<void> {
    clearInterval(this.timer);
    this.dropClients();
    await new Promise<void>((resolve) => this.server.close(() => resolve()));
  }

  dropClients(): void {
    for (const socket of this.sockets) socket.destroy();
  }
}
