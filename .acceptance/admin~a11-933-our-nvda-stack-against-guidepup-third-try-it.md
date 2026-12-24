# A11-933, step 2 of 2: the third comparison's report

`docs/third-comparison.md` and `measure/results/third_comparison.json` record the verdict (no match: guidepup stays), the page table,
each difference with its verdict, the job IDs and the time saving. The block checks that the figures hold four pages on two boxes each
with two passes, a verdict on every difference and no address, and runs the comparison script's tests.

Acceptance:

```bash
python3 -I -c "import json,collections; d=json.load(open('measure/results/third_comparison.json')); assert d['verdict']=='no match' and d['captures']==32 and not d['failed'] and not d['cutShortOnlyOwn'] and d['saving']['pairs']==16; c=collections.Counter((j['page'],j['box']) for j in d['jobs'] if j['compared']); assert len(c)==8 and set(c.values())=={4} and len({p for p,_ in c})==4; assert all(x['verdict'] in ('no match','guidepupDiffers','guidepupCut','pageChanged') for x in d['differences'])"
python3 -I -c "import re; assert not any(re.search(r'([0-9]{1,3}\.){3}[0-9]{1,3}|https?://', open(f).read()) for f in ('measure/results/third_comparison.json','docs/third-comparison.md'))"
python3 -I -m unittest discover -s measure -p 'test_*.py'
```
