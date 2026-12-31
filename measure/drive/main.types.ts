import type { SpeechStreamClient } from "../../client/client.ts";
import type { JsonlLog } from "./log.ts";
import type { RunEnvironment } from "./run.types.ts";

export interface Run {
  client: SpeechStreamClient;
  env: RunEnvironment;
  log: JsonlLog;
  helperPort: number;
}

/** One of the drive's modes. */
export type ModeRunner = (run: Run, page: string) => Promise<void>;
