Step 2 of 2 of A11-799: one hold of two boxes (A11-794's lease, install, restore and read-back method) and the report. `docs/client-drive-report.md` answers a (does an emulated key cancel speech), b (late utterances per key on three pages not used to choose the policy) and c (live faults, counted), conditions 2 and 3 of the spike report, what was not run, and what listen-only would cost beside a full switch. `measure/drive_compare.py hold` writes `measure/results/drive_{lists,cancel,late,faults}.json` from the hold's records; `measure/drive_totals.py` recomputes the totals the report quotes. Two drive fixes found in the hold (a step that never goes quiet no longer ends its part; `--parts` for replay and pause). No pin, worker code, `control` file or capture evidence changes, and nothing here decides to switch.

Acceptance:
```bash
set -euo pipefail
pnpm install --frozen-lockfile
pnpm run typecheck
pnpm run lint
pnpm test
python3 -m unittest discover -s addon -p 'test_*.py'
python3 -I -m unittest discover -s measure -p 'test_*.py' -v
# Every total the report quotes is recomputed from measure/results/drive_*.json and appears in the report.
tr -d ',' < docs/client-drive-report.md > "${TMPDIR:-/tmp}/client-drive-report.nocommas"
python3 -I measure/drive_totals.py | while IFS= read -r line; do value="${line##*: }"; grep -q -F -w -- "$value" "${TMPDIR:-/tmp}/client-drive-report.nocommas" || { echo "not in the report: $line"; exit 1; }; done
# The figures the three answers rest on.
python3 -I measure/drive_totals.py > "${TMPDIR:-/tmp}/drive-totals.txt"
grep -qx 'cancel client cancelled: 60' "${TMPDIR:-/tmp}/drive-totals.txt"
grep -qx 'cancel sendinput cancelled: 60' "${TMPDIR:-/tmp}/drive-totals.txt"
grep -qx 'cancel none cancelled: 0' "${TMPDIR:-/tmp}/drive-totals.txt"
grep -qx 'late utterances on keys other than tab: 0' "${TMPDIR:-/tmp}/drive-totals.txt"
grep -qx 'fault suspend-after-utterance checked_cut_off: 2' "${TMPDIR:-/tmp}/drive-totals.txt"
# Where the hold's own evidence is kept (this ticket's folder), the result files are recomputed from it and must be the committed ones.
E=/home/agent/.local/state/atomaut/tickets/A11-799/evidence
if [ -d "$E/results" ] && [ -d "$E/logs" ]; then
  OUT=$(mktemp -d)
  python3 -I measure/drive_compare.py hold --results "$E/results" --logs "$E/logs" --plans "$E/plans" --jobs /home/agent/.local/state/atomaut/tickets/A11-794/evidence/fetched --out "$OUT"
  for f in drive_lists drive_cancel drive_late drive_faults; do diff "$OUT/$f.json" "measure/results/$f.json"; done
fi
# Step 1's baseline is still what A11-794's evidence gives.
python3 -I - <<'PY'
import json
b = json.load(open("measure/results/drive_baseline.json"))
rows = {(box, c["page"]): c["read_through"] for box, v in b["boxes"].items() for c in v["captures"]}
assert rows[("16", "18117")] == {"matched": 317, "of": 317}, rows
assert rows[("14", "18182")] == {"matched": 278, "of": 278}, rows
PY
# The spike report points to the new one.
grep -c 'docs/client-drive-report.md' docs/spike-report.md | grep -qx 2
# Nothing private is committed.
! git grep -n -E '192\.168\.|\.ts\.net|100\.[0-9]+\.[0-9]+\.[0-9]+' -- . ':!pnpm-lock.yaml' ':!.acceptance'
```
