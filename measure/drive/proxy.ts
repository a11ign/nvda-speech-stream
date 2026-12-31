import { connect, createServer, type Server, type Socket } from "node:net";

import type { StartTarget, Target, WithPort } from "./proxy.types.ts";

/**
 * A TCP proxy between the client and the add-on, for the two socket faults: `cut` closes every connection, `stall` keeps them open
 * and passes nothing. A connection made after `heal` passes data again.
 */
export class FaultProxy {
  private readonly server: Server;
  private readonly pairs = new Set<[Socket, Socket]>();
  private stalled = false;
  private cutting = false;

  private readonly target: Target;

  private constructor(target: Target) {
    this.target = target;
    this.server = createServer((client) => this.accept(client));
  }

  static async start(target: StartTarget, listenPort = 0): Promise<FaultProxy> {
    const proxy = new FaultProxy({ host: target.host ?? "127.0.0.1", port: target.port });
    await new Promise<void>((resolve) => proxy.server.listen(listenPort, "127.0.0.1", resolve));
    return proxy;
  }

  get port(): number {
    return (this.server.address() as WithPort).port;
  }

  private accept(client: Socket): void {
    if (this.cutting) {
      client.destroy();
      return;
    }
    this.pairWith(client, connect(this.target));
  }

  private pairWith(client: Socket, upstream: Socket): void {
    const pair: [Socket, Socket] = [client, upstream];
    this.pairs.add(pair);
    this.forward(client, upstream);
    this.forward(upstream, client);
    const drop = () => {
      this.pairs.delete(pair);
      destroyBoth(pair);
    };
    client.on("error", drop).on("close", drop);
    upstream.on("error", drop).on("close", drop);
  }

  private forward(from: Socket, to: Socket): void {
    from.on("data", (chunk) => {
      if (!this.stalled) to.write(chunk);
    });
  }

  async close(): Promise<void> {
    this.cut();
    await new Promise<void>((resolve) => this.server.close(() => resolve()));
  }

  /** Close every open connection, and refuse new ones until `heal`. */
  cut(): void {
    this.cutting = true;
    this.destroyAll();
  }

  /** Keep every connection open and stop passing data in both directions. */
  stall(): void {
    this.stalled = true;
  }

  /** New connections pass data again. A stalled connection stays dead: the client must connect again. */
  heal(): void {
    this.cutting = false;
    this.stalled = false;
    this.destroyAll();
  }

  private destroyAll(): void {
    for (const pair of this.pairs) destroyBoth(pair);
  }
}

function destroyBoth([client, upstream]: [Socket, Socket]): void {
  client.destroy();
  upstream.destroy();
}
