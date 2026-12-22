"""Owner, 16 Dec 2026: the session popup says the game closed or crashed only when this app run saw the game.
A session kept from the last run, with the game never seen, asks "Your last session is still open. End it?"."""
import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-gameask-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402 - the app starts offline
offline.on()


class GameAsk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass

    def setUp(self):
        from soe2 import tracker as TR
        self.toasts = []
        self.s = TR.Session(now=1000.0)
        self.app.tk_session = self.s
        self.app.tk_game = None
        self.p = mock.patch.object(self.app, "app_toast", lambda text, *a, **k: self.toasts.append(text))
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.app._tk_strip_close()
        self.app.tk_session = None

    def strip(self):
        return self.app.tk_strip_lbl.cget("text")

    def buttons(self):
        return [(w.cget("text"), str(w.cget("style"))) for w in self.app.tk_strip_btns.winfo_children()]

    def test_never_seen_says_the_session_is_still_open(self):
        self.s.fresh = False                                 # kept from the last time the app ran
        a = self.app
        self.assertEqual(a.tracker_game_watch(now=2000.0, is_open=False), "waiting")
        self.assertEqual(a.tracker_game_watch(now=2000.0 + a.RESTORED_GRACE + 1, is_open=False), "ask")
        self.assertEqual(self.strip(), "Your last session is still open. End it?")
        self.assertEqual(self.toasts, ["Your last session is still open. End it?"])
        self.assertNotIn("crashed", self.toasts[0])

    def test_seen_then_closed_says_closed_or_crashed(self):
        self.s.fresh = True
        a = self.app
        self.assertEqual(a.tracker_game_watch(now=2000.0, is_open=True), "open")
        a.tracker_game_watch(now=2010.0, is_open=False)
        self.assertEqual(a.tracker_game_watch(now=2010.0 + a.GAME_GONE_SECS + 1, is_open=False), "ask")
        self.assertEqual(self.strip(), "Path of Exile 2 closed or crashed. End this session?")
        self.assertIn("closed or crashed", self.toasts[0])

    def late(self, ask=True):
        """The question asked, and its timer run out."""
        a = self.app
        with mock.patch.object(a, "ASK_SECS", 0.05), mock.patch("soe2.tracker_page.buglog.record") as rec:
            with mock.patch.object(a.root, "after", side_effect=lambda ms, fn=None, *r: self.real(int(ms), fn, *r)):
                a.tracker_game_ask(seen=False)
            end = time.time() + 1
            while time.time() < end and a.tk_game_ask_job:
                a.root.update()
                time.sleep(0.01)
        return rec

    def test_no_answer_keeps_the_session_and_closes_both_places(self):
        """Worm, 22 Dec 2026: "we need a timeout for this so it doesn't stay up forever"."""
        self.real = self.app.root.after
        self.app.tk_game = {"seen": True, "restored": True}
        self.assertEqual(self.app.ASK_SECS, 600, "10 minutes")
        rec = self.late()
        self.assertIsNone(self.s.ended, "nothing ends")
        self.assertIs(self.app.tk_session, self.s)
        self.assertEqual(self.app.tk_strip.winfo_manager(), "", "the Session page's strip is gone too")
        lines = [c for c in rec.call_args_list if c.args[1] == "Session card"]
        self.assertEqual(len(lines), 1, "one log line")

    def test_an_answer_or_the_game_coming_back_stops_the_timer(self):
        a = self.app
        a.tracker_game_ask(seen=False)
        self.assertTrue(a.tk_game_ask_job)
        a.tracker_game_keep()
        self.assertIsNone(a.tk_game_ask_job)
        self.s.fresh = False
        a.tk_game = None
        a.tracker_game_watch(now=2000.0, is_open=False)
        self.assertEqual(a.tracker_game_watch(now=2000.0 + a.RESTORED_GRACE + 1, is_open=False), "ask")
        self.assertTrue(a.tk_game_ask_job)
        a.tracker_game_watch(now=2100.0, is_open=True)
        self.assertIsNone(a.tk_game_ask_job, "a running session is not paused later by an old question")
        self.assertEqual(a.tk_strip.winfo_manager(), "")

    def test_end_session_is_the_first_big_button(self):
        self.app.tracker_game_ask(seen=False)
        self.assertEqual(self.buttons()[0], ("End session", "Primary.TButton"))
        self.assertEqual(self.buttons()[1][0], "Keep it going")


if __name__ == "__main__":
    unittest.main()
