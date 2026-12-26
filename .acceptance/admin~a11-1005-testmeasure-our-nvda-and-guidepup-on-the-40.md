# A11-1005: the 40 held pages not compared yet

`docs/held-pages-forty.md` holds the design, committed before the first job, and the result: `open` by the unchanged rule of
`measure/held_pages/own_clock.py`, with `no match` over the words that were read. `measure/held_pages/forty_pages.py` writes
the design and, beside the judge, the per-reader failures, the one-sided values and the time saved by page kind.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_held_pages*.py'
python3 -I -c 'import subprocess, datetime; t = int(subprocess.check_output(["git", "log", "--diff-filter=A", "--format=%ct", "-1", "--", "measure/results/held_pages_forty_design.json"])); assert t < datetime.datetime(2026, 12, 26, 17, 59, 13, tzinfo=datetime.timezone.utc).timestamp()'
python3 -I -c 'import json; r = json.load(open("measure/results/held_pages_forty.json")); d = json.load(open("measure/results/held_pages_forty_design.json")); assert len(d["pages"]) == 40 and {(p["passes"], len(p["boxes"])) for p in d["pages"]} == {(2, 1)}; assert (r["outcome"], r["verdict"], r["verdictOnWords"]) == ("open", "no match", "no match"); assert len(r["leftOut"]) == 134 == sum(c["state"] == "counted" for c in r["captures"]) and not r["leftOutChanging"]; assert len(r["emptyPlaces"]) == 26 and len({e["page"] for e in r["emptyPlaces"]}) == 7; assert set(r["together"]) == {"moreDifferent", "onlyOwn", "onlyGuidepup"}'
python3 -I -c 'import json; r = json.load(open("measure/results/held_pages_forty_readers.json")); c = {k: v["counts"] for k, v in r["readers"].items()}; assert c["guidepup"] == {"failed": 19, "void": 10, "hidden": 0, "noDocument": 0} and c["own"] == {"failed": 15, "void": 8, "hidden": 0, "noDocument": 0}; sides = [x["onlyOn"] for x in r["oneSided"]]; assert (sides.count("own"), sides.count("guidepup")) == (33, 7)'
```
