import type { Server, Socket } from "node:net";

import type { SpeechStreamClient } from "./client.ts";

export interface Fake {
  port: number;
  /** The first line of each connection. */
  auths: string[];
  client(): Promise<Socket>;
}

export type Open = { server: Server; sockets: Socket[]; client?: SpeechStreamClient; };

export type FakeOnConnect = (socket: Socket) => void;

export type FakeOnKey = (socket: Socket, message: { key: string; id: number; }) => void;

export type WithPort = { port: number; };

export type WithKeyId = { key: string; id: number; };

export type FakeHandlers = { auths: string[]; onConnect: FakeOnConnect; onKey: FakeOnKey | undefined; };

export type TakeLine = (text: string) => void;
