# A11-1075: repair the document NVDA loses in a freeze, and say when a document is dead

A parent lookup the watchdog cancels leaves NVDA's focus without its web document. The add-on now finds that after a
freeze, puts NVDA's focus on the desktop and takes the real focus again. A dead document is `none`, with no mode. The
smoke tests wait for the page's own named document, and ask for the focus where a reload leaves no mode.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_nvda_names.py'
pnpm exec rstest run test/heard-from-page.test.ts
pnpm run typecheck
pnpm run lint
```
