"""The app ends after its window closes, even when a library's thread is still running (3.4.6, 11 Dec: the tray
icon's thread kept the process alive for 15 hours after Quit)."""
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2.core import exitwait as EW  # noqa: E402  the test home is set first

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Finish(unittest.TestCase):
    def test_a_stuck_thread_no_longer_keeps_the_process(self):
        """The 11 Dec hang, in a real process: a non-daemon thread waiting forever, like pystray's message loop."""
        code = textwrap.dedent("""
            import threading, sys
            sys.path.insert(0, %r)
            from soe2.core import exitwait as EW
            threading.Thread(target=threading.Event().wait, name="tray loop").start()
            EW.finish(wait=0.3, note=lambda names: print("still running:", names, flush=True))
        """ % ROOT)
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("still running: ['tray loop']", r.stdout)
        self.assertLess(time.monotonic() - t0, 20)

    def test_without_the_fix_the_process_would_hang(self):
        """The same thread with no finish(): the process is still there after 3 s."""
        code = "import threading; threading.Thread(target=threading.Event().wait).start()"
        p = subprocess.Popen([sys.executable, "-c", code])
        try:
            with self.assertRaises(subprocess.TimeoutExpired):
                p.wait(timeout=3)
        finally:
            p.kill()
            p.wait()

    def test_threads_that_end_are_waited_for(self):
        done = threading.Event()
        t = threading.Thread(target=lambda: (time.sleep(0.2), done.set()), name="saving")
        t.start()
        exits, notes = [], []
        left = EW.finish(wait=2, exit_=exits.append, note=notes.append)
        self.assertTrue(done.is_set(), "it waited for the thread to end")
        self.assertEqual((left, notes, exits), ([], [], [0]))

    def test_gives_up_after_wait(self):
        stop = threading.Event()
        t = threading.Thread(target=stop.wait, name="stuck")
        t.start()
        try:
            exits, notes = [], []
            t0 = time.monotonic()
            left = EW.finish(wait=0.3, exit_=exits.append, note=notes.append)
            self.assertLess(time.monotonic() - t0, 2)
            self.assertIn("stuck", left)
            self.assertEqual(notes, [left])
            self.assertEqual(exits, [0])
        finally:
            stop.set()
            t.join()

    def test_daemon_and_main_threads_do_not_count(self):
        stop = threading.Event()
        t = threading.Thread(target=stop.wait, name="daemon one", daemon=True)
        t.start()
        try:
            self.assertNotIn("daemon one", EW.lingering())
            self.assertNotIn(threading.main_thread().name, EW.lingering())
        finally:
            stop.set()

    def test_a_failing_note_still_ends(self):
        exits = []
        EW.finish(wait=0, threads=[], exit_=exits.append, note=lambda n: 1 / 0)
        self.assertEqual(exits, [0])


class Wired(unittest.TestCase):
    def test_the_app_ends_after_its_window_loop(self):
        with open(os.path.join(ROOT, "soe2", "app.py"), encoding="utf-8") as f:
            src = f.read()
        main = src[src.index("\ndef main("):]
        after = main[main.index("    root.mainloop()\n") + len("    root.mainloop()\n"):]
        code = [ln.strip() for ln in after.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        self.assertEqual(code[:2], ["from .core import exitwait", code[1]])
        self.assertTrue(code[1].startswith("exitwait.finish("), code[1])


if __name__ == "__main__":
    unittest.main()
