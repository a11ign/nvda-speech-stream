# A11-964 step 1: record NVDA's buffer around the read-through

The add-on counts and times every change to a virtual buffer, says on each speech event where the cursor is and what changed
since the last one, sends `bufferChange`, and (setting `bufferSnapshot`) puts the buffer's text and control fields on the speech
that starts a read-through. The add-on's tests run it against stand-ins for NVDA; the client's tests read the shared fixture,
which now holds a `bufferChange`.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
pnpm exec rstest run client/client.test.ts
pnpm run typecheck
```
