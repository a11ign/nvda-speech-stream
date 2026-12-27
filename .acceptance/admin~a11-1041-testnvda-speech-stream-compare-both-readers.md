# A11-1041: do our NVDA and guidepup draw `announced` alike on 18114, with the longer bound?

`docs/held-pages-announced-again.md` holds the design, committed before the first job, and the result: `same draw`.
`measure/held_pages/announced_draws.py` takes the run's ticket, release, trial core and pages; its defaults stay A11-1035's.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_held_pages*.py'
python3 -I -c 'import subprocess, datetime; t = int(subprocess.check_output(["git", "log", "--format=%ct", "-1", "--", "measure/results/held_pages_announced_again_design.json"])); assert t < datetime.datetime(2026, 12, 27, 7, 53, 34, tzinfo=datetime.timezone.utc).timestamp()'
python3 -I -c 'import json, sys; sys.path.insert(0, "measure/held_pages"); import announced_draws as a; d = json.load(open("measure/results/held_pages_announced_again_design.json")); r = json.load(open("measure/results/held_pages_announced_again.json")); old = json.load(open("measure/results/held_pages_announced_design.json")); assert d["rule"] == old["rule"] == a.RULE and d["body"] == old["body"] and d["worker"] == "0.30.28"; assert len(d["pairs"]) == 8 and len({p["box"] for p in d["pairs"]}) == 8 and sorted(p["first"] for p in d["pairs"]) == ["guidepup"] * 4 + ["own"] * 4; m, s = a.reading(r["captures"], ports=(18114,)), a.reading(r["captures"], without_timeouts=True, ports=(18114,)); same = lambda x: json.loads(json.dumps(x)); assert same(m) == r["reading"] and same(s) == r["withoutTimeouts"] and a.answer_line(m, s) == r["answer"] == "`same draw`"; assert m["pooled"]["p"] == 1.0 and m["pages"][18114]["selfDisagreement"]["guidepup"] == {"differ": 15, "of": 28}; assert len(r["captures"]) == 16 and not any(c["cause"] == "timeout" for c in r["captures"])'
git diff --exit-code 43602a8 -- measure/results/held_pages_announced.json measure/results/held_pages_announced_design.json docs/held-pages-announced.md
```
