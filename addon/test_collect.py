"""The garbage collector on NVDA's main thread alone (A11-933)."""
import gc
import importlib.util
import threading
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("nvda_collect", Path(__file__).resolve().parent / "globalPlugins" / "nvdaSpeechStream" / "collect.py")
collect = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(collect)


class Counts:
    def __init__(self, *counts):
        self.counts, self.collected, self.long_lived = counts, [], 100

    def get_count(self):
        return self.counts

    def get_threshold(self):
        return (2000, 10, 10)

    def get_objects(self, generation):
        return [None] * self.long_lived

    def collect(self, generation):
        self.collected.append(generation)


class TheChoice(unittest.TestCase):
    def test_nothing_is_asked_below_the_count_and_once_above_it_until_it_has_run(self):
        counts, queue = Counts(2000, 0, 0), []
        collector = collect.MainThreadCollector(queue.append, counts)
        collector.poll()
        self.assertEqual(queue, [])
        counts.counts = (2001, 0, 0)
        collector.poll()
        collector.poll()
        self.assertEqual((len(queue), counts.collected), (1, []))
        queue.pop()()
        collector.poll()
        self.assertEqual((len(queue), counts.collected), (1, [0]))

    def test_the_oldest_generation_that_is_due_is_collected(self):
        for given, generation in (((2001, 10, 10), 0), ((2001, 11, 10), 1), ((2001, 11, 11), 2), ((2001, 3, 11), 2)):
            counts = Counts(*given)
            collect.MainThreadCollector(lambda func: func(), counts).poll()
            self.assertEqual(counts.collected, [generation], given)

    def test_a_full_collection_waits_until_a_quarter_more_objects_live_long(self):
        counts = Counts(2001, 11, 11)
        collector = collect.MainThreadCollector(lambda func: func(), counts)
        for long_lived in (100, 124, 125, 126):
            counts.long_lived = long_lived
            collector.poll()
        self.assertEqual(counts.collected, [2, 1, 2, 1])


class Released:
    """A cycle, as a freed COM pointer sits in one: only the collector finds it, and `__del__` says on which thread."""
    threads = []

    def __init__(self):
        self.me = self

    def __del__(self):
        Released.threads.append(threading.current_thread().name)


class TheThread(unittest.TestCase):
    def setUp(self):
        self.addCleanup(gc.enable)
        gc.collect()
        Released.threads = []

    def freed_by(self, collector):
        """The threads that free a thousand cycles, while a second thread allocates as one that serves the browser does."""
        for _ in range(1000):
            Released()

        def serve():
            kept = [[] for _ in range(50_000)]
            if collector:
                collector.poll()
            return kept

        thread = threading.Thread(target=serve, name="serves the browser")
        thread.start()
        thread.join()
        return set(Released.threads)

    def test_python_alone_frees_on_the_thread_that_serves_the_browser(self):
        self.assertIn("serves the browser", self.freed_by(None))

    def test_with_the_collector_only_the_main_thread_frees(self):
        queue = []
        collector = collect.MainThreadCollector(queue.append)
        collector.start()
        self.assertEqual(self.freed_by(collector), set())
        self.assertEqual(len(queue), 1)
        queue.pop()()
        self.assertEqual((set(Released.threads), len(Released.threads)), ({threading.current_thread().name}, 1000))
        collector.stop()
        self.assertTrue(gc.isenabled())


if __name__ == "__main__":
    unittest.main()
