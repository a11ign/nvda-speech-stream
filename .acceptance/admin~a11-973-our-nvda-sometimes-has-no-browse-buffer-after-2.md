# A11-973 step 1 of 3, its last part: the build is named

`measure/results/page_races_build.json` names the `build-nvda` run that holds step 1's add-on (run 51856297007, commit `5165182`,
the head of #29) and the sha256 of its archive and of its list of files. The recording is off. The rest of step 1 is in #29.

Acceptance:

```bash
python3 -I -c 'import json; b = json.load(open("measure/results/page_races_build.json"))["compared"]; assert (b["run"], b["commit"][:7], b["bufferRecordingByDefault"]) == (51856297007, "5165182", False); assert all(len(b[h]) == 64 for h in ("zipSha256", "filesSha256"))'
python3 -I -c 'import sys; sys.path.insert(0, "addon/globalPlugins/nvdaSpeechStream"); import stream; assert stream.DEFAULTS["bufferRecording"] is False'
```
