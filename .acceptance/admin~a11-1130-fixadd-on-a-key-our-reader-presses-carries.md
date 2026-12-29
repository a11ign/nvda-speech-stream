# A11-1130: a key the add-on presses carries its physical key

NVDA makes a key named by text, and each modifier `send` adds to it, with scan code 0, so the page reads an empty
`KeyboardEvent.code`. The add-on now gives them the scan code Windows has for the layout in use. NVDA's own `send` still
runs. The tests use NVDA's own `keyboardHandler.py` and `vkCodes.py`; real Windows and Edge are `test/physical-keys.mjs`,
which `build-nvda` runs.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_nvda_names.py'
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_physical_keys.py'
pnpm exec rstest run test/heard-from-page.test.ts
pnpm run typecheck
pnpm run lint
```
