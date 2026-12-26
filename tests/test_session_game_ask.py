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

    def closed(self):
        """The game seen, then gone long enough to ask. It closed at 2010 on a session begun at 1000."""
        a = self.app
        self.s.fresh = True
        a.tracker_game_watch(now=2000.0, is_open=True)
        a.tracker_game_watch(now=2010.0, is_open=False)
        self.assertEqual(self.s.elapsed(2015.0), 1010.0, "the clock stops when the game goes, not when the card shows")
        self.assertEqual(a.tracker_game_watch(now=2030.0, is_open=False), "ask")

    def test_no_answer_closes_the_card_and_stays_paused(self):
        """Worm, 22 Dec 2026: "we need a timeout for this so it doesn't stay up forever"."""
        a = self.app
        self.assertEqual(a.ASK_SECS, 600, "10 minutes")
        with mock.patch.object(a, "ASK_SECS", 0), mock.patch("soe2.tracker_page.buglog.record") as rec:
            self.closed()
            end = time.time() + 2
            while time.time() < end and a.tk_game_ask_job:
                a.root.update()
                time.sleep(0.01)
        self.assertIsNone(a.tk_game_ask_job)
        self.assertIsNone(self.s.ended, "nothing ends")
        self.assertIs(a.tk_session, self.s)
        self.assertEqual(self.s.elapsed(9000.0), 1010.0, "still paused")
        self.assertEqual(a.tk_strip.winfo_manager(), "", "the Session page's strip is gone too")
        self.assertEqual(a.tk_pause_btn.cget("text"), "Resume")
        self.assertEqual(len([c for c in rec.call_args_list if c.args[1] == "Session card"]), 1, "one log line")
        self.assertEqual(a.tracker_game_watch(now=5000.0, is_open=False), "asked", "not asked again while it's closed")
        self.assertEqual(len(self.toasts), 1)
        self.assertEqual(a.tracker_game_watch(now=6000.0, is_open=True), "ask", "the game is back: once more")
        self.assertEqual(self.s.elapsed(9000.0), 1010.0, "only Resume starts it")
        self.assertEqual(a.tracker_game_watch(now=6005.0, is_open=True), "asked")
        self.assertEqual(len(self.toasts), 2)
        a.tracker_game_ask_late()
        self.assertEqual(a.tracker_game_watch(now=7000.0, is_open=True), "asked", "and then no more")
        self.assertEqual(len(self.toasts), 2)

    def test_the_game_coming_back_does_not_resume(self):
        a = self.app
        self.closed()
        self.assertEqual(a.tracker_game_watch(now=2100.0, is_open=True), "asked")
        self.assertIsNotNone(self.s.paused_at)
        a.tk_afk_paused = getattr(a, "tk_afk_paused", False)
        self.assertFalse(a.tk_afk_paused)

    def test_a_quick_restart_is_not_asked(self):
        a = self.app
        self.s.fresh = True
        a.tracker_game_watch(now=2000.0, is_open=True)
        a.tracker_game_watch(now=2010.0, is_open=False)
        self.assertEqual(a.tracker_game_watch(now=2020.0, is_open=True), "open")
        self.assertIsNone(self.s.paused_at)
        self.assertEqual(self.toasts, [])

    def test_resume_on_the_card_and_on_the_page_are_the_same(self):
        a = self.app
        for press in (a.tracker_game_resume, a.tracker_pause_toggle):
            self.s = a.tk_session = type(self.s)(now=1000.0)
            a.tk_game = None
            self.closed()
            press()
            self.assertIsNone(self.s.paused_at)
            self.assertIsNone(a.tk_game_ask_job)
            self.assertEqual(a.tk_strip.winfo_manager(), "")
            self.assertEqual(a.tk_pause_btn.cget("text"), "Pause")
            a.tracker_game_watch(now=2100.0, is_open=False)
            self.assertIsNone(self.s.paused_at, "not paused again until the game was seen and closed again")

    def test_resume_starts_the_clock_on_the_campaign_bar(self):
        """A140: the Campaign Bar shows the session's time, paused when the game closes and counting after Resume."""
        import types
        a, said = self.app, {}
        lab = types.SimpleNamespace(config=lambda text="", **k: said.__setitem__("t", text))
        self.s = a.tk_session = type(self.s)(now=time.time() - 100)
        self.s.pause(time.time())
        with mock.patch.object(a, "ov_camp_mode", lambda: True, create=True), mock.patch.object(a, "_ov_camp_built", True, create=True), \
                mock.patch.object(a, "tk_overlay", object(), create=True), mock.patch.object(a, "tk_ov_lbls", {"session": lab}, create=True):
            a.tracker_draw()
            self.assertEqual(said["t"], "1:40  (paused)")
            a.tracker_game_resume()
            a.tracker_draw()
            self.assertIn(said["t"], ("1:40", "1:41"))
            now = time.time()
            with mock.patch("soe2.tracker_page.time.time", lambda: now + 5):
                a.tracker_draw()
            self.assertIn(said["t"], ("1:45", "1:46"), "it counts")

    def test_end_session_is_the_first_big_button(self):
        self.app.tracker_game_ask(seen=False)
        self.assertEqual(self.buttons()[0], ("End session", "Primary.TButton"))
        self.assertEqual(self.buttons()[1][0], "Resume")

    def test_a_new_session_does_not_start_in_the_old_map_while_the_game_is_closed(self):
        a = self.app
        a.tk_last_area, a.tk_last_scene = ("area", 900.0, {"name": "Bluff"}), None
        self.closed()
        with mock.patch.object(a, "tk_sessions"), mock.patch.object(a, "tracker_fill_history"), \
                mock.patch.object(a, "tracker_overlay_show"), mock.patch.object(a, "tracker_open_log"):
            a.tracker_game_new()
        self.assertEqual(a.tk_session.maps, [])
        self.assertIsNone(a.tk_last_area)

    def ask(self, toast=False):
        """The question about a kept session. -> {button: what it does}, from the page's strip or the card."""
        a, got = self.app, []
        self.s = a.tk_session = type(self.s)(now=time.time() - 100)
        self.s.pause(time.time() - 40)
        a.tk_game = None
        with mock.patch.object(a, "app_toast", lambda text, *b, actions=(), **k: got.append(dict(actions))):
            a.tracker_game_ask(seen=False)
        return got[0] if toast else {w.cget("text"): w.invoke for w in a.tk_strip_btns.winfo_children()}

    def test_the_three_buttons(self):
        """Owner, 24 Dec 2026: "3rd button option, start new session, and behave accordingly."."""
        a = self.app
        for toast in (False, True):
            with self.subTest(card=toast), mock.patch.object(a, "tk_sessions") as kept, \
                    mock.patch.object(a, "tracker_fill_history"), mock.patch.object(a, "tracker_overlay_show"):
                self.assertEqual(list(self.ask(toast)), ["End session", "Resume", "Start new session"])
                old = self.s
                self.ask(toast)["End session"]()
                old = self.s
                kept.add.assert_called_once_with(old)
                self.assertIsNotNone(old.ended)
                self.assertIs(a.tk_session, old)
                kept.add.reset_mock()

                self.ask(toast)["Resume"]()
                kept.add.assert_not_called()
                self.assertIsNone(self.s.ended)
                self.assertIsNone(self.s.paused_at)
                self.assertIs(a.tk_session, self.s)

                self.ask(toast)["Start new session"]()
                kept.add.assert_called_once_with(self.s)
                self.assertIsNotNone(self.s.ended, "the old one is ended")
                self.assertAlmostEqual(self.s.elapsed(), 60, delta=2, msg="and the paused time isn't counted")
                new = a.tk_session
                self.assertIsNot(new, self.s)
                self.assertIsNone(new.ended)
                self.assertIsNone(new.paused_at)
                self.assertLess(new.elapsed(), 5)
                self.assertEqual(a.tk_strip.winfo_manager(), "", "nothing left to answer")
                self.assertIsNone(a.tk_game_ask_job)
                self.assertEqual(a.tk_pause_btn.cget("text"), "Pause")
                self.assertEqual(a.tk_start_btn.cget("text"), "Stop")
                self.assertEqual(a.tracker_game_watch(now=time.time() + 500, is_open=False), "waiting", "and not asked again")


if __name__ == "__main__":
    unittest.main()
