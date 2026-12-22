# nvda-speech-stream

Streams everything the NVDA screen reader says, as it says it. Not affiliated with NV Access.

**Status: a spike, not released.** Nothing here is published to npm, and the code is being written in the open (A11-794). It may change shape or be dropped; the spike's report says which.

## What it does

- **An NVDA add-on** (Python, `addon/`) that runs inside NVDA and sends every speech sequence as one JSON line over a local socket: a monotonic timestamp, the text, the speech commands, the NVDA object it came from (role, states, name) and what caused it (a key or an NVDA event). It also reports when a key's script has finished, when NVDA has run a browser event, when a page's buffer is loaded, cancellations, the mode sounds and the synthesiser's indexes, so that a client waits on events and not on silence. A client needs the session's token.
- **A small Node client** (`client/`, TypeScript, no runtime dependencies) with the calls a screen-reader test worker uses most: press a key, perform a keyboard command, read the phrases of a step, wait for what NVDA does next.
- **A measurement** (`docs/spike-report.md`) against NVDA's own debug log and against guidepup, so that the choice to adopt it or not rests on numbers.

The add-on and the client are written and tested, and the measurement beside guidepup is done: `docs/spike-report.md` has the figures and the recommendation, and `measure/` the scripts and the derived results behind it. `docs/protocol.md` is the one description of the messages.

## The client drive (A11-799)

`measure/drive/` is a harness in which the client alone presses every key on a box: a settle policy per key (`policy.ts`), a page wait, a replay of the keys guidepup pressed, a pause mode that counts late utterances, a cancel test, and a fault runner with its proxy and a PowerShell helper. `measure/drive_compare.py` rebuilds a capture's lists from a saved stream and compares them with guidepup's. Run `python3 -I measure/drive_compare.py baseline --help`. The drive is for a hold of boxes under the fleet's own method, never for a worker's shell. The hold's results are `docs/client-drive-report.md` and `measure/results/drive_*.json`; `python3 -I measure/drive_totals.py` recomputes the totals the report quotes.

## Offline evidence (A11-814)

`docs/offline-evidence.md` counts, from saved captures with no box, the speech guidepup 0.31.0 may have lost (`measure/lost_speech.py`) and what attributing speech by cause would change against attributing it by time (`measure/attribution.py`). `measure/timed_comparison.py` totals the timed comparison of our NVDA with guidepup's, from fetched fleet jobs, and compares their lists.

## Our NVDA (A11-814)

`nvda/` pins NV Access's source and holds the reviewed `nvda.ini`; `.github/workflows/build-nvda.yml` builds a portable copy from it on a Windows runner. See `nvda/README.md`.

## Running the tests

`pnpm install --frozen-lockfile`, then `pnpm test` for the Node client and `python3 -m unittest discover -s addon -p 'test_*.py'` for the add-on, `python3 -I -m unittest discover -s measure -p 'test_*.py'` for the measurement scripts, and the same with `-s nvda` for our NVDA build's configuration and scripts. None needs NVDA or Windows: the add-on's tests run against stand-ins for the NVDA modules. `NVDA_SOURCE_CHECK=1` adds a test that reads NVDA's source at the tag we build (`release-2026.3.2`) and checks every name the add-on uses from NVDA; it needs the network.

## Licence and credit

**This repository is GPL-3.0** (`LICENSE`, the same text as a11ign/announcement-emulator's). The add-on runs inside NVDA and calls its Python, which is GPL-2.0-or-later, taken under version 3 here.

**Credit.** The add-on builds on NVDA's own extension points: the credit for NVDA belongs to NV Access and to the people named in NVDA's `contributors.txt`. The NV Access logo and the NVDA logo are both registered trade marks of NV Access Limited; neither is used here. This project is independent of NV Access and is not affiliated with or endorsed by it.
