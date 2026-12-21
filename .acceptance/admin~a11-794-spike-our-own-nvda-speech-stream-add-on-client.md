Step 1 of 3 of A11-794: this repository is set up like announcement-emulator, so that its next pull requests go through the same merge flow. The seed commit already on `main` holds the GPL-3.0 licence, a first README, the merge-queue ruleset file, `auto-arm` with its Octo STS policy and the `gate`. This pull request adds the toolchain (rstest, tsc, eslint at `@a11ign/toolchain` 0.17.4), the `node` and `python` jobs in `gate`, the generated `.github/dependabot.yml` with `dependabot-auto.yml` and its two policies, `scorecard.yml` and `SECURITY.md`. Nothing is released: the package is `private`.

Acceptance:
```bash
set -euo pipefail
R=a11ign/nvda-speech-stream
pnpm install --frozen-lockfile
# The Dependabot config and the auto-approval workflow are exactly what the toolchain generates, and the two policies bind this repository.
pnpm exec dependabot-config --check
pnpm run typecheck
pnpm run lint
pnpm test
# The Python job's command, as ci.yml runs it.
python3 -m unittest discover -s addon -p 'test_*.py' -v
# The repository is public, GPL-3.0, and unpublishable.
test "$(gh api repos/$R --jq .private)" = false
grep -q 'GNU GENERAL PUBLIC LICENSE' LICENSE
test "$(node -p 'require("./package.json").private')" = true
# The settings and the ruleset announcement-emulator has are applied (an admin did this once, on the ask in the pull request).
test "$(gh api repos/$R --jq .allow_auto_merge)" = true
test "$(gh api repos/$R/rulesets --jq '[.[]|select(.name=="merge-queue-main" and .enforcement=="active")]|length')" = 1
test "$(gh api repos/$R/private-vulnerability-reporting --jq .enabled)" = true
# The seed commit's auto-arm run minted its token (the Octo STS App reaches this repository).
gh run list -R $R --workflow auto-arm --branch main --limit 1 --json conclusion --jq '.[0].conclusion' | grep -qx success
# Nothing private is committed.
! git grep -n -E '192\.168\.|\.ts\.net' -- . ':!pnpm-lock.yaml' ':!.acceptance'
```
