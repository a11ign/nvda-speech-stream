// What both Windows smoke tests do once NVDA has been started: wait for the add-on to answer.
import { SpeechStreamClient } from "../client/index.ts";

/** The session token the smoke tests write into the add-on's `settings.json`. A test's own: it guards nothing. */
export const SMOKE_TOKEN = "smoke-test-token";

export async function connectWithRetries() {
  for (let attempt = 1; attempt <= 30; attempt++) {
    try {
      return await SpeechStreamClient.connect({ token: SMOKE_TOKEN, connectTimeoutMs: 3000 });
    } catch (error) {
      console.log(`connect attempt ${attempt}: ${error.message}`);
      await new Promise((resolve) => setTimeout(resolve, 2000));
    }
  }
  throw new Error("the add-on never answered on 127.0.0.1:6850");
}
