# A11-986 step 1 of 2: held pages on their own clock, not yet judged

`docs/held-pages-own-clock.md` holds the design, committed before the first job, and what happened: our NVDA failed twice
on 18164, so no page was judged. `measure/repeat_comparison.py` now gives a capture the state void when its `timersHeld`
mark says so, `judge.py` lists such captures, and `measure/held_pages/own_clock.py` is the run's script (not yet run on
real captures).

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_held_pages*.py'
python3 -I -m unittest discover -s measure -p 'test_repeat_comparison.py'
python3 -I -c 'import json; r = json.load(open("measure/results/held_pages_own_clock_first_pairs.json")); assert r["outcome"] == "not judged" and not r["judged"]; assert [(c["page"], c["backend"]) for c in r["failedCaptures"]] == [("18164", "own")] * 2; p = {x["page"]: x for x in r["firstPairs"]}; assert p["18107"]["transcriptsEqual"] and p["18170"]["transcriptsEqual"] and not p["18164"]["compared"]; assert len(r["smoke"]["0.30.20"]) == 8 and all(c["status"] == "done" and not c["void"] for c in r["smoke"]["0.30.20"])'
python3 -I -c 'import subprocess, datetime; t = int(subprocess.check_output(["git", "log", "--diff-filter=A", "--format=%ct", "-1", "--", "measure/results/held_pages_own_clock_design.json"])); assert t < datetime.datetime(2026, 12, 26, 4, 46, 17, tzinfo=datetime.timezone.utc).timestamp()'
```
