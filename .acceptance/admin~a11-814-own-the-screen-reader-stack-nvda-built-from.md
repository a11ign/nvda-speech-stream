# A11-814, step 1 of 13: the offline evidence

Adds `measure/lost_speech.py` and `measure/attribution.py`, their tests, their results and `docs/offline-evidence.md`. No box, no
change to the add-on or the client.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_*.py'
python3 -I - <<'PY'
import json
lost = json.load(open("measure/results/lost_speech.json"))
assert lost["captures"] == 19 and lost["captures_without_log"] == 0
assert lost["aligned_lists"] == {"spoken_steps": 5129, "visible_losses": 0, "upper_bound": 254}
assert lost["close_pair_steps"]["total"] == 50
rows = json.load(open("measure/results/attribution.json"))["by_kind"].values()
total = lambda name: sum(row.get(name, 0) for row in rows)
assert (total("steps"), total("ends_at_marker_first_settled"), total("ends_at_marker_by_trigger")) == (5915, 248, 4853)
assert total("steps_whose_set_changes") == 9
PY
```
