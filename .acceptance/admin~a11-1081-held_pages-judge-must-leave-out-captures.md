# A11-1081: the held-pages judge says how many captures were void, and leaves a run of mixed worker versions open

`measure/held_pages/judge.py` already leaves out void captures and lists them (A11-986). Its printed line now also says
how many there were and which worker codes ran. The result has `workerCodes`, the distinct codes of the counted captures
of `--jobs` and `--again`, and a run with more than one code, or a capture that records none, is `open`.

Acceptance:

```bash
python3 -I -m unittest discover -s measure -p 'test_held_pages*.py'
```
