/** A replay plan: the keys guidepup pressed on one page, in parts. Written by `measure/drive_compare.py plans`, read here. Never committed. */
export interface ReplayPlan {
  page: string;
  parts: { name: string; keys: string[]; }[];
}

export type WithName = { name: string; };
