# A11-964 step 3: the seventh comparison

`docs/seventh-comparison.md` reports 18182 with its frame repaired: match. The pages, counts and pass rule were committed before
the first capture. The three rule files are not edited. The block reads the committed figures: 16 counted captures of each backend,
8 of each on each box, no void or failed one, the verdict, the one field that varied, and the first job's submission time, which is
later than the design commit's (2026-12-25T10:35:02Z).

Acceptance:

```bash
node -e '
const r = JSON.parse(require("fs").readFileSync("measure/results/seventh_comparison.json"));
const counted = {};
for (const c of r.captures) if (c.state === "counted") counted[c.backend + " " + c.box] = (counted[c.backend + " " + c.box] || 0) + 1;
const t = r.pages["18182"].fields.transcript;
const ok = r.captures.length === 32 && Object.keys(counted).length === 4 && Object.values(counted).every((n) => n === 8)
  && r.verdict === "match" && !r.incomplete && t.new === 0 && t.missing === 0 && Object.keys(r.pages["18182"].fields).length === 1;
if (!ok) process.exit(1);
console.log(r.verdict, "saving", r.saving.overall, "p", t.p, counted);
'
```
