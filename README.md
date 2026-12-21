# nvda-speech-stream

Streams everything the NVDA screen reader says, as it says it. Not affiliated with NV Access.

**Status: a spike, not released.** Nothing here is published to npm, and the code is being written in the open (A11-794). It may change shape or be dropped; the spike's report says which.

## What it will do

- **An NVDA add-on** (Python, `addon/`) that runs inside NVDA and sends every speech sequence as one JSON line over a local socket: a monotonic timestamp, the text, the speech commands, the NVDA object it came from (role, states, name), what triggered it (key, focus, caret, live region), and an `idle` event when NVDA has nothing left to say.
- **A small Node client** (`client/`, TypeScript, no runtime dependencies) with the calls a screen-reader test worker uses most: press a key, perform a keyboard command, read the phrases of a step, wait until idle.
- **A measurement** (`docs/spike-report.md`) against NVDA's own debug log and against guidepup, so that the choice to adopt it or not rests on numbers.

None of these exists yet: this first version of the repository holds only its licence, this page and its merge flow.

## Running the tests

Once the code lands: `pnpm install --frozen-lockfile`, then `pnpm test` for the Node client and `python3 -m unittest` for the add-on. Neither needs NVDA or Windows.

## Licence and credit

**This repository is GPL-3.0** (`LICENSE`, the same text as a11ign/announcement-emulator's). The add-on runs inside NVDA and calls its Python, which is GPL-2.0-or-later, taken under version 3 here.

**Credit.** The add-on builds on NVDA's own extension points: the credit for NVDA belongs to NV Access and to the people named in NVDA's `contributors.txt`. The NV Access logo and the NVDA logo are both registered trade marks of NV Access Limited; neither is used here. This project is independent of NV Access and is not affiliated with or endorsed by it.
