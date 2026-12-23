# A11-814, step 8 of 13: the timed comparison and its verdict

Ours took 58.6% less capture time than guidepup over 14 pairs, and the lists do not match (18181: 2 transcript lines against 47), so guidepup stays.
`docs/timed-comparison.md` is the report and `measure/results/timed_comparison.json` the figures. No code changes.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_*.py'
python3 -I -c 'import json; r=json.load(open("measure/results/timed_comparison.json")); assert r["saving"]["overall"]==0.5863 and r["saving"]["pairs"]==14 and not r["failed"]; assert {(d["box"],d["guidepup"],d["own"]) for d in r["differences"] if d["page"]=="18181"}=={("a11y-worker-14",47,2),("a11y-worker-16",47,2)}'
```
