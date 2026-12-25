# Our NVDA waits for a quiet buffer: the pages that failed, captured again (A11-969)

## Fixed before the first capture

This part, down to "The result", was committed before any capture of this run and is not edited by what follows it.
The pages, their `served` hashes, their boxes and the recordings are in `measure/results/quiet_wait_design.json`.

### What is compared

Ours now waits before its first reading key until NVDA's buffer has not changed for 6 s, or 12 s have passed, and before a
press waits for a scroll to end (at most 1 s). The two numbers are from `measure/results/quiet_wait_choice.json`.

- **Pages: 12.** The eight A11-966 put down to (a) or (b) and that this ticket names (18102, 18104, 18142, 18155, 18170,
  18107, 18153, 18164), and four that matched, as guards (18106, 18144, 18167, 18171). No other page.
- **Versions.** `@a11ign/screenreader-worker` 0.30.14 on trial for both backends. Ours is step 1's compared build (run
  51824972782). guidepup is captured again, not reused: the worker is new.
- **Body.** A11-966's: `steps: 50`, `reuseScreenReader: false`, `probeForms: false`, `probeFocus`, `probeNavigation`,
  `probeFocusContext` and `probeFocusReveal` true, `frozenPage: {}`.
- **Boxes** 6 to 14 and 16, all shown `ready` by `fleet:status`. 2 to 5 stay off, 15 did not answer.
- **Page hashes.** Each page's `served` hash in the shared server's `serve.json` is the design file's, checked before and
  after. A page whose hash changed is not judged.

### The rule

A11-966's, unchanged: `docs/twenty-pages.md`, under "One page", "A page that fails is captured again, once" and "Void and
failed captures". 4 captures of each backend a page, 6 for 18107, 18153 and 18164, one capture a job, alternating, each
page on one box. 108 captures.

`measure/quiet_wait/judge.py` calls `together.compare` with `pages=12` and changes nothing else. The figures for all pages
together are over these 12 only. Eight of them were picked because they failed, so they do not answer whether to switch.

### Whether a difference went

For each of the eight, over the fields A11-966 put down to (a) or (b) (`measure/twenty_pages/causes.json`), and the values
that decided them in either of its sets:

- **came back:** one of those fields fails again, first or second set, for the same reason with the same value on the same
  side (for "more different than guidepup from itself", the same field for that reason);
- **not shown:** the page was not judged or has an empty place, or its first captures fail in another way and there was no
  second set;
- **went:** otherwise.

"Went" at 4 a side is weak: a value seen once in 4 before can be missed by chance. The old and new counts are printed side
by side. 18142 had already matched once, on its second captures, with no fix.

### The recordings, which are never compared

Nine captures of ours with the recording build (run 51822856618), on boxes 6 and 7: 18104 with `ownPressAtOnce: true` first,
then each of the eight once as the comparison runs it. 18104 counts as scrolled by the jump if its last scroll before the
dialog starts after `shift+f` was sent and before Enter was. If it starts after Enter, the report says so with the times and
the comparison runs anyway. The label's rule is not changed.

For each page: how the wait ended, whether the buffer changed during the 50 lines, and whether it also changed in the wait.

### Stop rule

**2.5 hours**, from the first capture's start to the last one's end, recordings and second captures included. Nothing is
submitted that cannot end by then (7 minutes a capture for guidepup, 5 for ours). The counts are not cut short because a
result looks settled. If time runs out, second captures are dropped from the end of their order, never first ones, and named.

## The result

Not yet captured.
