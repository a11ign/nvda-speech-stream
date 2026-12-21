Step 2 of 3 of A11-794: the NVDA add-on (`addon/`, a global plugin that streams every speech sequence as JSON lines over a loopback socket, with `gesture`, `speech`, `cancel`, `settled`, `idle` and `audioDone` events, a trigger and a source object on each utterance) and the Node client (`client/`: `connect`, `press`, `perform`, `phraseLog`, `waitUntilIdle`, `close`). `docs/protocol.md` describes the messages and `test/fixtures/session.jsonl` is the one fixture both sides test against. Nothing is installed on a box in this step, and nothing is published: the package is `private`.

The Windows smoke workflow (`.github/workflows/windows-smoke.yml`) is on the plan's Paths (`.github/workflows/`). Its `permissions:` block is `contents: read` only, the least a checkout needs; it runs on `pull_request`, uses no secret, and is not part of `gate`.

Acceptance:
```bash
set -euo pipefail
pnpm install --frozen-lockfile
pnpm exec dependabot-config --check
pnpm run typecheck
pnpm run lint
# The client's tests, including the interop test that runs the add-on's own Python core against the client.
pnpm test
# The add-on's tests, as ci.yml's python job runs them. No NVDA, no Windows.
python3 -m unittest discover -s addon -p 'test_*.py' -v
# Every name the add-on uses from NVDA exists in NVDA's source at release-2026.1.1 (needs the network).
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_nvda_names.py' -v
# The protocol document names every event type the code sends.
for type in hello gesture speech cancel settled idle audioDone dropped heartbeat error; do grep -q "\`$type\`" docs/protocol.md; done
# Nothing private is committed.
! git grep -n -E '192\.168\.|\.ts\.net|100\.[0-9]+\.[0-9]+\.[0-9]+' -- . ':!pnpm-lock.yaml' ':!.acceptance'
```
