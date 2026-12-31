import type { ChildProcess } from "child_process";

export interface EdgeSession {
  child: ChildProcess;
  port: number;
  profile: string;
  /** `document.readyState` of the page's own frame. */
  readyState(): Promise<string>;
  /** The worker's focus reset, over CDP. */
  resetFocus(): Promise<unknown>;
  close(): Promise<void>;
}

export type OpenEdgeOptions = { port?: number; scratch: string; sourceProfile?: string; };

export type PageTargetResult = { webSocketDebuggerUrl: string; };

export type Target = { type: string; webSocketDebuggerUrl: string; };

export type Reply = { id?: number; result?: { result?: { value?: unknown; }; exceptionDetails?: unknown; }; };
