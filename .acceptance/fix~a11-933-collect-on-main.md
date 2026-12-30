Python's garbage collector runs on NVDA's main thread and on no other while the add-on's poll runs, and automatic collection is on again when the add-on ends. The tests below hold: that Python alone frees a cycle on whichever thread allocates; that with the collector the serving thread frees none and the main thread frees all; that the oldest due generation is chosen; and that a full collection waits until a quarter more objects have lived long. They run on plain Python, not in NVDA: what the boxes showed is in the pull request's description, and is not checked here.

Acceptance:
```bash
set -euo pipefail
python3 -B -m unittest discover -s addon -p 'test_collect.py'
python3 -B -m unittest discover -s addon -p 'test_plugin.py'
```
