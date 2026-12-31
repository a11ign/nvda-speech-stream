export type Sink = (line: string) => void;

export type JsonlLogTarget = (line: string) => void;

export type Clock = () => number;
