# Held pages: do our NVDA and guidepup agree on a moving page that stands still? (A11-974)

## Fixed before the first capture

This part, down to "The result", was committed before any capture of this run and is not edited by what follows it.
The pages, their `served` hashes, their boxes and the request body are in `measure/results/held_pages_design.json`.

**A held page answers whether the two readers agree, not what a visitor hears.**

### The question

A11-969's verdict (no match) rests on 81 values only ours gave, 79 of them on four pages that move by script. The two
readers look at those pages at different moments. Here the page's script timers are held (`frozenPage.holdTimers`,
screenreader-worker 0.30.17), in the browser and for both backends alike, so the moment should no longer matter.

### The captures

- **18164, 18107, 18153 and 18170, 6 captures of each backend; 18106 and 18142 as guards, 4 of each.** 64 captures, one a
  job, alternating, each page on one box. Which backend goes first takes turns over the pages. 18164 is submitted and read
  first.
- **Versions.** `@a11ign/screenreader-worker` 0.30.17 on trial for both backends, guidepup 0.41.1, our NVDA of run
  51856297007 (`measure/results/page_races_build.json`).
- **Page hashes** are A11-969's, checked before and after. A page whose hash changed is not judged.
- **A capture counts as held only by its `timersHeld` mark**, never by its request. After the first capture on each box its
  mark must show something parked, and ours a `documentFocus`; otherwise what is queued is cancelled on every box.
- **Before the other boxes**, the released worker is smoked on one box (pages 18100 and 18114), as screenreader-worker's
  `CLAUDE.md` asks.

### The rule

`docs/twenty-pages.md`, unchanged, through `together.compare` with 6 pages in place of 20: one page's rule, the second
capture of a failing page, the three figures over all pages, void and failed captures. The second captures of a failing page
belong to the rule, but only when they can end inside the hour; probably none can, and the report then says that "no
difference came back" was not tested.

**One hour of captures**, from the first capture's start to the last one's end. Nothing is started that cannot end within
it: it is cancelled and its place named. The counts are not cut because a result looks settled.

### What each outcome means

| outcome | it means |
|---|---|
| **match** | The two stacks read alike. What is left on moving pages is the moment of looking, which guidepup does not repeat either: two of its own captures of 18107 gave the same transcript in 3% of pairs. |
| **no match** | Each difference is named with its times and NVDA's own events. It is a real difference of ours, hidden until now by the movement, **unless** the mark shows an unprompted change of text before it was read. Then the page was not still, and that difference is not explained. |
| **open** | A place is empty because the hour ended or a second try failed, or a capture carries no `timersHeld` mark. The rule itself calls an empty place no match; the report prints that, says so if the empty place alone caused it, and gives the figures over what was captured. |

One page's no match is often chance at these counts. The three figures over all six decide.

### Also reported

- For each page, how often two captures of guidepup gave the same transcript (the whole of it, line by line), two of ours,
  and one of each, **held** (this run) and **not held** (A11-969's counted captures, both sets).
- The split of the 81 values only ours gave by page, rebuilt from A11-969's first set.
- What the hold parked on each page, and every unprompted change.
- 18164 first: the Owner's second look (2026-12-25, chosen after seeing the data, so it guides and decides nothing) found
  22 values only ours gave there, 9.0 by chance.
