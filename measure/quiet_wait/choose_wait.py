"""The two numbers of the wait for a quiet buffer (A11-969), from the recordings already held, by the rules of the ticket's plan.

    python3 -I measure/quiet_wait/choose_wait.py --jobs DIR [--jobs DIR ...] --out measure/results/quiet_wait_choice.json

Each DIR holds fetched fleet jobs; the captures of ours with a record of the buffer are used. Times are seconds from the
buffer refresh (NVDA+F5), and a change is an update of the refreshed document's buffer, the text changed or not.

The wait simulated starts at the refresh and ends when nothing has changed for the quiet time, or at the ceiling. The read
that follows is taken to need as long after it as the recording's 50th line needed after the refresh. The rules: the quiet
time is the first whole second past the latest first change seen on the page recorded most often; the ceiling is that change
plus one quiet time, rounded up. --out holds job IDs, pages and times: no page text.
"""

import argparse
import collections
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "twenty_pages"))
import recordings
import repeat_comparison
import timed_comparison

REFRESH_KEY = "nvda+f5"
# The port the broken 18182 was served on for its recordings, and the page it is.
SERVED_AS = {"19800": "18182"}
# (quiet seconds, ceiling seconds) shown beside the chosen two.
SHOWN = ((0.5, 5), (1, 5), (3, 12), (4, 12), (6, 12), (6, 15))


def utterances(record):
    said = [one for step in record.get("steps") or [] for one in step.get("utterances") or []]
    return said + [one for one in record.get("late") or [] if "from" in one]


def refresh_of(record):
    """(the refreshed document, the time it was refreshed on the add-on's clock), or None when the read had no refresh.

    NVDA says something as it refreshes a buffer, and that speech holds the time. In focus mode it passes NVDA+F5 to the
    browser instead and says nothing: the page loads again, and the new document's first change stands for the refresh.
    """
    steps = record.get("steps") or []
    before = next((index for index, step in enumerate(steps) if step.get("key") == recordings.READ_KEY), len(steps))
    at = next((index for index, step in enumerate(steps[:before]) if step.get("key") == REFRESH_KEY), None)
    if at is None:
        return None
    said = [recordings.buffer_of(one) for one in steps[at].get("utterances") or []]
    refresh = next((buffer for buffer in said if buffer), None)
    if refresh:
        return refresh["document"], refresh["t"]
    later = [recordings.buffer_of(one) for step in steps[at + 1:] for one in step.get("utterances") or []]
    reloaded = next((buffer for buffer in later if buffer.get("since")), None)
    if reloaded is None:
        raise ValueError("a refresh that said nothing, and no change of a document after it to time it from")
    return reloaded["document"], reloaded["since"][0][0]


def recording_of(record):
    """{refreshed, changes, readSeconds, omitted} of one capture's record, or None when it recorded no buffer."""
    if not any(recordings.buffer_of(one) for one in utterances(record)):
        return None
    refresh = refresh_of(record)
    if refresh is None:
        return {"refreshed": False}
    document, zero = refresh
    buffers = [recordings.buffer_of(one) for one in utterances(record)]
    buffers = [buffer for buffer in buffers if buffer.get("document") == document]
    after = lambda t: round((t - zero) / 1000, 2)
    read = [recordings.buffer_of(one) for _, one in recordings.read_utterances(record)]
    return {
        "refreshed": True,
        "changes": sorted({after(t) for buffer in buffers for t, _ in buffer.get("since") or []}),
        "readSeconds": after(max(buffer["t"] for buffer in read if buffer)),
        "omitted": sum(buffer.get("omitted", 0) for buffer in buffers),
    }


def wait_for(changes, quiet, ceiling):
    """(seconds waited, "quiet" or "ceiling") for a buffer ready at 0 that changes at these times."""
    last = 0.0
    for change in changes:
        if change >= min(last + quiet, ceiling):
            break
        last = max(last, change)
    return (round(last + quiet, 2), "quiet") if last + quiet <= ceiling else (ceiling, "ceiling")


def row_of(rows, quiet, ceiling):
    """One line of the table: the mean wait, and the recordings whose buffer still changes during the read after it."""
    waits = [(row, wait_for(row["changes"], quiet, ceiling)) for row in rows]
    return {
        "quietSeconds": quiet, "ceilingSeconds": ceiling,
        "meanWaitSeconds": round(sum(waited for _, (waited, _) in waits) / len(waits), 2),
        "endedAtCeiling": sum(ended == "ceiling" for _, (_, ended) in waits),
        "stillChangingInTheRead": sum(any(waited < change <= waited + row["readSeconds"] for change in row["changes"])
                                      for row, (waited, _) in waits),
        "recordings": len(waits),
    }


def choose(rows):
    """The two numbers by the two rules, with the page and the change they rest on."""
    page = collections.Counter(row["page"] for row in rows).most_common(1)[0][0]
    firsts = [next((change for change in row["changes"] if change > 0), None) for row in rows if row["page"] == page]
    latest = max(first for first in firsts if first is not None)
    quiet = math.floor(latest) + 1
    return {"page": page, "latestFirstChangeSeconds": latest, "quietSeconds": quiet, "ceilingSeconds": math.ceil(latest + quiet)}


def recordings_of(jobs_dirs):
    found = {}
    for jobs_dir in jobs_dirs:
        for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir):
            for entry in manifest["captures"]:
                record = recordings.record_of(timed_comparison.record_of(job_dir, entry))
                one = record and recording_of(record)
                if one:
                    page = timed_comparison.page_of(entry["page"])
                    found[manifest["job"]] = {"job": manifest["job"], "page": SERVED_AS.get(page, page), **one}
    return sorted(found.values(), key=lambda row: (str(row["page"]), row["job"]))


def choice(held):
    refreshed = [row for row in held if row["refreshed"]]
    chosen = choose(refreshed)
    numbers = (chosen["quietSeconds"], chosen["ceilingSeconds"])
    return {
        "chosen": chosen,
        "table": [row_of(refreshed, *pair) for pair in sorted(set(SHOWN) | {numbers})],
        "recordings": [{**row, "wait": dict(zip(("seconds", "endedBy"), wait_for(row["changes"], *numbers)))}
                       if row["refreshed"] else row for row in held],
    }


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", required=True, action="append")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    result = choice(recordings_of(args.jobs))
    timed_comparison.write_json(args.out, result)
    print(result["chosen"])
    for row in result["table"]:
        print(row)


if __name__ == "__main__":
    main(sys.argv[1:])
