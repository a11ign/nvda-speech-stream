"""Whether NVDA's buffer text changed during the read-through of each recording capture (A11-966).

    python3 -I measure/twenty_pages/recordings.py DIR

DIR holds fetched fleet jobs of captures made with the recording build. The read is from its first `downarrow` to its 50th
line. Only changes of the text count: an update that left the text the same is not one. Prints page, job and the count; no
page text.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import repeat_comparison
import timed_comparison

READ_KEY, LINES = "downarrow", 50


def record_of(capture):
    """The add-on's record of one capture, or None."""
    return next((mark for mark in capture.get("diagnostics") or [] if mark.get("event") == "ownNvdaRecord"), None)


def read_utterances(record):
    """[(step's index, utterance)] from the first read key to the 50th, speech that came late within them included."""
    steps = record.get("steps") or []
    reads = [index for index, step in enumerate(steps) if step.get("key") == READ_KEY][:LINES]
    if not reads:
        return []
    said = [(index, one) for index in range(reads[0], reads[-1] + 1) for one in steps[index].get("utterances") or []]
    said += [(one["afterStep"], one) for one in record.get("late") or [] if reads[0] <= one.get("afterStep", -1) <= reads[-1]]
    return sorted(said, key=lambda pair: pair[0])


def buffer_of(utterance):
    return (utterance.get("from") or {}).get("buffer") or {}


def text_changes(record):
    """How many times the buffer's text changed during the read, or None when the record holds no read of a buffer."""
    buffers = [buffer_of(one) for _, one in read_utterances(record or {})]
    if not any("aroundCounts" in buffer for buffer in buffers):
        return None
    return sum(len(buffer.get("around") or []) + sum((buffer.get("aroundCounts") or {}).get(kind, 0) for kind in ("repeated", "omitted"))
               for buffer in buffers)


def changes_by_capture(jobs_dir):
    """[(page, job, changes)] in order of submission."""
    return [(timed_comparison.page_of(entry["page"]), manifest["job"],
             text_changes(record_of(timed_comparison.record_of(job_dir, entry))))
            for manifest, job_dir in repeat_comparison.manifests_of(jobs_dir) for entry in manifest["captures"]]


if __name__ == "__main__":
    for row in changes_by_capture(sys.argv[1]):
        print(*row)
