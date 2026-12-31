/** What the PowerShell helper (`helper.ps1`) does for the drive: a key through `SendInput`, and NVDA's process and main thread. */
export interface Helper {
  /** Press and release the key called `name` with `SendInput`: the route guidepup's keys take, without a person at the keyboard. */
  sendKey(name: string): Promise<void>;
  nvdaPid(): Promise<number>;
  /** Suspend NVDA's main thread, and say what Windows reports for it: `confirmed` only when its wait reason is `Suspended`. */
  suspendMain(): Promise<{ threadId: number; confirmed: boolean; waitReason: string; }>;
  resumeMain(): Promise<void>;
  killNvda(): Promise<void>;
  /** Start NVDA again with its own command line, which replaces the running one. */
  restartNvda(): Promise<void>;
}

export interface Reply {
  id: number;
  ok: boolean;
  error?: string;
  [field: string]: unknown;
}

export type Pending = { resolve: (reply: Reply) => void; reject: (error: Error) => void; };
