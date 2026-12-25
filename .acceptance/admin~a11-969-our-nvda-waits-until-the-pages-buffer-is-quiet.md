# A11-969 step 1 of 3: the add-on says when the buffer changes, and the wait's two numbers are chosen

With `bufferRecording` off the add-on now sends `bufferChange` (document and count, `ms` null) and reads nothing of the
buffer. `hello` says `bufferChanges: true`. `measure/quiet_wait/choose_wait.py` chose **6 s quiet, 12 s ceiling** from the
recordings already held, before any new capture. The head that is merged has the recording off.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
python3 -I -m unittest discover -s measure -p 'test_quiet_wait.py'
python3 -I -c 'import sys; sys.path.insert(0, "addon/globalPlugins/nvdaSpeechStream"); import stream; assert stream.DEFAULTS["bufferRecording"] is False'
python3 -I -c 'import json; r = json.load(open("measure/results/quiet_wait_choice.json")); assert (r["chosen"]["quietSeconds"], r["chosen"]["ceilingSeconds"]) == (6, 12); assert len(r["recordings"]) == 34'
python3 -I -c 'import json; b = json.load(open("measure/results/quiet_wait_builds.json")); assert all({"run", "commit", "zipSha256", "filesSha256"} <= set(b[k]) for k in ("recording", "compared"))'
pnpm run typecheck
pnpm test
```
