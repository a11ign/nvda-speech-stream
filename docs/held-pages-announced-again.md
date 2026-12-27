# Do our NVDA and guidepup draw `announced` alike on 18114, with the longer bound? (A11-1041)

A11-1035 (`held-pages-announced.md`) answered `differs` on 18114 only, where all 8 of guidepup's values were activation
time-outs. A11-1038 (screenreader-worker) gave a held activation a longer bound. This compares that one page again.

## Design, committed before the first job

This part is not edited after the first job. The design file is
`measure/results/held_pages_announced_again_design.json`, laid out by `measure/held_pages/announced_draws.py`.

- **Release: 0.30.28, exactly,** on trial core `bc6c8d5aa1926a003b0aae10c6ef3d568b2d0ec9`. **Our NVDA:** the build of run
  51856297007. **Bodies:** A11-1035's, which differ only in `screenReaderBackend`. **Page:** 18114, served as A11-1035's
  design had it, with held timers.
- **Boxes:** `a11y-worker-8` to `14` and `16`. `15` did not answer `fleet:status` before the deploy. Never 2 to 5.
- **Layout: 8 pairs.** A pair is one capture by each reader on one box, back to back. One pair a box. Each reader goes
  first in 4 pairs. One job a capture, all submitted in the design's order.
- **A second try:** as in A11-1035. A capture that failed, was void or gave no `announced` gets one, on the same box, the
  same for both readers. A timed-out activation with a recorded empty string is a value and gets none. A box that fails for
  a reason that is not the page's is put back, and its unfinished pair moves to a free box of 8 to 16 that has not had one, if the time allows.
- **Time:** 60 minutes with box time. No early stop on the result.
- **The rule is A11-1035's, unchanged** (its wording speaks of five pages; here there is one, so the pooled test is that
  page's own permutation test): `same draw` when the pooled p is above 0.05 and no page's Fisher p is below 0.01, otherwise
  `differs`. An empty string is a value. The second reading takes timed-out activations out and does not change the answer.
  A page with fewer than 6 values from either reader is `too few`.
- **Also reported, outside the rule:** the number of guidepup captures with `route ERROR route timed out`. Any one of them
  means A11-1038's longer bound did not hold.
