# A11-969 step 1 of 3, its last part: the two builds are named

`measure/results/quiet_wait_builds.json` names the recording build (run 51822856618, recording on) and the compared build
(run 51824972782, recording off, the head pull request #26 merged). The rest of step 1 is in #26. The recording is off.

Acceptance:

```bash
python3 -I -c 'import json; b = json.load(open("measure/results/quiet_wait_builds.json")); assert all({"run", "commit", "zipSha256", "filesSha256"} <= set(b[k]) for k in ("recording", "compared")); assert all(len(b[k][h]) == 64 for k in ("recording", "compared") for h in ("zipSha256", "filesSha256")); assert (b["recording"]["bufferRecordingByDefault"], b["compared"]["bufferRecordingByDefault"]) == (True, False)'
python3 -I -c 'import sys; sys.path.insert(0, "addon/globalPlugins/nvdaSpeechStream"); import stream; assert stream.DEFAULTS["bufferRecording"] is False'
```
