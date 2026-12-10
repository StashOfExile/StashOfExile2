"""The app froze on Windows: the main thread waited over a minute on the rate limiter's lock in Limiter.state while a
search thread held it. File writes and log writes happen outside that lock now, and the window's reads give up
after a short wait and use the last known state. The freeze watchdog also writes every other thread's stack.

No window, no network: the limiter and the watchdog are driven directly.

    python3.12 -m unittest tests.test_limiter_no_freeze"""
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-limfreeze-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import net, hangwatch                          # noqa: E402

SLOW = 1.5        # how long a stuck file write lasts in these tests
QUICK = 0.4       # the most the main thread may wait


def fresh():
    lim = net.Limiter()
    lim.blocked_until = lim.cooldown_until = 0.0
    lim.hits = {k: [] for k in lim.hits}
    lim.last = {k: 0.0 for k in lim.last}
    lim.saved_at = 0.0
    return lim


class SlowWritesDontBlockState(unittest.TestCase):
    def _timed_state(self, lim, started):
        self.assertTrue(started.wait(3), "the slow write never started")
        t0 = time.time()
        st = lim.state()
        return time.time() - t0, st

    def test_slow_save_in_acquire(self):
        lim = fresh()
        started, saved = threading.Event(), []

        def slow_save(name, data):
            started.set()
            time.sleep(SLOW)
            saved.append((name, data))
            return True
        with mock.patch.object(net, "save_json", slow_save):
            th = threading.Thread(target=lim.acquire, args=("other",), daemon=True)
            th.start()
            took, st = self._timed_state(lim, started)
            th.join(5)
        self.assertLess(took, QUICK, f"state waited {took:.2f} s on a file write")
        self.assertEqual(st["blocked"], 0)
        self.assertEqual(len(lim.hits["other"]), 1, "the request is still reserved")
        self.assertEqual(saved[0][0], "rate_state.json")
        self.assertEqual(len(saved[0][1]["hits"]["other"]), 1, "the saved file has the new request")

    def test_slow_log_in_update(self):
        lim = fresh()
        started = threading.Event()

        def slow_log(text):
            started.set()
            time.sleep(SLOW)
        hd = {"X-Rate-Limit-Rules": "Ip", "X-Rate-Limit-Ip": "5:10:60,15:60:300",
              "X-Rate-Limit-Ip-State": "1:10:0,1:60:0"}
        with mock.patch.object(net, "rl_log", slow_log):
            th = threading.Thread(target=lim.update, args=("search", hd), daemon=True)
            th.start()
            took, _st = self._timed_state(lim, started)
            th.join(5)
        self.assertLess(took, QUICK, f"state waited {took:.2f} s on a log write")
        self.assertEqual([tuple(r[:2]) for r in lim.rules["search"]], [(5, 10), (15, 60)], "the new limits are learned")

    def test_slow_save_after_penalty(self):
        lim = fresh()
        started = threading.Event()

        def slow_save(name, data):
            started.set()
            time.sleep(SLOW)
            return True
        with mock.patch.object(net, "save_json", slow_save):
            th = threading.Thread(target=lim.penalized, args=(60, "search"), daemon=True)
            th.start()
            took, st = self._timed_state(lim, started)
            th.join(5)
        self.assertLess(took, QUICK)
        self.assertGreater(st["blocked"], 55, "the 429 block shows while the file is written")


class StateFallsBackWhenLockHeld(unittest.TestCase):
    def test_held_lock_gives_last_known_state(self):
        lim = fresh()
        lim.blocked_until = time.time() + 120
        first = lim.state()
        self.assertGreater(first["blocked"], 100)
        held, release = threading.Event(), threading.Event()

        def hold():
            with lim.lock:
                held.set()
                release.wait(5)
        th = threading.Thread(target=hold, daemon=True)
        th.start()
        self.assertTrue(held.wait(3))
        try:
            t0 = time.time()
            st = lim.state()
            use = lim.usage("search")
            own = lim.own_use("search")
            took = time.time() - t0
        finally:
            release.set()
            th.join(5)
        self.assertLess(took, QUICK * 2, f"the window's reads waited {took:.2f} s on a held lock")
        self.assertGreater(st["blocked"], 100, "the last known block still counts down")
        self.assertIsInstance(use, list)
        self.assertEqual(len(own), 2)

    def test_acquire_rules_unchanged(self):
        """A block still stops a search, and pacing still waits: the same rules as before."""
        lim = fresh()
        lim.blocked_until = time.time() + 30
        with mock.patch.object(net, "save_json", lambda n, d: True):
            with self.assertRaises(net.RateLimited):
                lim.acquire("search")
        self.assertEqual(lim.hits["search"], [])


class WatchdogListsOtherThreads(unittest.TestCase):
    def test_other_threads_in_report(self):
        park = threading.Event()

        def parked_in_a_named_place():
            park.wait(5)
        th = threading.Thread(target=parked_in_a_named_place, daemon=True, name="worker-x")
        th.start()
        time.sleep(0.1)
        try:
            lines = hangwatch.other_threads(threading.main_thread().ident)
        finally:
            park.set()
            th.join(5)
        text = "\n".join(lines)
        self.assertIn("worker-x", text)
        self.assertIn("test_limiter_no_freeze.py:parked_in_a_named_place:", text)
        self.assertNotIn(os.sep + "tests" + os.sep, text, "file names only, never folders")
        self.assertNotIn("Thread MainThread", text, "the main thread is in the samples already")

    def test_watch_writes_other_threads(self):
        """The report the watchdog writes has the other threads' stacks."""
        out = os.path.join(HOME, "hang_test.txt")
        logged = []
        st = dict(hangwatch._ST)
        hangwatch._ST.update(tick=time.time() - 30, written=0.0, steps=[])
        calls = {"n": 0}
        real_sleep = time.sleep
        park = threading.Event()
        th = threading.Thread(target=park.wait, args=(5,), daemon=True, name="holder")
        th.start()

        def fast_sleep(s):
            calls["n"] += 1
            if calls["n"] > 5:
                raise SystemExit
            real_sleep(0.01)
        try:
            with mock.patch.object(hangwatch.time, "sleep", fast_sleep), \
                    mock.patch.object(hangwatch, "_log", lambda k, w, t: logged.append(t)):
                with self.assertRaises(SystemExit):
                    hangwatch._watch(threading.main_thread().ident, out, "test")
        finally:
            park.set()
            th.join(5)
            hangwatch._ST.clear()
            hangwatch._ST.update(st)
        text = open(out, encoding="utf-8").read()
        self.assertIn("Other threads:", text)
        self.assertIn("Thread holder:", text)
        self.assertIn("Sample 1", text)
        self.assertTrue(logged and "Other threads:" in logged[0])


if __name__ == "__main__":
    unittest.main()
