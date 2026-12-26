# A11-974 step 2 of 2: six held pages captured, and the report

`docs/held-pages.md` holds the design, committed before the first job, and the result. `measure/held_pages/judge.py`
judges the six pages by `docs/twenty-pages.md`'s rule and writes `measure/results/held_pages.json`. `changes.py` gives what
still changed after the hold on each side. `afterwards.py` decides nothing: it was written after the result was known.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_held_pages.py'
python3 -I -c 'import json; r = json.load(open("measure/results/held_pages.json")); p = r["pages"]; assert sorted(p) == ["18106", "18107", "18142", "18153", "18164", "18170"]; assert r["outcome"] == "match" and not r["emptyPlaces"] and len([c for c in r["captures"] if c["state"] == "counted"]) == 64; assert not any(x["held"]["withoutTheMark"] for x in p.values()); assert all(x["transcripts"][k] for x in p.values() for k in ("held", "notHeld")); assert r["onlyOursNotHeldFirstSet"]["total"] == 81 and p["18107"]["transcripts"]["held"]["oneOfEach"]["equal"] == 36'
python3 -I -c 'import json; a = json.load(open("measure/results/held_pages_afterwards.json")); w = a["without"]; assert a["decides"] == "nothing" and w["job"].endswith("336088") and w["together"]["onlyOwn"]["noMatch"] and w["together"]["onlyOwn"]["observed"] == 35; assert sum(x["values"] for x in a["onlyGuidepupByPage"].values()) == 54'
python3 -I -c 'import json; c = json.load(open("measure/results/held_pages_changes.json")); assert sorted(c) == ["18106", "18107", "18142", "18153", "18164", "18170"] and all(sorted(v) == ["guidepup", "own"] for v in c.values())'
python3 -I -c 'import subprocess, datetime; t = int(subprocess.check_output(["git", "log", "--diff-filter=A", "--format=%ct", "-1", "--", "measure/results/held_pages_design.json"])); assert t < datetime.datetime(2026, 12, 26, 1, 31, 19, tzinfo=datetime.timezone.utc).timestamp()'
```
