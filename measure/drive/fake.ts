import { createServer, type Server, type Socket } from "node:net";
import type { Helper } from "./helper.ts";

/** What a suspended NVDA looks like from outside: `dead` sends nothing (the thread holds Python's lock), `idle-only` still sends `idle`. */
export type Suspension = "none" | "dead" | "idle-only";

interface Message {
  type: "auth" | "key";
  key: string;
  id: number;
  settleMs?: number;
}

/**
 * A stand-in for the add-on, for the drive's tests: it answers each key with a gesture, the scripted utterances and an idle, sends
 * heartbeats, and can be killed, restarted and suspended by `FakeHelper`. Its events are what `docs/protocol.md` lists, nothing more.
 */
export class FakeAddon {
  readonly server: Server;
  readonly sockets = new Set<Socket>();
  suspension: Suspension = "none";
  accepting = true;
  utterances: string[] = ["first", "second"];
  settleSeen: (number | undefined)[] = [];
  keysSeen: string[] = [];
  private seq = 0;
  private readonly timer: NodeJS.Timeout;

  constructor() {
    this.server = createServer((socket) => this.accept(socket));
    this.timer = setInterval(() => {
      if (this.suspension !== "dead") for (const socket of this.sockets) socket.write(this.line("heartbeat"));
    }, 60);
  }

  async listen(): Promise<number> {
    await new Promise<void>((resolve) => this.server.listen(0, "127.0.0.1", resolve));
    return (this.server.address() as { port: number }).port;
  }

  line(type: string, fields: Record<string, unknown> = {}): string {
    return `${JSON.stringify({ v: 2, seq: ++this.seq, t: performance.now(), type, ...fields })}\n`;
  }

  private accept(socket: Socket): void {
    if (!this.accepting) {
      socket.destroy();
      return;
    }
    this.sockets.add(socket);
    socket.on("error", () => undefined).on("close", () => this.sockets.delete(socket));
    let buffer = "";
    socket.on("data", (chunk) => {
      const lines = (buffer + chunk.toString()).split("\n");
      buffer = lines.pop() ?? "";
      for (const text of lines.filter(Boolean)) this.onMessage(socket, JSON.parse(text) as Message);
    });
  }

  /** The add-on reads the token before anything else; the fake takes any. */
  private onMessage(socket: Socket, message: Message): void {
    if (message.type !== "auth") this.onKey(socket, message);
    else if (this.suspension !== "dead") socket.write(this.line("hello", { nvda: "fake", wallClock: 1, commands: true, settleMs: 150 }));
  }

  private onKey(socket: Socket, message: Message): void {
    this.keysSeen.push(message.key);
    this.settleSeen.push(message.settleMs);
    if (this.suspension === "dead") return;
    socket.write(this.line("gesture", { key: message.key, isModifier: false, commandId: message.id }));
    const after = this.seq;
    setTimeout(() => {
      if (this.suspension === "dead" || socket.destroyed) return;
      if (this.suspension === "none") for (const text of this.utterances) socket.write(this.line("speech", { raw: `['${text}']`, strings: [text], text, commands: [], priority: "NORMAL", trigger: { kind: "key", key: message.key, commandId: message.id }, source: { how: "focus", role: null, states: [], name: null, ms: 0 } }));
      socket.write(this.line("idle", { after, commandId: message.id, settleMs: message.settleMs ?? 150 }));
    }, 40);
  }

  dropClients(): void {
    for (const socket of [...this.sockets]) socket.destroy();
  }

  async close(): Promise<void> {
    clearInterval(this.timer);
    this.dropClients();
    await new Promise<void>((resolve) => this.server.close(() => resolve()));
  }
}

/** The helper's calls against `FakeAddon`, and a record of them. */
export class FakeHelper implements Helper {
  calls: string[] = [];
  /** What `suspendMain` does to the add-on. */
  suspendAs: Suspension = "dead";
  confirm = true;

  private readonly addon: FakeAddon;

  constructor(addon: FakeAddon) {
    this.addon = addon;
  }

  async sendKey(name: string): Promise<void> {
    this.calls.push(`sendKey ${name}`);
  }

  async nvdaPid(): Promise<number> {
    return 1234;
  }

  async suspendMain() {
    this.calls.push("suspend");
    this.addon.suspension = this.suspendAs;
    return { threadId: 7, confirmed: this.confirm, waitReason: this.confirm ? "Suspended" : "Executive" };
  }

  async resumeMain(): Promise<void> {
    this.calls.push("resume");
    this.addon.suspension = "none";
  }

  async killNvda(): Promise<void> {
    this.calls.push("kill");
    this.addon.accepting = false;
    this.addon.dropClients();
  }

  async restartNvda(): Promise<void> {
    this.calls.push("restart");
    this.addon.dropClients();
    this.addon.accepting = true;
  }
}
