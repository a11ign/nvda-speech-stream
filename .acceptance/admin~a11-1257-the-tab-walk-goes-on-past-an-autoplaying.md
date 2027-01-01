# A11-1257: look at the focus again once a hung app answers

A check or a repair made while the app in front is hung sees only a window, its own or Windows' stand-in (class `Ghost`),
and no watchdog recovery follows when it answers. The add-on now remembers that, and once the window in front answers it
makes the same check of the focus once more.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_nvda_names.py'
pnpm exec rstest run client test
pnpm run typecheck
pnpm run lint
```
