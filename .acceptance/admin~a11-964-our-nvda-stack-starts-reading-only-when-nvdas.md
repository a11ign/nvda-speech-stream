# A11-964 step 1: record NVDA's buffer around the read-through

The add-on counts and times every change to a virtual buffer, says on each speech event where the cursor is and what changed
since the last one, sends `bufferChange`, and (all of it under the setting `bufferRecording`, off by default) puts the buffer's text and control fields on the speech
that starts a read-through. It also asks NVDA to take the focus again after its watchdog cancelled it. The add-on's tests run it against stand-ins for NVDA; the client's tests read the shared fixture,
which now holds a `bufferChange`.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
pnpm exec rstest run client/client.test.ts
pnpm run typecheck
```

Mutation:

```
# each broken by hand, one at a time, then the add-on's tests (test_[!n]*.py)
no call to NVDA's own _handleUpdate        -> FAILED (failures=3)
no once-per-read disarm of the snapshot    -> FAILED (failures=1)
no 20 ms coalescing                        -> FAILED (failures=1)
no restore of _handleUpdate in terminate   -> FAILED (failures=4)
no retake on a cancelled setFocusObject    -> FAILED (failures=2)
no once-only guard on the retake           -> FAILED (failures=1)
no look at the focus after a recovery      -> FAILED (failures=1)
buffer read with the recording off         -> FAILED (failures=1)
```
