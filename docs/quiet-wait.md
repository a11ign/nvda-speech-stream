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

**Of the eight pages that failed in A11-966, four of the old differences went (18107, 18142, 18155, 18170) and four came back (18102, 18104, 18153, 18164).** "Went" is about the old difference only: 18107 and 18170 still do not match. Over the twelve pages the verdict is **no match**, decided by the number of values only ours gave (81, p 0.0047). Our way took **49.0% less time** than guidepup over the twelve, above the 40% aim (A11-966, over the same twelve: 51.2%). 18170 alone was under it (38.9%).

Three of the guards still match (18106, 18144, 18171). 18167 did not on its first captures (one field, share 0.43) and did on its second.

Eight of the twelve pages were picked because they failed, so none of this answers the switch question. "Went" at four or eight captures a side is weak evidence: a value that ours gave once in eight can easily be absent from the next four. 18142 had already matched once in A11-966 with no fix.

### Each of the eight

Counts are captures that held a value, ours and guidepup, in A11-966 and now. A page "came back" if any of its old values fails again in the same field for the same reason. The rows name the main ones.

| page | result | the old difference | then: ours, guidepup | now: ours, guidepup |
|---|---|---|---|---|
| 18102 | came back, still no match | focus after the jump: a "Skip to main content" line only ours gave | 1 of 8, 0 of 8 | 2 of 8, 0 of 8 |
| 18102 | | a list value, and a transcript line, only ours gave | 2 of 8, 0 of 8 | 1 of 8, 0 of 8 |
| 18102 | | a transcript line only guidepup gave | 0 of 8, 1 or 2 of 8 | 0 of 8, 1 of 8 |
| 18104 | came back, still no match | **the dialog's label, now the same as guidepup's** (below) | 0 of 8, 8 of 8 | 8 of 8, 8 of 8 |
| 18104 | | first heading after the jump: the "Front page carousel" heading | 5 of 8, 0 of 8 | 3 of 8, 0 of 8 |
| 18104 | | a "blank" line only guidepup gave, which A11-966 put down to guidepup varying | 0 of 8, 2 of 8 | 0 of 8, 1 of 8 |
| 18142 | went, match | one transcript line only ours gave | 2 of 8, 0 of 8 | 0 of 4, 0 of 4 |
| 18155 | went, match | transcript lines one side gave once | at most 1 of 8 | 0 of 4, 0 of 4 |
| 18170 | went, still no match | carousel buttons and landmarks only ours listed | up to 2 of 4, 0 of 4 | up to 1 of 8, 1 of 8 |
| 18107 | went, still no match | guidepup's transcript lines that ours mostly lacked (one is still in 2 of 12 of ours and 8 of 12 of guidepup's) | ours 0 to 3 of 12, guidepup 5 to 9 | ours 2 to 6 of 12, guidepup 4 to 8 |
| 18153 | came back, still no match | "Carousel Page" buttons in the lists and focus order, only ours | 1 of 6, 0 of 6 | 2 of 12, 0 of 12 |
| 18153 | | transcript lines only ours gave (the list heading only ours gave is gone: 5 of 6, then 0 of 12) | up to 5 of 6, 0 of 6 | up to 2 of 12, up to 1 of 12 |
| 18164 | came back, still no match | what the jump announced: the full sentence the page types out, only ours | 1 of 6, 0 of 6 | 3 of 12, 0 of 12 |

The half-typed words ours also announced on 18164 in A11-966 did not appear again (0 of 12).

`measure/results/quiet_wait.json` has every value's counts under `differences`.

### What the wait costs

| page | mean wait | ended quiet | ended at the ceiling | rests before presses | saved here | saved in A11-966 |
|---|---|---|---|---|---|---|
| 18102 | 6.01 s | 8 | 0 | none | 53.4% | 55.4% |
| 18104 | 6.01 s | 8 | 0 | 8, 2.39 s | 49.7% | 51.7% |
| 18142 | 6.01 s | 4 | 0 | none | 53.3% | 55.2% |
| 18155 | 6.00 s | 4 | 0 | 4, 1.22 s | 51.7% | 52.7% |
| 18170 | 12.01 s | 0 | 8 | 3, 0.81 s | 38.9% | 43.9% |
| 18107 | 12.01 s | 0 | 12 | none | 51.2% | 56.2% |
| 18153 | 11.17 s | 5 | 7 | 12, 3.55 s | 51.4% | 55.0% |
| 18164 | 11.82 s | 1 | 11 | none | 52.9% | 56.4% |
| 18106 (guard) | 6.01 s | 4 | 0 | none | 47.4% | 49.5% |
| 18144 (guard) | 6.01 s | 4 | 0 | none | 46.4% | 45.2% |
| 18167 (guard) | 6.01 s | 8 | 0 | none | 41.7% | 39.5% |
| 18171 (guard) | 6.01 s | 4 | 0 | none | 51.0% | 52.6% |

The wait and rests are over all our counted captures of the page; the saving is over the pairs of the first captures. Over these twelve pages A11-966 saved 51.2% and this run 49.0%, so the wait did not cost the aim. No rest ended without being read.

Three captures of ours (two of 18164, one of them the failed one, and one of 18107) waited the full 12 s with **no browse buffer to watch** (`"buffer": "none"`, no changes counted). The wait covered nothing there. This report does not show why there was no buffer.

### What the recordings show

One recording of each of the eight with our NVDA's buffer changes on. "Changes" is the wait's own count; "in the read" is the number of updates while the 50 lines were read.

| page | the wait ended | changes in the wait | updates in the read |
|---|---|---|---|
| 18102 | quiet, 6.0 s | 0 | 0 |
| 18104 | quiet, 6.0 s | 0 | 1 |
| 18142 | quiet, 6.0 s | 0 | 0 |
| 18155 | quiet, 6.0 s | 0 | 1 |
| 18170 | ceiling, 12.0 s | 3 | 8 |
| 18107 | ceiling, 12.0 s | 4 | 2 |
| 18153 | ceiling, 12.0 s | 2 | 2 |
| 18164 | quiet, 11.7 s | 27 | 0 |

### What scrolls 18104

It is our own jump: NVDA scrolls the page to where a browse-mode jump lands. So this is the case the ticket names as NVDA's own doing at our speed. What follows is that the scroll stays for as long as we jump, and what can be changed is how soon the next key is sent. Enter on the Search button opens the dialog: in both recordings it opens about 100 ms after Enter. In the recording with no rest (`ownPressAtOnce`), Shift+F was sent 216 ms and Enter 107 ms before the dialog, and the page scrolled to the top 110 ms before it, so just before Enter. The dialog was then labelled "scroll". An earlier scroll, 933 ms before, went to y 174.

With the rest before the press the same scrolls still happen (1165 ms and 413 ms before the dialog), but Enter is sent about 312 ms after the last one, and the dialog is labelled "timer" as guidepup's is. The page still scrolls; the scroll is no longer close enough to Enter to be taken for what opened the dialog. In the judged captures ours gave guidepup's label 8 of 8 times.

### What a wait cannot cover

- **A page that never stops.** 18107 (a phrase that changes about every 2.5 s), 18153 ("Back to top" and a carousel) and 18170 (a carousel that turns about every 4 s) change during the wait and again during the read. 18164 types a sentence out letter by letter: in its recording the changes stopped about 7 s after the refresh, but in the captures the wait ended at the ceiling in 11 of 12 (two of those with no buffer).
- **A change our own reading sets off.** The one seen is 18104's scroll above, and the rest handles it. In the recordings 18104 and 18155 each had one text change during the read (a space inserted) after a wait that had ended quiet; whether our reading caused it is not known.

### 18146's extra "content info"

18146 was not captured. The same kind of extra was seen once: in **one of our twelve captures of 18164** the first item of the graphics list was the footer links, prefixed "content info landmark," which guidepup's graphics list never held. (In the links list both give that prefix every time.) It is left as it is.

### Captures, versions and boxes

- **Captures.** 108 first and 68 second captures, and 9 recordings. One failed: ours on 18164 (`fj-20261225T202923Z-0eba1c`, "the structure is empty"). It had its one second try (`fj-20261225T213239Z-2823c3`), which counted, so no place is empty. They ran from 19:16Z to 21:35Z, inside the 2.5 h stop. No void captures, no NVDA restarts, no page that never finished loading. Every capture started a fresh NVDA. Nine of ours heard an unasked English phrase before their first command (18104, 18102, 18153, 18167, 18170).
- **Versions.** `@a11ign/screenreader-worker` 0.30.14 (worker code `76e0203ca79440b9`), capture protocol 55, guidepup 0.41.1, Node v24.20.0, Edge 156.0.4314.42. Our NVDA: the compared build from run 51824972782 (commit `4649a092`), the recording build from run 51822856618 (commit `83d28a60`); hashes in `measure/results/quiet_wait_builds.json`, checked here and on the control plane. The pages' `served` hashes are the design's.
- **Job IDs.** Label `A11-969`: recordings 9 jobs, `fj-20261225T191557Z-3b7cde` to `fj-20261225T191611Z-0f9dbc`; first 108 jobs, `fj-20261225T191613Z-0b9a84` to `fj-20261225T193143Z-3d9ed6`; second 69 jobs, `fj-20261225T202807Z-38db61` to `fj-20261225T213239Z-2823c3`.
- **Boxes.** 6 to 14 and 16; 2 to 5 stayed off. Put back after the captures: main's worker deployed (code `e0750baae1d7c498`, capture protocol 52), our NVDA removed, the drift record re-taken at 21:44:35Z. `fleet:status` read every one of the ten ready on that code with no trial. Then one guidepup smoke capture of 18106 on each: `fj-20261225T214527Z-3c57f0`, `214528Z-1aec75`, `214528Z-39fd65`, `214529Z-187ca5`, `214529Z-34f858`, `214530Z-133b84`, `214530Z-3c0e6b`, `214531Z-1b05a2`, `214532Z-02cecd`, `214532Z-2c9fad` (boxes in number order). All ten finished on that code, protocol 52, guidepup 0.41.1, with 51 lines read each.

**For the Owner:** nothing is switched by this. guidepup stays the default until a person says so.
