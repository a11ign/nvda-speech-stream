# A11-1258, step 2 of 4: a test holds the add-on's bound of buffers a document

The plan asked for `MAX_BUFFERS` to go from 64 to 256. A11-1296 (#53) has since set it to 512 and corrected
`docs/protocol.md`, so no product code changes. One test now holds the real bound, unpatched: 512 different buffers of one
document are sent, and the 513th is left out and counted as `documentFull`.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_tree.py'
```
