# The seventh comparison: 18182 with its frame repaired (A11-964)

## Fixed before the first capture

This part was committed before any capture of this run, and is not edited by the results below it.

**Page.** 18182 alone, as the shared page server serves it on the agents host with `a11ign/announcement-emulator` at `9c234c5`
(A11-963): `served` `061fdc67b4a7a68812d6f7ff448a811af0b75e1ce46ad6af0aa2f1056585272c`. In a plain Chromium the
`data.census.gov Search` frame's script is 200 and its search field is in the accessibility tree. Both backends load it from
that one host.

**Counts.** 16 captures of each backend: 8 of each on each of boxes 7 and 9, one capture a job. Box 7 runs guidepup first and box 9
ours first, alternating. The boxes run side by side. One second try for each void or failed capture, as the rule says.

**The other three pages of the fifth comparison are not captured.** The ticket asks for them if the wait changed when the reading
starts. The wait is not built (`docs/buffer-at-the-read.md`).

**Versions.** `@a11ign/screenreader-worker` 0.30.12 on trial for both backends, guidepup 0.41.1, our NVDA of run 51221135139, as in the
sixth comparison, so that only the page is new.

**Body.** `reuseScreenReader: false`, `probeForms: false`, `probeFocus`, `probeNavigation`, `probeFocusContext` and
`probeFocusReveal` true, `frozenPage: {}`, `steps: 50`, `screenReaderBackend` `guidepup` or `own`.

**Pass rule: the sixth's, unchanged.** `measure/repeat_comparison.py`'s, run by `measure/page_again.py`, with the earlier runs of the
third and fourth comparisons and the fifth's result as `--before`. None of the three rule files is edited.

Those earlier runs read the broken page. The report therefore also counts the values ours gave that only an earlier run licensed
(guidepup never gave them in this run). If there are any, they are named beside the verdict and do not change it.

**Stop rule.** The 16 captures a side are not cut short by what they show.

**Beside the comparison, and no part of it.** The
[ticket's Decisions](https://linear.app/a11ign/issue/A11-964/our-nvda-stack-starts-reading-only-when-nvdas-buffer-has-settled-then)
ask whether the repaired page still makes the buffer change seen 3.25 to 3.95 s after the read began. Run 51221135139 records no
buffer, so after the 32 captures, two more of ours on each box use the build that does (commit `e364b98`, run 51751867381). They
are not judged, counted or pooled.
