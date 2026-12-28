# A11-1091, step 1 of 3: the add-on says where the next line is

`{"type":"near","id"}` is answered with the rectangle around the caret's line and the next one in the document window's
client pixels, the next line's text, and the focus object's states and place. For text that stands directly in `<body>`, in no element of its own, the rectangle is the
whole document's and the answer says `wholeDocument: true`. It moves nothing and says nothing. `hello`
says `nearLine: true`, and the client asks with `askNear()`. The rule that waits on it is step 2.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_*.py'
npm run typecheck
node --test client/client.test.ts
```
