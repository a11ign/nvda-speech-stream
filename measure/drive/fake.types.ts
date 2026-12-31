/** What a suspended NVDA looks like from outside: `dead` sends nothing (the thread holds Python's lock), `idle-only` still sends `idle`. */
export type Suspension = "none" | "dead" | "idle-only";

export interface AddonState {
  suspension: Suspension;
  accepting: boolean;
  /** What each key is answered with. */
  utterances: string[];
}

export interface SuspendPlan {
  /** What `suspendMain` does to the add-on. */
  suspendAs: Suspension;
  /** Whether Windows reports the thread as suspended. */
  confirm: boolean;
}

export interface Message {
  type: "auth" | "key";
  key: string;
  id: number;
  settleMs?: number;
}

export type WithPort = { port: number; };
