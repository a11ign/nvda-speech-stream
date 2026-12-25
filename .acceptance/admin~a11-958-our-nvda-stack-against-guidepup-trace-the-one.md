# A11-958: the sixth comparison, 18182 alone

`measure/page_again.py` compares one page again under the unchanged rule of `measure/repeat_comparison.py`. `docs/sixth-comparison.md`
and `measure/results/sixth_comparison.json` record the verdict (no match). The block runs the measure tests, then checks that the figures
hold 18182 alone with sixteen counted, freshly started captures of each backend, eight on each box, that the verdict follows from the
field results, that the rule's two files are not changed from main, and that no file of this ticket holds an address.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_*.py'
python3 -I -c "import json,collections; d=json.load(open('measure/results/sixth_comparison.json')); c=d['captures']; assert list(d['pages'])==['18182'] and not d['incomplete'] and len(c)==32 and all(x['state']=='counted' and x['nvdaFresh'] for x in c); n=collections.Counter((x['box'],x['backend']) for x in c); assert len(n)==4 and set(n.values())=={8}; p=d['pages']['18182']; f=p['fields'].values(); assert all(x['result']==('no match' if x['decidedBy'] else 'match') for x in f); assert d['verdict']==p['result']==('no match' if any(x['result']=='no match' for x in f) else 'match')=='no match'"
git diff --quiet origin/main -- measure/repeat_comparison.py measure/timed_comparison.py
python3 -I -c "import re; ip=r'([0-9]{1,3}[.]){3}[0-9]{1,3}'; assert not any(re.search(ip, open(f).read()) for f in ('measure/page_again.py','measure/test_page_again.py','docs/sixth-comparison.md','measure/results/sixth_comparison.json','measure/results/sixth_comparison_incomplete.json'))"
```
