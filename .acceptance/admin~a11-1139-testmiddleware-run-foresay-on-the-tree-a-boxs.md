# A11-1139, step 1 of 2: the add-on saves the tree when asked

With the setting `treeRecording` (off by default), a speech event's `source` also holds `tree`, the focused buffer's state
before the key's script and at the speech, with each buffer's markup packed once, and on a focus event's or NVDA+Tab's speech
`focus`, what the browser answers of the focus object and its ancestors (`docs/protocol.md`). The tests use stand-in NVDA
modules; a real NVDA and a real Edge are `test/tree-record.mjs`, which `build-nvda` runs and keeps as the artifact
`tree-record`.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_nvda_names.py'
pnpm exec rstest run
pnpm run typecheck
pnpm run lint
```
