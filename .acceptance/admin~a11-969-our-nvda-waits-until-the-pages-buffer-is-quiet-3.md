# A11-969 step 3 of 3: the twelve pages captured, and the report

`docs/quiet-wait.md` reports the run. `measure/results/quiet_wait.json` holds the twelve pages judged by A11-966's rule,
and `quiet_wait_recordings.json` what the nine recordings show.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_quiet_wait*.py'
python3 -I -c 'import json; r = json.load(open("measure/results/quiet_wait.json")); assert len(r["pages"]) == 12 and len(r["differences"]) == 8 and all(p in r["waitCost"] and p in r["saving"]["perPage"] for p in r["pages"]); assert all(v["difference"] in ("went", "came back", "not shown") for v in r["differences"].values()); assert not r["unstartedJobs"] and not r["notJudged"]'
python3 -I -c 'import json; r = json.load(open("measure/results/quiet_wait_recordings.json")); assert len(r) == 9 and all("endedBy" in x["wait"] for x in r); assert all(d["scrolls"] and d["msBefore"] for x in r if x["page"] == "18104" for d in x["dialogs"])'
```
