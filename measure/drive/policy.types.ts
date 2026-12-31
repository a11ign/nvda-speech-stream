/**
 * How a step ends. `idle`: at the add-on's `idle` after `settleMs` of quiet; `named` marks a key the table does not know: the results
 * list it. `page`: when the page says it has loaded, then `idle` after `settleMs`.
 */
export type Policy =
  | { kind: "idle"; settleMs: number; named: boolean; }
  | { kind: "page"; settleMs: number; };
