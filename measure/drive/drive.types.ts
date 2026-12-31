import type { SuspendPlan } from "./fake.types.ts";

export type Open = { close(): Promise<void> | void; };

export type AllCancelledOf = (way: string) => boolean;

/** How a fault trial's fake is set up before the fault; left out means as the fakes start. */
export type Prepared = Partial<SuspendPlan> & { utterances?: string[]; };

export type EventFields = { t: number; [field: string]: unknown; };

export type TrialShape = { isCancelled: boolean; note?: string; };
