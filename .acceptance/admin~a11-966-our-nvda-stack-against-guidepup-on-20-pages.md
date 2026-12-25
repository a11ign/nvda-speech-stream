# A11-966 step 1: the recording keeps what changed

With `bufferRecording`, the add-on now keeps, for each different change of a document's text after the read's snapshot, where it
is, what was taken out and put in, and the text and fields around it, each field with its node ID, tag, `id` and `class`. The
snapshot keeps 5,000 fields, not 400. With the setting off, nothing is read. The real NVDA's proof is the `build-nvda` smoke.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
python3 -c '
import sys; sys.path.insert(0, "addon")
from nvda_stubs import load_stream
assert load_stream().DEFAULTS["bufferRecording"] is False, "the recording is on by default"
'
```
