# A11-1033: eight pages again, our NVDA on worker 0.30.25 against guidepup's kept captures

`docs/held-pages-eight.md` holds the design, committed before the first job, and the result: `open` by the unchanged rule of
`measure/held_pages/own_clock.py`, with `no match` over the words read. A11-1012#1 does not pass, A11-1012#2 passes,
A11-1013#1 does not pass as written. `measure/held_pages/eight_pages.py` writes the design, joins the two readers' jobs
for the judge, and writes the per-page answers.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_held_pages*.py'
python3 -I -c 'import subprocess, datetime; t = int(subprocess.check_output(["git", "log", "--diff-filter=A", "--format=%ct", "-1", "--", "measure/results/held_pages_eight_design.json"])); assert t < datetime.datetime(2026, 12, 27, 3, 0, 51, tzinfo=datetime.timezone.utc).timestamp()'
python3 -I -c 'import json; a = json.load(open("measure/results/held_pages_eight_answers.json")); assert [a[k]["passes"] for k in ("A11-1012#1", "A11-1012#2", "A11-1013#1")] == [False, True, False]; assert len(a["pages"]) == 8 and all(p["countedOfOurs"] == 2 for p in a["pages"].values()); assert sorted(k for k, p in a["pages"].items() if p["announced"] == "differs") == ["18114", "18122", "18123", "18157"]; s = a["seconds"]["eightPages"]; assert s["median"] == {"guidepup": 389.1, "own": 234.9} and s["savedByMedian"] == 0.3963 and a["A11-1012#2"]["saved"] == 0.3826'
python3 -I -c 'import json; r = json.load(open("measure/results/held_pages_eight.json")); assert (r["outcome"], r["verdict"]) == ("open", "no match") and not r["emptyPlaces"] and len(r["leftOutChanging"]) == 4'
```
