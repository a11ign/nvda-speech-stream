"""Python's garbage collector runs on NVDA's main thread and on no other (A11-933).

Python collects on whichever thread allocates when a count is passed. In NVDA that can be the thread that serves a call from the browser, such as
`nvdaControllerInternal_vbufChangeNotify`: the browser's own thread waits for that call to return. A COM pointer the collector frees there is
released with a call back into that same waiting thread, which never answers: the browser is frozen, and NVDA's main thread with it at its next
question. The automatic run is therefore off, and the same counts are looked at by the add-on's poll, which asks the main thread to collect.
"""
import gc


class MainThreadCollector:
    def __init__(self, on_main, collector=gc):
        self._on_main = on_main  # on_main(func): runs func on NVDA's main thread, later
        self._gc = collector
        self._asked = False

    def start(self):
        self._gc.disable()

    def stop(self):
        self._gc.enable()

    def poll(self):
        """On any thread: it reads two small tuples and frees nothing itself."""
        if not self._asked and self._gc.get_count()[0] > self._gc.get_threshold()[0]:
            self._asked = True
            self._on_main(self._collect)

    def _collect(self):
        try:
            self._gc.collect(self._generation())
        finally:
            self._asked = False

    def _generation(self):
        """The oldest generation whose count is passed, as Python's own automatic run chooses it."""
        counts, thresholds = self._gc.get_count(), self._gc.get_threshold()
        return next((generation for generation in (2, 1) if counts[generation] > thresholds[generation]), 0)
