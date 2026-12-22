# A11-814, step 3 of 13: the build must pass to merge, and its cross-check compares what is meaningful

Follows #9, which merged before its `build-nvda` run failed on the generated COM modules. `nvda/generated_modules.py`
compares those by what they define, and `ci.yml`'s `gate` now requires the build when `nvda/` or `build-nvda.yml` changes.

The block below checks what Linux can check. The build, the cross-check against NV Access's installer and the smoke test
run on Windows, in the `build-nvda` job of this pull request's `ci` run.

Acceptance:

```bash
pnpm install --frozen-lockfile
pnpm exec rstest run test/ci-gate
python3 -I -m unittest discover -s nvda -p 'test_*.py'
test "$(git ls-remote https://github.com/nvaccess/nvda.git 'refs/tags/release-2026.3.2^{}' | cut -f1)" = "$(python3 -I -c 'import json;print(json.load(open("nvda/pin.json"))["source"]["commit"])')"
```
