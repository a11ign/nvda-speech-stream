# A11-966 step 2: our NVDA against guidepup on 20 pages, and the report the switch is decided on

The design (commit `fe87aca`, 2026-12-25T13:57:23Z) is older than the first capture (`submittedAt` 14:02:07Z, job
`fj-20261225T140207Z-0a7aba`). Verdict: **no match**, in `docs/twenty-pages.md`. The boxes were put back (read-back and eight
smoke job IDs in the report). Nothing is switched.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_twenty_pages.py'
python3 -I -c 'import json; r = json.load(open("measure/results/twenty_pages.json")); assert len(r["pages"]) == 20; assert r["verdict"] in ("match", "no match") and all(p["result"] in ("match", "no match") for p in r["pages"].values()); assert {"starts", "captures", "voidsAndFailures", "saving", "together"} <= set(r)'
python3 -I -c 'import json; assert json.load(open("measure/results/twenty_pages_blank_line.json"))["answer"]["capturesWithARecording"] == 6'
python3 -I -c 'report = open("docs/twenty-pages.md").read(); assert all(heading in report for heading in ("## The result", "**What is not known.**", "### What would change on the boxes at a switch, and how to go back", "### For the Owner", "### Every value only one stack gave"))'
```
