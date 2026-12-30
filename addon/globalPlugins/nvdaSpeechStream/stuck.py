"""Where NVDA's threads are while its main thread leaves a client's ping unanswered (A11-933).

NVDA's watchdog watches the main thread only inside a core pump, so a main thread that is held outside one is neither told nor freed. A ping
is answered by the main thread alone: one that has waited STUCK_SECONDS has every thread's stack written to a file, by the add-on's own thread.
Between two pings nothing of NVDA is read: a watch that read its queues every 10 ms was never on a box when the freeze came.
"""
import os
import tempfile
import time

STUCK_SECONDS = 1.5
MOST_LISTINGS = 4
PATH = os.path.join(tempfile.gettempdir(), "nvda-stuck.log")


class PingWatch:
    def __init__(self, clock=time.monotonic, tell=None):
        self._clock = clock
        self._tell = tell or write_stacks
        self._asked = None  # when the oldest ping still unanswered came
        self._told = 0

    def asked(self):
        if self._asked is None:
            self._asked, self._told = self._clock(), 0

    def answered(self):
        self._asked = None

    def poll(self):
        asked = self._asked
        if asked is None or self._told >= MOST_LISTINGS:
            return
        waited = self._clock() - asked
        if waited > STUCK_SECONDS * (self._told + 1):
            self._told += 1
            self._tell(waited)


def write_stacks(seconds):
    import core
    import logHandler
    import watchdog

    pump = getattr(core, "_pump", None)
    state = f"pumping={getattr(pump, 'isPumping', None)} pending={getattr(pump, 'pending', None)} recovering={watchdog.isAttemptingRecovery} coreAlive={watchdog._isAlive()} asleep={watchdog.isCoreAsleep()}"
    with open(PATH, "a", encoding="utf-8") as file:
        file.write(f"=== {time.strftime('%H:%M:%S')} pid {os.getpid()} main thread {core.mainThreadId} ping unanswered {seconds:.1f} s {state}\n")
        file.write(logHandler.getFormattedStacksForAllThreads() + "\n")
