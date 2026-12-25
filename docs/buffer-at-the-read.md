# Did NVDA's buffer change after the read began? (A11-964, step 1)

**Yes, in all four captures, the two without "blank" included.** The worker's wait (step 2) is still **not built**: no change
came before the read, and the first came 3.25 to 3.95 s after the read's first `downArrow` ([below](#why-the-worker-does-not-wait)).

Four captures of our stack of 18182 as served on 2026-12-25 (`served` `8bef4cd8…`), worker 0.30.12 on trial, boxes 7 and 9, with the
add-on of commit `e364b98` (build-nvda run 51751867381), whose recording was on by default. The merged default is off.
Figures: `measure/results/buffer_at_the_read.json`. The buffers themselves are page text and are not committed.

"Changes" are NVDA's updates of the buffer, timed from the snapshot taken as the first `downArrow` of the read found it. A line's
number counts keys from `control+home`.

| job | box | kind | before the read | changes after it began (ms, buffer length, line, cursor) |
|---|---|---|---|---|
| `fj-20261225T082041Z-0859c2` | 7 | neither | none | 3945 ms, 6436 → 6441, line 31, cursor 457 |
| `fj-20261225T082042Z-2a0b9c` | 9 | neither | none | 3903 ms, 6436 → 6441, line 31, cursor 457 |
| `fj-20261225T082533Z-28f4a7` | 7 | "blank" | none | 3254 ms, → 6437, line 25, cursor 373; 4416 ms, → 6442, line 32, cursor 458 |
| `fj-20261225T082535Z-094184` | 9 | "blank" | none | 3537 ms, → 6437, line 25, cursor 373; 4410 ms, → 6442, line 32, cursor 458 |

The line is the first speech event that reported the change, so a change happened at or before that line.

**At the start all four hold the same buffer**: 6436 characters, the `data.census.gov Search` frame one character long at offsets 373
to 374, and no empty line. In the two "blank" captures the first change added one character while the cursor was at the frame (373),
and line 25 read "blank". In the other two the first change came when the cursor was already at 457, and no line did.

"Blank" came up in 2 of 4, beside 8 of 16 in the sixth comparison. Four captures say nothing about the rate, and the recording
itself takes time on NVDA's main thread, so it can move it.

## What the recording cost on NVDA's main thread

| what | when it runs | measured here |
|---|---|---|
| the snapshot | once a read, on its first `downArrow` | 62.6 to 76.9 ms |
| the cursor | each speech event in a ready buffer | usually about 0.1 ms; most 3.6 ms, over 2,558 reads |

The snapshot is over the plan's 20 ms, so the recording is off unless `settings.json` has `bufferRecording: true`. Off, none of
it runs. The worker writes that file and does not set it, so a capture records the buffer only with a build whose default is on.

## Why the worker does not wait

The planned wait was for the buffer to have been still for a short time, counted from its last change. In all four captures there
was no change before the read, so it would not have waited. The first change came 3.25 to 3.95 s after the read's first
`downArrow`: the buffer had been unchanged for all that time.

So step 2 is not built, `screenreader-worker` is unchanged, and no fixed wait replaces it. This is recorded in the
[ticket's Decisions](https://linear.app/a11ign/issue/A11-964/our-nvda-stack-starts-reading-only-when-nvdas-buffer-has-settled-then).

The same Decision asks the report of step 3, the seventh comparison, to say:

- which nodes of the page that first change is, from these four recordings;
- whether the repaired page still makes it;
- if the comparison does not match, whether the first difference comes before or after that moment.

The NVDA build step 3 compares (run 51221135139) is older than the recording, so its captures cannot answer the second point.
