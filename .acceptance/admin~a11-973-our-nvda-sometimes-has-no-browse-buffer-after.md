# A11-973 step 1 of 3: the add-on takes the focus again when asked, and the causes are rebuilt

A client may send `{"type":"focus","id":n}` (only with `commands` on). The add-on asks Windows where the focus is, queues that as a
`gainFocus`, and answers with `focusRetaken` carrying `id`, `source` and `inDocument`, also when there is no object. `hello` says
`focusCommand: true`. `measure/page_races/causes.py` rebuilds the three causes from A11-969's kept captures;
`docs/page-races.md` says where they differ from the plan's tables.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_nvda_names.py'
python3 -I -m unittest discover -s measure -p 'test_page_races.py'
python3 -I -c 'import json; r = json.load(open("measure/results/page_races_causes.json")); c = r["captures"]; assert (r["capturesOfOurs"], len(r["noDocument"]), len(c)) == (98, 3, 37); assert all(x["route"]["documentBeforeTabRan"] == (x["value"]["number"] != 2) for x in c if x["page"] == "18102"); assert all(x["escape"]["focusBeforeControlHomeRan"] == x["value"]["guidepupGaveIt"] for x in c if x["page"] == "18104")'
pnpm run typecheck
pnpm exec rstest run client/client.test.ts
```
