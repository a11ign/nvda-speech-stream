# A11-814, step 8 of 13, first pass: speech as queued, and the comparison's script

The one-box smoke of the timed comparison found that guidepup records speech after NVDA's symbol processing ("U dot S.") and our
worker records what NVDA was asked to say ("U.S."). The add-on's `speech` event now carries `strings`, the sequence as queued.
`measure/timed_comparison.py` totals the comparison's capture time and compares its lists, for the next pass to run.

The add-on changed, so our NVDA has to be rebuilt: `build-nvda` runs on this pull request, on Windows.

Acceptance:

```bash
pnpm test
pnpm run typecheck
pnpm run lint
python3 -m unittest discover -s addon -p 'test_*.py'
python3 -I -m unittest discover -s measure -p 'test_*.py'
```
