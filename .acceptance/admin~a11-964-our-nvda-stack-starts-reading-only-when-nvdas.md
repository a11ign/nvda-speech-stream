# A11-964 step 2: the worker's wait is not built

`docs/buffer-at-the-read.md` no longer says the wait is needed. It says why it is not built, as the ticket's Decisions record,
and what step 3's report owes. No code changes. The block reads step 1's committed figures and checks what the reason rests on:
four captures, none with a change before the read, and every first change between 3.25 and 3.95 s after it began.

Acceptance:

```bash
node -e '
const { captures } = JSON.parse(require("fs").readFileSync("measure/results/buffer_at_the_read.json"));
const first = captures.map((c) => c.changesInTheFirst50Lines[0].msAfterSnapshot);
const quiet = captures.every((c) => c.snapshot.changesBefore === 0);
if (captures.length !== 4 || !quiet || Math.min(...first) < 3250 || Math.max(...first) > 3950) process.exit(1);
console.log("first changes (ms):", first.join(", "));
'
```
