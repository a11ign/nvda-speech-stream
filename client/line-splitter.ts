/** Splits a byte stream into lines. A line may arrive in several chunks and several lines in one: both are read whole. */
export class LineSplitter {
  private rest = "";

  /** The lines that `chunk` completes. A blank line is kept: `parseEvent` refuses it, so malformed input is never skipped silently. */
  push(chunk: string): string[] {
    const parts = (this.rest + chunk).split("\n");
    this.rest = parts.pop() ?? "";
    return parts;
  }
}
