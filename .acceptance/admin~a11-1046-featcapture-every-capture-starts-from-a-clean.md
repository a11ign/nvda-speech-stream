# A11-1046, part of step 3 of 4: the add-on says which API NVDA reads a document through

NVDA reads Edge through UIA, with other lines and lists, when it has not injected into the browser yet. `buffer` and
`pong` now carry `api` (`virtualBuffer`, `uia` or `null`), and `hello` says `documentApi: true`, so a worker can fail a
capture read through UIA and make it again. A box says it only once a build of this is installed on it.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_plugin.py' -k DocumentApi
NVDA_SOURCE_CHECK=1 python3 -m unittest discover -s addon -p 'test_nvda_names.py'
npm run typecheck
```
