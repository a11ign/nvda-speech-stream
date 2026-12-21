# Offline evidence before we own the stack (A11-814, step 1 of 13)

Measured on saved captures and logs, with no box. guidepup 0.31.0 pressed every key.

## Read this first

- **With the marker's planned stand-in, fewer than half of the key steps end at the marker in all 9 captures: 248 of 5,915 (4.2%, 1% to 8% per capture). The stand-in is wrong, so this is not a forecast.** The first `settled` after a gesture usually comes *before* the key's script has spoken: the add-on sees an empty queue about 10 to 20 ms after the key, and the script speaks after that. 4,696 of 4,769 utterances triggered to their key come after it.
- **Counted by the speech's trigger instead, 4,853 of 5,915 steps (82%, 77% to 88% per capture) could end at a marker:** an arrow, letter or NVDA command whose step holds only speech triggered to that key. This is what a marker should do, **not a measurement of one**. No recorded stream has a marker, and a key trigger does not prove the key's script spoke: the add-on gives the last key's label to any speech outside its six hooked events, until `idle`. (171 of the 248 above are silent steps.)
- **Speech lost by 0.31.0: none is visible in the two lists compared in order (5,129 spoken steps). The upper bound there is 254 steps**, all of them lines the read-through skips as repeats anyway, where a dropped line would not show.
- **Attribution by cause, as far as the triggers tell it, changes little here:** 9 of 5,915 steps would hold a different set of utterances.

So nothing here says the 15% bar of step 8 is out of reach, and nothing here shows it will be met. Step 8 decides.

## A. Speech lost to 0.31.0's per-chunk parse

0.31.0 passes each socket chunk whole to `JSON.parse`, so two messages in one chunk, or one split over two, are dropped. The chunks were not saved. 19 captures with NVDA's DEBUG log (A11-794's 9 and A11-790's 10), `measure/lost_speech.py`, `measure/results/lost_speech.json`.

guidepup's phrase log was not saved either. What it recorded is read back from the capture's lists:

| list | key | how it is compared | spoken steps | recorded | skipped on purpose | not recorded |
|---|---|---|---|---|---|---|
| `focusOrder` | NVDA+Tab after each walk Tab | per press, in order | 1,815 | 1,815 | 0 | **0** |
| `transcript` | downArrow (the first line is read with no key) | in order | 3,314 | 3,060 | 254 (repeated lines) | **0** |
| sweeps | quick navigation and the route-change `h` | in a deduplicated pool | 3,521 | 3,520 | end-of-page answers are not counted | **1** |

- **Upper bound, for the two lists compared in order: 254 of 5,129 steps.** Each of those steps had one message, so the split by the gap between a step's first two messages has one bucket. No step is missing or recorded only by a later utterance. A dropped line that the read-through would have skipped as a repeat looks the same as the skip, so all 254 skips are in the bound. It is a bound, not an estimate.
- The one sweep step not recorded is an `h` about a second into a capture's window that reads the previous page's heading, so that capture's lists cannot hold it. The sweeps give **no bound**: a lost line that another step also said cannot be seen.
- The comparison is fuzzy (a 0.85 ratio, or a shared prefix of 12 characters), and arrow symbols are spelled as the record spells them (`←` is `left arrow`).
- **What is not compared:** 3,404 of 12,054 spoken key steps are in none of the three rows. They include Tab (2,069), Enter and `NVDA+F5`, whose speech is in no list read here, and about 1,200 others: `NVDA+t`, `control+home`, `control+end`, NVDA+Tab outside the walk, other downArrows and end-of-page answers.
- **Where two `speak` messages could have shared a chunk:** 50 steps had their first two within 5 ms by NVDA's log times (16 Tab, 11 Enter, 23 `NVDA+F5`), none of them in a compared list. The log times are not Node's socket reads, and it does not hold `cancel` messages: a `cancel` sharing a chunk with a `speak` would drop it too, so a step with one message is not safe by that alone.

The gap between a step's first two messages, for all 12,054 spoken steps, is in `all_key_steps`.

## B. Attribution by cause against attribution by timing

A11-794's recorded streams, its 9 captures (5,915 key steps), `measure/attribution.py`, `measure/results/attribution.json`. "Cause" here is the add-on's trigger, with the caveat above.

- **By time:** an utterance belongs to the key before it, until the next action starts (guidepup's Control press). Later speech is eaten by the stop-reading loop.
- **By cause:** speech triggered to a key belongs to that key. Event speech belongs to this step if its key waits for browser events (Tab, Enter, Space, typing, page load), else to the step before if that one does, else to no step.

| kind of key | steps | utterances | to another step by cause | in none by cause | eaten by time, kept by cause | steps whose set changes | end at the marker: first `settled` | end at the marker: by trigger |
|---|---|---|---|---|---|---|---|---|
| arrows | 1,613 | 1,613 | 0 | 0 | 0 | 0 | 37 | 1,613 |
| letters | 1,775 | 1,772 | 0 | 5 | 0 | 4 | 23 | 1,771 |
| NVDA commands | 1,472 | 1,334 | 0 | 7 | 0 | 3 | 163 | 1,469 |
| Tab and Shift+Tab | 1,004 | 1,013 | 0 | 0 | 0 | 0 | 25 | 0 (waits for events) |
| Enter and Space | 23 | 38 | 0 | 0 | 0 | 0 | 0 | 0 (waits for events) |
| page load (`NVDA+F5`) | 28 | 74 | 0 | 0 | 12 | 2 | 0 | 0 (waits for events) |
| typed text | 0 | | | | | | | |

- The 12 utterances outside any step by cause are event speech during a letter or an NVDA command, for example a `Start, toggle button` announced during `k`.
- The 12 eaten by time are `NVDA+F5` announcements ("Loading complete", the document's title) that arrive after the next action has begun.
- **Limits.** A Tab's late event that lands in the *next Tab* cannot be told from that Tab's own without the object's identity, so "to another step" is a lower bound. guidepup sent its next key only after the first utterance, so these streams show less late speech than a driver that does not wait. No capture here types text. Some Enter steps load a page ("Loading page", "Loading complete", then the title, trigger `unknown`); they are counted under Enter and Space, not page load.

## What step 5 and step 6 take from this

- **The marker must be queued by the add-on behind the script** and reported as its own event, as step 5 says. `settled` cannot stand in for it.
- **Tab's wait window** cannot be taken from these counts alone: step 6's table names "step 1's counts", and the lateness per window is already in `docs/spike-report.md` and `docs/client-drive-report.md`.

## Running it

The raw logs, streams and captures stay on the agents host, under `~/.local/state/atomaut/tickets/<key>/evidence`. Each script takes under a minute.

```sh
T=~/.local/state/atomaut/tickets
python3 -I measure/lost_speech.py --set $T/A11-794/evidence/fetched $T/A11-794/evidence/logs794 \
    --set $T/A11-790/evidence/witness $T/A11-790/evidence/logs --out measure/results/lost_speech.json
python3 -I measure/attribution.py --logs $T/A11-794/evidence/logs794 --jobs $T/A11-794/evidence/fetched --out measure/results/attribution.json
```
