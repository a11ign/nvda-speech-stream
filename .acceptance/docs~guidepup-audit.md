`docs/guidepup-audit.md`: a source audit of guidepup 0.31.0 and 0.41.1, a time budget for a step, NVDA's ordering contract and a recommendation. Documentation only: no code, pin, worker or fleet change. The block below checks what can be checked without a box: the capture totals of Parts 2, 3 and 5 are recomputed from `measure/results/timing.json`, and a sample of the source citations is read in the public repositories (guidepup at the two commits, NVDA at the two release tags). The list of citations is written in the block: it does not read the line numbers out of the audit. It does not check §2.2's per-step values, the judgements or the citations of `screenreader-worker`.

Acceptance:
```bash
set -euo pipefail
# The derived capture totals, recomputed from the committed measurements. Each expected phrase must be in the audit.
python3 -I - <<'PY'
import json
boxes = json.load(open("measure/results/timing.json")).values()
rows = [r for b in boxes for r in b["saving_by_page"]["250"].values()]
saved_150 = sum(r["saved_s"] for b in boxes for r in b["saving_by_page"]["150"].values())
captures, key_steps = len(rows), sum(b["steps"] for b in boxes)
steps, silent = sum(r["steps"] for r in rows), sum(r["silent"] for r in rows)
floor, saved = sum(r["guidepup_s"] for r in rows), sum(r["saved_s"] for r in rows)
fixed = steps * 0.25
text = open("docs/guidepup-audit.md").read()
for phrase in [
    f"{captures} captures, {key_steps:,} key steps",
    f"summed over {steps:,} of them",
    f"{silent} silent steps",
    f"{floor:,.1f} s | **about {floor / captures:.0f} s**",
    f"{steps:,} × 0.25 = {fixed:,.0f} s | **about {fixed / captures:.0f} s**",
    f"{silent} × 1.0 = {silent} s | **about {silent / captures:.0f} s**",
    f"about {floor - fixed - silent:.0f} s | about {(floor - fixed - silent) / captures:.0f} s",
    f"({saved:.1f} s over {captures})",
    f"about {saved_150 / captures:.0f} s a capture",
    f"about {fixed / captures:.0f} s a capture of fixed wait",
]:
    assert phrase in text, f"not in the audit: {phrase}"
# The totals over all 5,915 steps, which the audit had before, are nowhere left in it.
for stale in ["164 s", "657", "1,479", "326 s"]:
    assert stale not in text, f"stale in the audit: {stale}"
for path in ["docs/spike-report.md", "docs/architecture-review.md"]:
    assert f"{steps:,}" in open(path).read(), f"{path} does not say the sums are over {steps:,} steps"
PY
# A sample of the citations, read in the sources the audit names.
SRC=$(mktemp -d)
fetch() { git init -q "$SRC/$1"; git -C "$SRC/$1" fetch -q --depth 1 "https://github.com/$2.git" "$3"; git -C "$SRC/$1" checkout -q FETCH_HEAD; }
fetch g31 guidepup/guidepup 6e345191f5d600e21c64a561801b8357f462ce32
fetch g41 guidepup/guidepup bdaa758376151df5d0c58efa80103f1d78d30f91
fetch nvda nvaccess/nvda refs/tags/release-2026.1.1
fetch nvda32 nvaccess/nvda refs/tags/release-2026.3.2
SRC="$SRC" python3 -I - <<'PY'
import os
# tree, file, first line, last line, text that must be in those lines
GUIDEPUP_NVDA = "src/windows/NVDA/"
CITED = [
    ("g31", GUIDEPUP_NVDA + "NVDAClient.ts", 205, 216, "JSON.parse(data)"),
    ("g31", GUIDEPUP_NVDA + "NVDAClient.ts", 236, 239, 'typeof spokenPhrasePart !== "string"'),
    ("g31", GUIDEPUP_NVDA + "NVDAClient.ts", 52, 52, "MAX_CONSECUTIVE_CONNECTION_FAILURES = 20"),
    ("g31", GUIDEPUP_NVDA + "NVDAClient.ts", 53, 53, "CANCEL_DEBOUNCE_TIMEOUT = 250"),
    ("g31", GUIDEPUP_NVDA + "NVDAClient.ts", 54, 54, "CANCEL_NOT_FIRE_TIMEOUT = 1000"),
    ("g31", GUIDEPUP_NVDA + "NVDAClient.ts", 424, 424, "while (spoken)"),
    ("g31", GUIDEPUP_NVDA + "NVDAClient.ts", 432, 432, "this.sendKeyCode(keyCodeCommands.stopSpeech)"),
    ("g31", GUIDEPUP_NVDA + "NVDAClient.ts", 400, 400, 'spokenPhrases.join(". ")'),
    ("g31", GUIDEPUP_NVDA + "quit.ts", 13, 16, "shell: true"),
    ("g31", "src/windows/sendKeys.ts", 26, 26, 'SendKeys "${keys}"'),
    ("g31", "src/windows/runVbsScript.ts", 9, 9, 'CSCRIPT = "cscript"'),
    ("g41", GUIDEPUP_NVDA + "NVDAClient.ts", 113, 127, 'buffer.indexOf("\\n")'),
    ("g41", GUIDEPUP_NVDA + "NVDAClient.ts", 366, 366, "this.sendKeyCode(keyCodeCommands.stopSpeech)"),
    ("g41", GUIDEPUP_NVDA + "quit.ts", 21, 24, "timeout: DEFAULT_RUNNING_TIMEOUT"),
    ("g41", "src/windows/sendKeys.ts", 19, 32, "SEND_KEYS_SPECIAL_CHARACTERS"),
    ("nvda", "source/cursorManager.py", 150, 153, "isScriptWaiting()"),
    ("nvda", "source/cursorManager.py", 553, 554, "kb:downArrow"),
    ("nvda", "source/inputCore.py", 522, 522, "decide_executeGesture"),
    ("nvda", "source/inputCore.py", 616, 616, "queueScript"),
    ("nvda", "source/inputCore.py", 705, 719, "def emulateGesture"),
    ("nvda", "source/queueHandler.py", 18, 18, "SimpleQueue()"),
    ("nvda", "source/core.py", 1007, 1009, "queueHandler.pumpAll()"),
    ("nvda", "source/speech/manager.py", 246, 248, "pre_speechQueued.notify"),
    ("nvda", "source/speech/speech.py", 200, 214, "speechCanceled.notify()"),
    ("nvda", "source/IAccessibleHandler/orderedWinEventLimiter.py", 11, 11, "MAX_WINEVENTS_PER_THREAD = 10"),
    ("nvda", "source/_remoteClient/server.py", 300, 302, "bindHost6"),
    ("nvda", "source/_remoteClient/session.py", 344, 344, "pre_speechQueued.register(self.sendSpeech)"),
    ("nvda", "nvdaHelper/vbufBase/backend.cpp", 85, 87, "SetTimer(0,0,100"),
    ("nvda32", "source/cursorManager.py", 253, 253, "isScriptWaiting()"),
    ("nvda32", "source/inputCore.py", 542, 542, "def executeGesture"),
]
wrong = []
for tree, path, first, last, expected in CITED:
    lines = open(os.path.join(os.environ["SRC"], tree, path), encoding="utf-8").read().split("\n")
    if expected not in "\n".join(lines[first - 1:last]):
        wrong.append(f"{tree} {path}:{first}-{last} lacks {expected!r}")
assert not wrong, "\n".join(wrong)
print(f"{len(CITED)} citations read")
PY
rm -rf "${SRC:?}"
```
