# nvda-speech-stream

Streams everything the NVDA screen reader says, as it says it. Not affiliated with NV Access.

**Status: a spike, not released.** Nothing here is published to npm, and the code is being written in the open (A11-794). It may change shape or be dropped; the spike's report says which.

## What it does

- **An NVDA add-on** (Python, `addon/`) that runs inside NVDA and sends every speech sequence as one JSON line over a local socket: a monotonic timestamp, the text, the speech commands, the NVDA object it came from (role, states, name), what triggered it (key, focus, caret, live region), and an `idle` event when NVDA has nothing left to say.
- **A small Node client** (`client/`, TypeScript, no runtime dependencies) with the calls a screen-reader test worker uses most: press a key, perform a keyboard command, read the phrases of a step, wait until idle.
- **A measurement** (`docs/spike-report.md`) against NVDA's own debug log and against guidepup, so that the choice to adopt it or not rests on numbers.

The add-on and the client are written and tested, and the measurement beside guidepup is done: `docs/spike-report.md` has the figures and the recommendation, and `measure/` the scripts and the derived results behind it. `docs/protocol.md` is the one description of the messages.

## Running the tests

`pnpm install --frozen-lockfile`, then `pnpm test` for the Node client and `python3 -m unittest discover -s addon -p 'test_*.py'` for the add-on, and `python3 -I -m unittest discover -s measure -p 'test_*.py'` for the measurement scripts. None needs NVDA or Windows: the add-on's tests run against stand-ins for the NVDA modules. `NVDA_SOURCE_CHECK=1` adds a test that reads NVDA's source at the tag the add-on was tested against (`release-2026.1.1`) and checks every name the add-on uses from NVDA; it needs the network.

## Licence and credit

**This repository is GPL-3.0** (`LICENSE`, the same text as a11ign/announcement-emulator's). The add-on runs inside NVDA and calls its Python, which is GPL-2.0-or-later, taken under version 3 here.

**Credit.** The add-on builds on NVDA's own extension points: the credit for NVDA belongs to NV Access and to the people named in NVDA's `contributors.txt`. The NV Access logo and the NVDA logo are both registered trade marks of NV Access Limited; neither is used here. This project is independent of NV Access and is not affiliated with or endorsed by it.
