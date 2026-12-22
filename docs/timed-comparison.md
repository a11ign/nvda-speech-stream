# The timed comparison (A11-814, step 8 of 13)

**Not run yet, and there is no verdict.** The one-box smoke that goes before it found a defect in how the worker reads our NVDA's
speech, so the 28 captures were not submitted: with it, every list would differ for a reason that is ours and already known.

## The smoke (2026-12-22)

One page (18117) captured once with each backend on one box, one after the other, on worker 0.27.0 and our NVDA of run 51092998004.

| backend | capture time |
|---|---|
| guidepup 0.41.1 | 457 s |
| ours | 213 s |

Ours took 53% less on that page. One pair on one box is not the comparison, and the figure does not decide anything.

## What it found

Our lists held what NVDA was **asked** to say and guidepup's what NVDA **queued**: `GENDER + SEXUALITY` against `GENDER plus SEXUALITY`,
`U.S.` against `U dot S.`, `Search…` against `Search...`. guidepup is sent NVDA Remote's speech, which is taken at
`pre_speechQueued`, after `speech.speak` has rewritten each string for the symbol level and speech dictionaries (`speech/speech.py`
and `_remoteClient/session.py` at `release-2026.3.2`). The worker read the add-on's `raw`, taken before that. The add-on's `speech`
event now carries `strings`, as queued, and the worker reads it.

With symbols and punctuation set aside, the two captures' lists agreed apart from a sign-up popup that one page load had and the other did
not. That is a one-off reading of one page, not the comparison's list check.

## What the next run needs

1. A build of our NVDA with this add-on (`build-nvda` on the pull request that added `strings`), pinned in `control:ansible/files/own-nvda.json`.
2. A worker release that reads `strings`.
3. Then, per box, one-page jobs in order: `fleet capture submit` refuses `--cases` with `--trial`, so a page's two backends cannot be one
   group. Queue guidepup then ours for each page on one box, and ours then guidepup on the other. Seven pages; 18501 was not served.
4. `python3 -I measure/timed_comparison.py --jobs DIR --pages 7 --boxes 2 --out measure/results/timed_comparison.json --detail FILE` over the fetched jobs,
   the smoke's left out.

The smoke's boxes were put back on the manifest and our NVDA removed from them; a guidepup capture on one of them then finished.
