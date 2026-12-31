export type Heard = { seq: number; };

export type Ends = (event: unknown) => void;

export type WaitForThere = (event: unknown) => boolean;

export type Hear = (event: Heard) => void;

export type WithAfterSeq = { afterSeq: number; };

export type WaitForThereShape = (event: Heard) => boolean;

export type IsThere = () => boolean;
