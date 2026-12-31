import { connect, type Socket } from "node:net";
import { StringDecoder } from "node:string_decoder";

import type { Helper, Pending, Reply } from "./tcp-helper.types.ts";

/** Talks to the helper over a loopback socket, one JSON line each way. */
export class TcpHelper implements Helper {
  private nextId = 0;
  private readonly pending = new Map<number, Pending>();

  private readonly socket: Socket;

  private constructor(socket: Socket) {
    this.socket = socket;
    this.readReplies();
    socket.on("close", () => this.failPending());
    socket.on("error", () => undefined);
  }

  private readReplies(): void {
    const decoder = new StringDecoder("utf8");
    let buffer = "";
    this.socket.on("data", (chunk: Buffer) => {
      const lines = (buffer + decoder.write(chunk)).split("\n");
      buffer = lines.pop() ?? "";
      for (const text of lines) if (text) this.settle(JSON.parse(text) as Reply);
    });
  }

  private settle(reply: Reply): void {
    const waiting = this.pending.get(reply.id);
    this.pending.delete(reply.id);
    if (!waiting) return;
    if (reply.ok) waiting.resolve(reply);
    else waiting.reject(new Error(`helper: ${reply.error ?? "failed"}`));
  }

  private failPending(): void {
    for (const waiting of this.pending.values()) waiting.reject(new Error("helper: the connection closed"));
    this.pending.clear();
  }

  static async connect(port: number): Promise<TcpHelper> {
    const socket = connect({ host: "127.0.0.1", port });
    await new Promise<void>((resolve, reject) => socket.once("connect", resolve).once("error", reject));
    return new TcpHelper(socket);
  }

  async sendKey(name: string): Promise<void> {
    await this.call("sendKey", { key: name });
  }

  private call(command: string, arguments_: Record<string, unknown> = {}, timeoutMs = 20_000): Promise<Reply> {
    const id = ++this.nextId;
    return new Promise<Reply>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error(`helper: no answer to ${command} in ${timeoutMs} ms`)), timeoutMs);
      this.pending.set(id, { resolve: (r) => (clearTimeout(timer), resolve(r)), reject: (error) => (clearTimeout(timer), reject(error)) });
      this.socket.write(`${JSON.stringify({ id, cmd: command, ...arguments_ })}\n`);
    });
  }

  async nvdaPid(): Promise<number> {
    const reply = await this.call("nvdaPid");
    return reply.pid as number;
  }

  async suspendMain() {
    const reply = await this.call("suspendMain");
    return { threadId: reply.threadId as number, confirmed: reply.confirmed === true, waitReason: String(reply.waitReason) };
  }

  async resumeMain(): Promise<void> {
    await this.call("resumeMain");
  }

  async killNvda(): Promise<void> {
    await this.call("killNvda");
  }

  async restartNvda(): Promise<void> {
    await this.call("restartNvda", {}, 60_000);
  }

  close(): void {
    this.socket.destroy();
  }
}
