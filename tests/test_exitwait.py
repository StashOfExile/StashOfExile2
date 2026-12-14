"""The app ends after its window closes, even when a library's thread is still running. On 11 Dec, 3.4.6's tray
icon thread kept the process alive for 15 hours after Quit."""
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


class LastSaves(unittest.TestCase):
    """Owner, 14 Dec: settings, the log and the board batch are saved before the forced exit."""

    def test_saves_run_first_in_order_and_one_failing_skips_none(self):
        done, exits = [], []

        def boom():
            done.append("log")
            raise OSError("disk")
        EW.finish(wait=0, threads=[], exit_=lambda c: exits.append((c, list(done))),
                  saves=(lambda: done.append("settings"), boom, lambda: done.append("more")))
        self.assertEqual(exits, [(0, ["settings", "log", "more"])], "every save ran before the exit")

    def test_the_board_batch_is_waited_for_though_it_is_a_daemon_thread(self):
        sent = threading.Event()
        t = threading.Thread(target=lambda: (time.sleep(0.3), sent.set()), daemon=True, name="board batch")
        t.start()
        exits = []
        left = EW.finish(wait=3, threads=[], must=(t, None), exit_=exits.append)
        self.assertTrue(sent.is_set(), "the batch finished before the exit")
        self.assertEqual((left, exits), ([], [0]))

    def test_a_board_batch_that_hangs_is_named_and_the_app_still_ends(self):
        stop = threading.Event()
        t = threading.Thread(target=stop.wait, daemon=True, name="board batch")
        t.start()
        try:
            notes, exits = [], []
            left = EW.finish(wait=0.3, threads=[], must=(t,), exit_=exits.append, note=notes.append)
            self.assertEqual((left, notes, exits), (["board batch"], [["board batch"]], [0]))
        finally:
            stop.set()

    def test_in_a_real_process_the_files_are_written_before_it_ends(self):
        d = tempfile.mkdtemp(prefix="soe2-exit-")
        code = textwrap.dedent("""
            import threading, sys, os, time
            sys.path.insert(0, %r)
            from soe2.core import exitwait as EW
            d = %r
            def write(name):
                with open(os.path.join(d, name), "w") as f:
                    f.write("saved")
            batch = threading.Thread(target=lambda: (time.sleep(0.4), write("board_batch.json")), daemon=True)
            batch.start()
            threading.Thread(target=threading.Event().wait, name="tray loop").start()
            EW.finish(wait=2, saves=(lambda: write("settings.json"), lambda: write("app_log.txt")), must=(batch,))
        """ % (ROOT, d))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        for name in ("settings.json", "app_log.txt", "board_batch.json"):
            with open(os.path.join(d, name)) as f:
                self.assertEqual(f.read(), "saved", name)

    def test_the_last_settings_save_keeps_a_restore_in_progress(self):
        from soe2 import app as A
        saved = []
        real = A.save_json
        A.save_json = lambda name, data: saved.append((name, data)) or True
        try:
            me = type("Me", (), {})()
            A.App.last_settings_save(me)
            me.restore_settings = {"theme": "from the backup"}
            A.App.last_settings_save(me)
        finally:
            A.save_json = real
        self.assertEqual(saved[0], ("settings.json", A.SETTINGS))
        self.assertEqual(saved[1], ("settings.json", {"theme": "from the backup"}))


class Wired(unittest.TestCase):
    def test_the_app_ends_after_its_window_loop(self):
        with open(os.path.join(ROOT, "soe2", "app.py"), encoding="utf-8") as f:
            src = f.read()
        main = src[src.index("\ndef main("):]
        after = main[main.index("    root.mainloop()\n") + len("    root.mainloop()\n"):]
        code = [ln.strip() for ln in after.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        self.assertEqual(code[:2], ["from .core import exitwait", code[1]])
        self.assertTrue(code[1].startswith("exitwait.finish(saves=(app.last_settings_save,"), code[1])
        call = after[:after.index("\n\n")] if "\n\n" in after else after
        self.assertIn('buglog.record("debug", "app ended")', call, "the log's last line")
        self.assertIn('must=(getattr(app, "board_batch", None),)', call, "the board batch")
        close = src[src.index("    def on_close(self):"):src.index("SPLASH = [None]")]
        self.assertIn('name="board batch"', close)
        self.assertIn("self.board_batch = t", close)
        self.assertLess(close.index('save_json("settings.json", SETTINGS)'), close.index("self.root.destroy()"))


if __name__ == "__main__":
    unittest.main()
