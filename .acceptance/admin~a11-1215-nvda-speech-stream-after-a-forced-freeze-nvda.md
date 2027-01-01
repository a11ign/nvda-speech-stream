# A11-1215: repair the focus after every freeze, and see a focus cut off from a healthy document

A repair that found no focus object, or whose focus was cancelled, no longer stops the next one: the add-on makes at most
5 repairs for one foreground window since a focus was last taken. A check after a freeze waits for a queued `gainFocus`,
and takes the focus again where Windows' focus is held by a live document and NVDA's focus object by none.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_nvda_names.py'
pnpm exec rstest run client test
pnpm run typecheck
pnpm run lint
```
