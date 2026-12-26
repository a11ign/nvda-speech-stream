# A11-973 step 3 of 3: the four pages captured, and the report

`docs/page-races.md` holds the design, committed before the first job, and the result. `measure/page_races/judge.py` judges
the four pages by A11-966's per-page rule with two boxes a page, and writes `measure/results/page_races.json`.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_page_races*.py'
python3 -I -c 'import json; r = json.load(open("measure/results/page_races.json")); m = r["mechanisms"]; assert sorted(r["pages"]) == ["18102", "18104", "18106", "18164"] and not r["missingPages"] and not any(p["incomplete"] for p in r["pages"].values()); assert all(x["gone"] for x in m.values()) and m["18102"]["captures"] == m["18104"]["captures"] == 8 and m["noDocument"]["captures"] == 32; assert r["savingMet"] and r["saving"]["overall"] >= 0.40 and r["saving"]["pairs"] == 32; assert not r["askedAgain"] and not r["unstartedJobs"]'
```
