# A11-1035: do our NVDA and guidepup draw `announced` alike after a link is pressed?

`docs/held-pages-announced.md` holds the design, committed before the first job, and the result: `differs` on 18114, and
`same draw` without the timed-out activations (too few then on 18114). `measure/held_pages/announced_draws.py` lays out the
design and judges the captures.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_held_pages*.py'
python3 -I -c 'import subprocess, datetime; t = int(subprocess.check_output(["git", "log", "--diff-filter=A", "--format=%ct", "-1", "--", "measure/results/held_pages_announced_design.json"])); assert t < datetime.datetime(2026, 12, 27, 4, 15, 2, tzinfo=datetime.timezone.utc).timestamp()'
python3 -I -c 'import json, sys; sys.path.insert(0, "measure/held_pages"); import announced_draws as a; r = json.load(open("measure/results/held_pages_announced.json")); m, s = a.reading(r["captures"]), a.reading(r["captures"], without_timeouts=True); same = lambda x: json.loads(json.dumps(x)); assert same(m) == r["reading"] and same(s) == r["withoutTimeouts"] and a.answer_line(m, s) == r["answer"]; assert (m["answer"], m["named"], s["answer"], s["tooFew"]) == ("differs", [18114], "same draw", [18114]); assert round(m["pooled"]["p"], 4) == 0.0085 and round(m["pages"][18114]["p"], 4) == 0.0014; assert len(r["captures"]) == 80 and all(c["value"] is not None for c in r["captures"])'
```
