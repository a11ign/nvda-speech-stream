# Eight held pages again, with our NVDA on worker 0.30.25 (A11-1033)

## Design, committed before the first job

This part is not edited after the first job. The design file is `measure/results/held_pages_eight_design.json`.

- **Release: 0.30.25, exactly.** It is the first release with both `screenreader-worker` #230 and #232, so it is the smallest
  step from the 0.30.21 of guidepup's captures. The core is one commit on A11-1005's trial commit that changes only the worker.
- **Our NVDA:** the build of A11-1005, run 51856297007. **The body:** A11-1005's, unchanged.
- **Pages, two captures of ours each, one a job, each page on one box.** `a11y-worker-14`: 18128, 18129, 18122, 18157.
  `a11y-worker-16`: 18176, 18114, 18123, 18158. Every page's first capture comes before any page's second.
- **guidepup:** A11-1005's captures of these pages, named by job id in the design file (the void one among them). Not
  captured again.
- **Judge:** A11-1005's `own_clock.py` and `forty_pages.py readers`, unchanged. It compares two readers only within one box,
  so `eight_pages.py join` copies the fetched jobs and names one box in the copies' manifests, keeping the real one as
  `capturedOn`.
- **A second try:** a void or failed capture gets one, on the same box. A capture of ours with no document or a hidden page
  gets none and is `no match`. Nothing is submitted that cannot end within 55 minutes of the first capture's start.
- **`announced`, for each page:** `same` when every value ours gave is one guidepup gave on the page. Where a line differs,
  the answer says whether guidepup's own two also differ there.
- **A11-1012#1** (18114, 18122, 18123, 18157, 18176): holds for a page when `announced` is `same`. It passes when all five
  hold.
- **A11-1012#2:** passes when the saving over those five pages is above 35%: one minus ours' seconds over guidepup's, over
  pairs.
- **A11-1013#1:** for each of 18128 (a count of suggestions in `focusReveal.revealedNames`), 18129 ("content info landmark"
  in `structure.links`) and 18158 ("clickable" in the transcript's first line), whether each capture of ours has it. It
  passes when all of them do. A11-1013 traced 18158's to a page reload, not to our reader, so each 18158 capture records
  whether the page was reloaded (`documentReplaced`).
- **18128's `announced`** cannot be compared where guidepup's probe was skipped at its deadline.
