# A11-944: the fifth comparison, against how often guidepup differs from itself

`measure/repeat_comparison.py` holds the rule of the fifth comparison, committed before any capture. `docs/fifth-comparison.md` and
`measure/results/fifth_comparison.json` record the verdict (no match: guidepup stays). The block runs the measure tests, then checks that
the figures hold four pages on two boxes each with four counted captures of each backend, no counted capture without a freshly started
NVDA, a result for every varying field and a verdict that follows from those results, and that no new file holds an address.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_*.py'
python3 -I -c "import json,collections; d=json.load(open('measure/results/fifth_comparison.json')); c=d['captures']; assert len(d['pages'])==4 and not d['incomplete'] and len(c)==64 and all(x['state']=='counted' and x['nvdaFresh'] for x in c); n=collections.Counter((x['page'],x['box'],x['backend']) for x in c); assert len(n)==16 and set(n.values())=={4} and len({(p,b) for p,b,_ in n})==8; f=[x for p in d['pages'].values() for x in p['fields'].values()]; assert all(x['result']==('no match' if x['decidedBy'] else 'match') for x in f); assert all(p['result']==('no match' if p['incomplete'] or any(x['result']=='no match' for x in p['fields'].values()) else 'match') for p in d['pages'].values()); assert d['verdict']==('match' if all(p['result']=='match' for p in d['pages'].values()) else 'no match')=='no match'"
python3 -I -c "import re; ip=r'([0-9]{1,3}[.]){3}[0-9]{1,3}'; assert not any(re.search(ip+'|https?://', open(f).read()) for f in ('measure/results/fifth_comparison.json','docs/fifth-comparison.md')); assert not any(re.search(ip, open(f).read()) for f in ('measure/repeat_comparison.py','measure/test_repeat_comparison.py'))"
```
