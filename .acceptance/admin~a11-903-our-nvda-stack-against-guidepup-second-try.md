# A11-903, step 4: the comparison script says what else differed between two captures

Each list difference now carries `pageDiffered` and `pageState` (`pageSettled.shape` and `tabbableAtLoad.count`, before the
screen reader started) and `cutOnOneSide` (the probes a deadline skipped or cut in one capture only), so that "explained" is read
from the figures and not argued. On A11-814's 28 jobs it flags 18174 on box 14, and the deadline on 18135 and 18174.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_*.py'
```
