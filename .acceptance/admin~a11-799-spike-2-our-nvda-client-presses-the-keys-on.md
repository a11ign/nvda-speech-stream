Step 1 of 2 of A11-799: no box. A key command may carry its own settle window (`settleMs`, add-on and client); `measure/drive/` holds the client drive (settle policy, page wait, replay, pause mode, cancel test, fault runner with its proxy and PowerShell helper); `measure/drive_compare.py` rebuilds a capture's lists from a saved stream and compares them with guidepup's. Run on A11-794's saved evidence it reproduces the read-through counts (204 of 204, 317 of 317, 278 of 278) and puts the 7 late Tab utterances at 250 ms on box B's page 18182. The result is `measure/results/drive_baseline.json`. No pin, worker code, `control` file or capture evidence changes.

Acceptance:
```bash
set -euo pipefail
pnpm install --frozen-lockfile
pnpm run typecheck
pnpm run lint
pnpm test
python3 -m unittest discover -s addon -p 'test_*.py'
python3 -I -m unittest discover -s measure -p 'test_*.py' -v
# The committed baseline holds the figures the plan names.
python3 -I - <<'PY'
import json
b = json.load(open("measure/results/drive_baseline.json"))
rows = {(box, c["page"]): c["read_through"] for box, v in b["boxes"].items() for c in v["captures"]}
assert rows[("16", "18135")] == {"matched": 204, "of": 204}, rows
assert rows[("16", "18117")] == {"matched": 317, "of": 317}, rows
assert rows[("14", "18182")] == {"matched": 278, "of": 278}, rows
assert b["boxes"]["14"]["late_utterances"]["18182"]["tab"] == 7
assert sum(n for v in b["boxes"].values() for page in v["late_utterances"].values() for key, n in page.items() if key == "tab") == 7
assert not any(v["late_outside_captures"] for v in b["boxes"].values())
PY
# On a host that kept A11-794's hold, the baseline is recomputed and must be the committed file.
E=/home/agent/.local/state/atomaut/tickets/A11-794/evidence
if [ -d "$E/logs794" ]; then
  OUT=$(mktemp -d)
  python3 -I measure/drive_compare.py baseline --logs "$E/logs794" --jobs "$E/fetched" --out "$OUT/drive_baseline.json"
  diff "$OUT/drive_baseline.json" measure/results/drive_baseline.json
fi
# Nothing private is committed.
! git grep -n -E '192\.168\.|\.ts\.net|100\.[0-9]+\.[0-9]+\.[0-9]+' -- . ':!pnpm-lock.yaml' ':!.acceptance'
```
