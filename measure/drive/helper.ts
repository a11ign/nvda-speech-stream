import { connect, type Socket } from "node:net";
import { StringDecoder } from "node:string_decoder";

/** What the PowerShell helper (`helper.ps1`) does for the drive: a key through `SendInput`, and NVDA's process and main thread. */
export interface Helper {
  /** Press and release a key with `SendInput`: the route guidepup's keys take, without a person at the keyboard. */
  sendKey(name: string): Promise<void>;
  nvdaPid(): Promise<number>;
  /** Suspend NVDA's main thread, and say what Windows reports for it: `confirmed` only when its wait reason is `Suspended`. */
  suspendMain(): Promise<{ threadId: number; confirmed: boolean; waitReason: string }>;
  resumeMain(): Promise<void>;
  killNvda(): Promise<void>;
  /** Start NVDA again with its own command line, which replaces the running one. */
  restartNvda(): Promise<void>;
}

interface Reply {
  id: number;
  ok: boolean;
  error?: string;
  [field: string]: unknown;
}

/** Talks to the helper over a loopback socket, one JSON line each way. */
export class TcpHelper implements Helper {
  private nextId = 0;
  private readonly pending = new Map<number, { resolve: (reply: Reply) => void; reject: (error: Error) => void }>();

  private readonly socket: Socket;

  private constructor(socket: Socket) {
    this.socket = socket;
    const decoder = new StringDecoder("utf8");
    let buffer = "";
    socket.on("data", (chunk: Buffer) => {
      const lines = (buffer + decoder.write(chunk)).split("\n");
      buffer = lines.pop() ?? "";
      for (const text of lines.filter(Boolean)) {
        const reply = JSON.parse(text) as Reply;
        const waiting = this.pending.get(reply.id);
        this.pending.delete(reply.id);
        if (!waiting) continue;
        if (reply.ok) waiting.resolve(reply);
        else waiting.reject(new Error(`helper: ${reply.error ?? "failed"}`));
      }
    });
    socket.on("close", () => {
      for (const waiting of this.pending.values()) waiting.reject(new Error("helper: the connection closed"));
      this.pending.clear();
    });
    socket.on("error", () => undefined);
  }

  static async connect(port: number): Promise<TcpHelper> {
    const socket = connect({ host: "127.0.0.1", port });
    await new Promise<void>((resolve, reject) => socket.once("connect", resolve).once("error", reject));
    return new TcpHelper(socket);
  }

  private call(command: string, args: Record<string, unknown> = {}, timeoutMs = 20_000): Promise<Reply> {
    const id = ++this.nextId;
    return new Promise<Reply>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error(`helper: no answer to ${command} in ${timeoutMs} ms`)), timeoutMs);
      this.pending.set(id, { resolve: (r) => (clearTimeout(timer), resolve(r)), reject: (e) => (clearTimeout(timer), reject(e)) });
      this.socket.write(`${JSON.stringify({ id, cmd: command, ...args })}\n`);
    });
  }

  async sendKey(name: string): Promise<void> {
    await this.call("sendKey", { key: name });
  }

  async nvdaPid(): Promise<number> {
    return (await this.call("nvdaPid")).pid as number;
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
