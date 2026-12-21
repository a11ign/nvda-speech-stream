A11-800: the architecture review `docs/architecture-review.md`: eight angles (what we have, what owning it allows, the evidence, the cost, what would prove it wrong), four options compared, one recommendation with its first step, its stop point and the case against it. With it: a boundary prototype and its call-order tests (`measure/architecture/boundary.ts`), a throwaway buffer-probe add-on and the Windows workflow that runs it (`measure/architecture/buffer_probe/`, `.github/workflows/architecture-prototype.yml`), the call inventory, the source-versus-speech check, the twenty rated misses, and Python tests of all of it. No fleet box, pin, worker or real add-on change.

Acceptance:
```bash
set -euo pipefail
pnpm install --frozen-lockfile
pnpm run typecheck
pnpm run lint
# The boundary: six scenarios make the worker's calls in order, and three faulty adapters fail the comparison.
pnpm test
python3 -m unittest discover -s addon -p 'test_*.py'
# The buffer comparison, the probe's pure parts, the call inventory, the twenty misses and the document's structure.
python3 -I -m unittest discover -s measure -p 'test_*.py' -v
# The call inventory is recomputed from the worker's source at the recorded commit, when the worker is on this host.
W=/home/agent/repos/screenreader-worker
if [ -d "$W/.git" ] && git -C "$W" cat-file -e "$(python3 -I -c 'import json;print(json.load(open("measure/results/architecture_calls.json"))["sha"])')^{commit}" 2>/dev/null; then
  SHA=$(python3 -I -c 'import json;print(json.load(open("measure/results/architecture_calls.json"))["sha"])')
  OUT=$(mktemp)
  python3 -I measure/architecture/inventory.py --repo "$W" --ref "$SHA" --write "$OUT" > /dev/null
  diff "$OUT" measure/results/architecture_calls.json
fi
# The source-versus-speech counts are recomputed from A11-794's saved streams, when they are on this host.
B=/home/agent/.local/state/atomaut/tickets/A11-794/evidence/logs794
if [ -d "$B" ]; then
  OUT=$(mktemp)
  python3 -I measure/architecture/source_check.py "$B/a11y-worker-16/final/a11-794-stream.jsonl" "$B/a11y-worker-14/final/a11-794-stream.jsonl" --write "$OUT" > /dev/null
  python3 -I -c 'import json,sys;a=json.load(open(sys.argv[1]));b=json.load(open(sys.argv[2]))["sourceVersusSpeech"];assert a==b,(a,b)' "$OUT" measure/results/architecture_buffer.json
fi
# Nothing private is committed.
! git grep -n -E '192\.168\.|\.ts\.net|100\.[0-9]+\.[0-9]+\.[0-9]+' -- . ':!pnpm-lock.yaml' ':!.acceptance'
```
