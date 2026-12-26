# A11-986: held pages on their own clock, judged

`docs/held-pages-own-clock.md` holds the design, committed before the first job, and the result: `match` by the committed
rule, the same with each capture left out. `measure/repeat_comparison.py` gives a capture the state void when its
`timersHeld` mark says so, `judge.py` lists such captures, and `measure/held_pages/own_clock.py` judges the run and counts
our reader's no-document and hidden-page captures against it.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_held_pages*.py'
python3 -I -m unittest discover -s measure -p 'test_repeat_comparison.py'
python3 -I -c 'import json; r = json.load(open("measure/results/held_pages_own_clock_first_pairs.json")); assert r["outcome"] == "not judged" and not r["judged"]; assert [(c["page"], c["backend"]) for c in r["failedCaptures"]] == [("18164", "own")] * 2; p = {x["page"]: x for x in r["firstPairs"]}; assert p["18107"]["transcriptsEqual"] and p["18170"]["transcriptsEqual"] and not p["18164"]["compared"]; assert len(r["smoke"]["0.30.20"]) == 8 and all(c["status"] == "done" and not c["void"] for c in r["smoke"]["0.30.20"])'
python3 -I -c 'import subprocess, datetime; t = int(subprocess.check_output(["git", "log", "--diff-filter=A", "--format=%ct", "-1", "--", "measure/results/held_pages_own_clock_design.json"])); assert t < datetime.datetime(2026, 12, 26, 4, 46, 17, tzinfo=datetime.timezone.utc).timestamp()'
python3 -I -c 'import json; r = json.load(open("measure/results/held_pages_own_clock.json")); assert r["outcome"] == r["verdict"] == "match"; assert len(r["captures"]) == len(r["leftOut"]) == 48 and not r["leftOutChanging"] and not r["emptyPlaces"] and not r["voidCaptures"] and not r["countedAgainstOurs"] and not r["failedCaptures"] and not r["withoutTheMark"]; assert not any(v["most"] for p in r["pages"].values() for v in p["oneSided"])'
```
