# A11-1152: a push to a `trial/` branch builds our NVDA

`build-nvda.yml` also runs on a push to `trial/**`, so a trial build needs nobody to start it. Its rights stay
`contents: read`. `nvda/README.md`, "A trial build", says how to use it, and `test/build-nvda.test.ts` holds the push
filter, the job's condition and the rights.

Acceptance:

```bash
pnpm exec rstest run test/build-nvda.test.ts test/ci-gate.test.ts
grep -q 'Push `trial/<ticket>-<what>`' nvda/README.md
grep -q 'Never merge the branch' nvda/README.md
```
