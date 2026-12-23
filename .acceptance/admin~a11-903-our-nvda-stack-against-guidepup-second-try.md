# A11-903, step 1 of 4: the add-on says which mode NVDA is in

`scriptDone`, `pong` and `buffer` gain `mode` (`browse`, `focus` or `null`), read from the focused document's `passThrough` on
NVDA's main thread, never from the mode sound. NVDA plays that sound only when the mode differs from the last one it reported, so it
was silent on the page A11-814's comparison failed on. The worker reads the field in step 2.

The unit tests run here. The real NVDA and Edge check is `test/built-nvda-smoke.mjs`, run by the `build-nvda` check on the pull request.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
npx rstest run client
node --check test/built-nvda-smoke.mjs
```
