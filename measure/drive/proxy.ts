import { createServer, connect, type Server, type Socket } from "node:net";

/**
 * A TCP proxy between the client and the add-on, for the two socket faults: `cut` closes every connection, `stall` keeps them open
 * and passes nothing. A connection made after `heal` passes data again.
 */
export class FaultProxy {
  private readonly server: Server;
  private readonly pairs = new Set<[Socket, Socket]>();
  private stalled = false;
  private cutting = false;

  private readonly target: { host: string; port: number };

  private constructor(target: { host: string; port: number }) {
    this.target = target;
    this.server = createServer((client) => this.accept(client));
  }

  static async start(target: { host?: string; port: number }, listenPort = 0): Promise<FaultProxy> {
    const proxy = new FaultProxy({ host: target.host ?? "127.0.0.1", port: target.port });
    await new Promise<void>((resolve) => proxy.server.listen(listenPort, "127.0.0.1", resolve));
    return proxy;
  }

  get port(): number {
    return (this.server.address() as { port: number }).port;
  }

  private accept(client: Socket): void {
    if (this.cutting) {
      client.destroy();
      return;
    }
    const upstream = connect(this.target);
    const pair: [Socket, Socket] = [client, upstream];
    this.pairs.add(pair);
    const forward = (from: Socket, to: Socket) =>
      from.on("data", (chunk) => {
        if (!this.stalled) to.write(chunk);
      });
    forward(client, upstream);
    forward(upstream, client);
    const drop = () => {
      this.pairs.delete(pair);
      client.destroy();
      upstream.destroy();
    };
    client.on("error", drop).on("close", drop);
    upstream.on("error", drop).on("close", drop);
  }

  /** Close every open connection, and refuse new ones until `heal`. */
  cut(): void {
    this.cutting = true;
    for (const [client, upstream] of [...this.pairs]) {
      client.destroy();
      upstream.destroy();
    }
  }

  /** Keep every connection open and stop passing data in both directions. */
  stall(): void {
    this.stalled = true;
  }

  /** New connections pass data again. A stalled connection stays dead: the client must connect again. */
  heal(): void {
    this.cutting = false;
    this.stalled = false;
    for (const [client, upstream] of [...this.pairs]) {
      client.destroy();
      upstream.destroy();
    }
  }

  async close(): Promise<void> {
    this.cut();
    await new Promise<void>((resolve) => this.server.close(() => resolve()));
  }
}
