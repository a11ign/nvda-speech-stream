# A11-1296, step 1 of 3: the add-on keeps every buffer, names one it leaves out, and records the order of events

With `treeRecording` only: 512 buffers of a document are kept rather than 64, a state whose buffer a bound left out says which
bound, and the stream holds `rawKey` and `read` events and a `mode` on the events of the order, announced by
`hello.eventOrder` (`docs/protocol.md`). The tests use stand-in NVDA modules; a real NVDA and a real Edge are `build-nvda`'s
smoke.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_nvda_names.py'
pnpm exec rstest run client test
pnpm run typecheck
pnpm run lint
```
