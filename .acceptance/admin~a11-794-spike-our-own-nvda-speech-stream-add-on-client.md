Step 3 of 3 of A11-794: the measurement and the report. `docs/spike-report.md` gives the utterance match (5,932 of 5,932 against NVDA's own log), the time per step, what the stream records beyond guidepup, a RESILIENCE section, and one recommendation (do not switch yet; what it would take). `measure/` holds the scripts that produced it (`compare.py`, `report.py`, `totals.py`, with Python tests) and `measure/results/`, which is derived counts and a few short examples only. The two boxes of the hold were restored and read back (quoted in the report).

Acceptance:
```bash
set -euo pipefail
pnpm install --frozen-lockfile
pnpm run typecheck
pnpm run lint
pnpm test
# The add-on's tests and the measurement scripts' tests, as ci.yml's python job runs them.
python3 -m unittest discover -s addon -p 'test_*.py'
python3 -I -m unittest discover -s measure -p 'test_*.py' -v
# The report's totals are recomputed from measure/results/ and each one appears in the report.
tr -d ',' < docs/spike-report.md > "${TMPDIR:-/tmp}/spike-report.nocommas"
python3 -I measure/totals.py | while IFS= read -r line; do value="${line##*: }"; grep -q -F -w -- "$value" "${TMPDIR:-/tmp}/spike-report.nocommas" || { echo "not in the report: $line"; exit 1; }; done
# The match is complete, and the bar is 99.9%.
python3 -I measure/totals.py | grep -E '^utterances (missing|extra): 0$' | wc -l | grep -qx 2
# Every page has a row, or is named missing.
for page in 18135 18103 18117 18118 18182 18174 18501 18181; do grep -q "^| \**$page" docs/spike-report.md; done
# The comparison script reproduces A11-790's own figure, and the results can be recomputed, on a host that kept the hold's files.
E=/home/agent/.local/state/atomaut/tickets/A11-794/evidence
if [ -d "$E/logs794" ]; then
  A790=/home/agent/.local/state/atomaut/tickets/A11-790/evidence
  python3 -I measure/compare.py readthrough --witness "$A790/witness" --logs "$A790/logs" | grep -qx '1585 of 1587 read-through utterances matched'
  OUT=$(mktemp -d)
  python3 -I measure/report.py --logs "$E/logs794" --jobs "$E/fetched" --gate "$E/gate793" --debug-only "$A790/witness" --out "$OUT"
  diff -r "$OUT" measure/results
fi
# Nothing private is committed.
! git grep -n -E '192\.168\.|\.ts\.net|100\.[0-9]+\.[0-9]+\.[0-9]+' -- . ':!pnpm-lock.yaml' ':!.acceptance'
```
