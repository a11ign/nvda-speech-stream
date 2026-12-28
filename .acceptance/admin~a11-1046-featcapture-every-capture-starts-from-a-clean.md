# A11-1046, part of step 4 of 4: the add-on says which speech a key's script made

A browser's notice said between NVDA+T and NVDA's title script carries that key as its cause, so it was taken for the
page's title. Each `speech` event now says `inScript`, and `hello` says `scriptSpeech: true`.

Acceptance:

```bash
python3 -m unittest discover -s addon -p 'test_plugin.py' -k script
npm run typecheck
npm test
```
