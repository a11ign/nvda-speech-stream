# A11-814, step 5 of 13: the add-on speaks protocol 2

Each key has an id and ends at a `scriptDone` marker queued behind its script. Speech carries its cause: the key while its
script runs, otherwise the NVDA event. The add-on reports events NVDA has run, a document's buffer loading and ready, cancels,
the mode sounds, the synthesiser's indexes, an empty queue confirmed on NVDA's main thread, and answers a ping from there.
A client is let in only with the session's token.

The block below checks what Linux can check, with the NVDA names read at the pinned tag (needs the network). The built NVDA's
smoke test (a caret key, a silent key, a Tab and a mode change on a page in Edge) runs on Windows, in the `build-nvda` job of
this pull request's `ci` run.

Acceptance:

```bash
pnpm install --frozen-lockfile
pnpm test
pnpm run typecheck
pnpm run lint
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_*.py'
python3 -I -m unittest discover -s nvda -p 'test_*.py'
```
