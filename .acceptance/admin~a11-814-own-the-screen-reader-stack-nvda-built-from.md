# A11-814, step 3 of 13: our NVDA, built from source

Adds `nvda/` (the pin, the reviewed `nvda.ini`, the assemble and compare scripts and their tests),
`.github/workflows/build-nvda.yml` and `test/built-nvda-smoke.mjs`. No box, nothing published.

The block below checks what Linux can check. The build itself, the cross-check against NV Access's release and the smoke
test of the built NVDA run on Windows, in the `build-nvda` run of this pull request's head commit.

Acceptance:

```bash
python3 -I -m unittest discover -s nvda -p 'test_*.py'
python3 -I - <<'PY'
import json
pin = json.load(open("nvda/pin.json"))
assert pin["source"] == {"repository": "nvaccess/nvda", "tag": "release-2026.3.2", "commit": "4bdd1e4cacb85f9c9d04bcfd465341abaa53cd42"}
workflow = open(".github/workflows/build-nvda.yml").read()
assert "Refuse any commit but the pinned one" in workflow and "gh release" not in workflow
import re
assert all(re.fullmatch(r"[^@]+@[0-9a-f]{40}", used) for used in re.findall(r"uses: (\S+)", workflow))
PY
test "$(git ls-remote https://github.com/nvaccess/nvda.git 'refs/tags/release-2026.3.2^{}' | cut -f1)" = 4bdd1e4cacb85f9c9d04bcfd465341abaa53cd42
```
