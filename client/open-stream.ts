import { connect as netConnect, type Socket } from "node:net";
import { StringDecoder } from "node:string_decoder";

import type { ConnectOptions, HelloDone, HelloLines, HelloSource, OpenedStream, Outcome, WithEventExtra } from "./client.types.ts";
import { SpeechStreamError } from "./errors.ts";
import { LineSplitter, parseEvent } from "./protocol.ts";
import type { EventOf } from "./protocol.types.ts";

const DEFAULTS = { host: "127.0.0.1", port: 6850, connectTimeoutMs: 5000, heartbeatTimeoutMs: 3000, stepTimeoutMs: 10_000 };

/**
 * Connects, sends the token and waits for the add-on's `hello`. `given` holds the token, and whatever differs from the defaults. The splitter and
 * decoder that read the hello are handed on to read the rest: a partial line after it is not lost.
 */
export async function openStream(given: ConnectOptions): Promise<OpenedStream> {
  const options = { ...DEFAULTS, ...given };
  const socket = netConnect({ host: options.host, port: options.port });
  const source = { socket, splitter: new LineSplitter(), decoder: new StringDecoder("utf8") };
  const { event, extra } = await awaitHello(source, options);
  return { stream: { ...source, hello: event }, extra, options };
}

/** The hello read from `source`, and the lines that came with it, within the time `options` gives a connect. */
function awaitHello(source: HelloSource, options: Required<ConnectOptions>): Promise<WithEventExtra> {
  return new Promise<WithEventExtra>((resolve, reject) => {
    const timer = setTimeout(() => done({ error: new SpeechStreamError(`no hello from ${options.host}:${options.port} in ${options.connectTimeoutMs} ms`) }), options.connectTimeoutMs);
    const done = helloSettler(source.socket, timer, { resolve, reject });
    listenForHello(source, options.token, done);
  });
}

/**
 * A function that ends the wait for the hello. A `socket` that gave none is destroyed.
 * @param socket the connection being opened
 * @param timer the connect timeout, cleared at the end
 * @param outcome told how the wait ended
 */
function helloSettler(socket: Socket, timer: NodeJS.Timeout, outcome: Outcome<WithEventExtra>): HelloDone {
  return ({ error, value }) => {
    clearTimeout(timer);
    socket.removeAllListeners();
    if (error || !value) {
      socket.destroy();
      outcome.reject(error);
    } else outcome.resolve(value);
  };
}

/**
 * Sends `token` once the socket is connected, and calls `done` with the first line or with why there is none.
 * @param source what to read from
 * @param source.socket the connection
 * @param source.splitter cuts what it sends into lines
 * @param source.decoder turns its bytes into text
 * @param token the session's token
 * @param done ends the wait
 */
function listenForHello({ socket, splitter, decoder }: HelloSource, token: string, done: HelloDone): void {
  socket.on("connect", () => socket.write(`${JSON.stringify({ type: "auth", token })}\n`));
  socket.on("error", (error) => done({ error: new SpeechStreamError(`cannot connect: ${error.message}`) }));
  socket.on("close", () => done({ error: new SpeechStreamError("closed before hello") }));
  socket.on("data", (chunk: Buffer) => readHello(splitter.push(decoder.write(chunk)), done));
}

/** Calls `done` once `lines` holds a first line. The lines after it go with the hello. */
function readHello(lines: string[], done: HelloDone): void {
  const [first, ...extra] = lines;
  if (first !== undefined) finishHello({ first, extra }, done);
}

/**
 * Calls `done` with the hello, or with why the first line is not one.
 * @param lines the first line, and the ones after it that go with the hello
 * @param done ends the wait
 */
function finishHello(lines: HelloLines, done: HelloDone): void {
  try {
    done({ value: { event: asHello(lines.first), extra: lines.extra } });
  } catch (error) {
    done({ error: error as Error });
  }
}

/** Parses `line`, which has to be the hello. */
function asHello(line: string): EventOf<"hello"> {
  const event = parseEvent(line);
  if (event.type === "error" && event.where === "auth") throw new SpeechStreamError(`refused: ${event.message}`);
  if (event.type !== "hello") throw new SpeechStreamError(`the first line is ${event.type}, not hello`);
  return event;
}
