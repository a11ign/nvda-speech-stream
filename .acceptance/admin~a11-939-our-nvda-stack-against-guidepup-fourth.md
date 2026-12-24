# A11-939: the fourth comparison's void rule and report

`measure/timed_comparison.py --void-bare` voids a capture whose route-change probe met a page with no link and compares the second
try in its place. `docs/fourth-comparison.md` and `measure/results/fourth_comparison.json` record the verdict (no match: guidepup
stays), the page table, each difference, the void captures and the job IDs. The block checks that the figures hold four pages on two
boxes each with two passes of each backend, a verdict on every difference, the void count for each backend and no address, and runs
the measure tests.

Acceptance:

```bash
python3 -I -c "import json,collections; d=json.load(open('measure/results/fourth_comparison.json')); assert d['verdict']=='no match' and d['captures']==32 and not d['failed'] and not d['cutShortOnlyOwn'] and d['saving']['pairs']==16; c=collections.Counter((j['page'],j['box'],j['body']) for j in d['jobs'] if j['compared']); assert len(c)==16 and set(c.values())=={2} and len({p for p,_,_ in c})==4 and len({(p,b) for p,b,_ in c})==8; assert all(x['verdict'] in ('no match','guidepupDiffers','guidepupCut','pageChanged') for x in d['differences']); assert d['void']['perBackend']=={'guidepup':0,'own':3} and len(d['void']['captures'])==3 and d['headingCheck']['passed']"
python3 -I -c "import re; assert not any(re.search(r'([0-9]{1,3}\.){3}[0-9]{1,3}|https?://', open(f).read()) for f in ('measure/results/fourth_comparison.json','docs/fourth-comparison.md'))"
python3 -I -m unittest discover -s measure -p 'test_*.py'
```
