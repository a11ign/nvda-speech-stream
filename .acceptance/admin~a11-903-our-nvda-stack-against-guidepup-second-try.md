# A11-903, step 4: the second comparison's report

`docs/second-comparison.md` and `measure/results/second_comparison.json` record the verdict (no match: guidepup stays), the two
experiments, what each page showed and what is left. The block checks that the figures hold that verdict and name no address, and runs
the comparison script's tests.

Acceptance:

```bash
python3 -I -c "import json; d=json.load(open('measure/results/second_comparison.json')); assert d['verdict']=='no match' and d['captures']==16 and not d['failed'] and not d['cutShortOnlyOwn']; assert [d['experiments'][p]['passed'] for p in ('18103','18174')]==[True,False]; assert not any(x['page']=='18181' for x in d['differences'])"
grep -nE '([0-9]{1,3}\.){3}[0-9]{1,3}|https?://' measure/results/second_comparison.json docs/second-comparison.md && exit 1
python3 -I -m unittest discover -s measure -p 'test_*.py'
```
