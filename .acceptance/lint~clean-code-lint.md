Every rule of the owner's lint is on in this repository and nothing breaks one. No comment can turn a rule off: a file with a planted fault and an ignore comment for it is still refused. The Node tests all pass, and so do the Python tests that read the renamed directories. The programs that need Windows and NVDA are only checked to load here: they run in the `build-nvda` and `windows-smoke` jobs of the pull request.

Acceptance:
```bash
set -euo pipefail
npx eslint .
npx tsc --noEmit -p tsconfig.json
npx rstest run
printf '/* eslint-disable */\nexport const a: any = 1;\n' > client/planted.ts
trap 'rm -f client/planted.ts' EXIT
if npx eslint client/planted.ts; then echo "a planted fault passed"; exit 1; fi
rm -f client/planted.ts
python3 -I -m unittest discover -s measure -p 'test_*.py'
for program in fault-rehearsal nvda-restarts near-line physical-keys tree-record; do node -e "import('./test/$program.mjs').catch((error) => { console.error(error); process.exit(1); })"; done
```
