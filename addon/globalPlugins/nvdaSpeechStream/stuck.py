"""TRIAL ONLY (A11-933): where NVDA's threads are while its main thread runs nothing.

NVDA's watchdog watches the main thread only inside a core pump, and says what it sees in a log whose level is OFF on the boxes. This runs
on the add-on's own thread: work queued for the main thread that has waited STUCK_SECONDS has every thread's stack written to a file of its own.
"""
import os
import tempfile
import time

STUCK_SECONDS = 5
MOST_LISTINGS = 4
PATH = os.path.join(tempfile.gettempdir(), "nvda-stuck.log")


class MainThreadWatch:
    def __init__(self, waiting):
        self._waiting = waiting  # whether anything waits for the main thread, or runs there and has not ended
        self._since = None
        self._told = 0

    def poll(self):
        if not self._waiting():
            self._since, self._told = None, 0
            return
        now = time.monotonic()
        if self._since is None:
            self._since = now
        elif self._told < MOST_LISTINGS and now - self._since > STUCK_SECONDS * (self._told + 1):
            self._told += 1
            self._tell(now - self._since)

    def _tell(self, seconds):
        import core
        import logHandler
        import watchdog

        pump = getattr(core, "_pump", None)
        state = f"pumping={getattr(pump, 'isPumping', None)} pending={getattr(pump, 'pending', None)} recovering={watchdog.isAttemptingRecovery} coreAlive={watchdog._isAlive()}"
        with open(PATH, "a", encoding="utf-8") as file:
            file.write(f"=== {time.strftime('%H:%M:%S')} pid {os.getpid()} main thread {core.mainThreadId} stuck {seconds:.1f} s {state}\n")
            file.write(logHandler.getFormattedStacksForAllThreads() + "\n")
