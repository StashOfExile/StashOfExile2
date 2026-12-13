"""Roadmap n20261203g: entering a map with the Overlay on and no session running asks "Start session tracking?".
Yes starts it, No asks no more until the app starts again, Not now asks in the next map, Never ask again turns it off.
Client.txt only: the area change comes from the game's log."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.core import session_ask as SA  # noqa: E402

GO = dict(entered_map=True, overlay_on=True, ask_on=True, running=False, said_no=False, card_up=False)


class ShouldAsk(unittest.TestCase):
    def test_all_set_asks(self):
        self.assertTrue(SA.should_ask(**GO))

    def test_each_reason_not_to(self):
        for k, v in (("entered_map", False), ("overlay_on", False), ("ask_on", False), ("running", True),
                     ("said_no", True), ("card_up", True)):
            with self.subTest(k):
                self.assertFalse(SA.should_ask(**dict(GO, **{k: v})))


class Answers(unittest.TestCase):
    def test_what_each_answer_does(self):
        self.assertEqual(SA.answer("yes"), {"start": True, "said_no": False, "ask_on": True})
        self.assertEqual(SA.answer("no"), {"start": False, "said_no": True, "ask_on": True})
        self.assertEqual(SA.answer("later"), {"start": False, "said_no": False, "ask_on": True})
        self.assertEqual(SA.answer("never"), {"start": False, "said_no": False, "ask_on": False})

    def test_an_unknown_answer_changes_nothing(self):
        self.assertEqual(SA.answer("?"), SA.answer("later"))



class Card(unittest.TestCase):
    """The card on the Overlay: shown on entering a map, each answer does its one thing."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import test_split_layout as T
        import tkinter as tk
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()
        cls.T = T

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def app(self, ov=True):
        from soe2.helpers.session_ask_ov import SessionAsk

        class App(SessionAsk, self.T.FakeApp):
            started = 0

            def ov_font(self, n):
                return n

            def ov_px(self, n):
                return n

            def ov_btn(self, style="TButton"):
                return style

            def ov_enabled(self):
                return ov

            def tracker_start(self):
                self.started += 1

            def log_error(self, what):
                raise AssertionError(what)
        a = App(self.root)
        a.tk_session = None
        return a

    def test_entering_a_map_asks_once(self):
        a = self.app()
        try:
            w = a.session_ask_area("map", "hideout")
            self.assertIsNotNone(w)
            self.assertEqual([b.cget("text") for b in a.sa_btns.values()], ["Yes", "No", "Not now", "Never ask again"])
            self.assertIsNone(a.session_ask_area("map", "hideout"), "one card at a time")
        finally:
            a.session_ask_close()

    def test_yes_starts_the_session(self):
        a = self.app()
        a.session_ask_area("map", "hideout")
        a.sa_btns["yes"].invoke()
        self.assertEqual(a.started, 1)
        self.assertIsNone(a.sa_win)

    def test_no_asks_no_more_not_now_asks_next_map(self):
        a = self.app()
        a.session_ask_area("map", "hideout")
        a.sa_btns["later"].invoke()
        self.assertIsNotNone(a.session_ask_area("map", "hideout"))
        a.sa_btns["no"].invoke()
        self.assertIsNone(a.session_ask_area("map", "hideout"))
        self.assertEqual(a.started, 0)

    def test_never_ask_again_turns_it_off(self):
        a = self.app()
        a.session_ask_area("map", "hideout")
        a.sa_btns["never"].invoke()
        self.assertFalse(a.tracker_cfg()["ask_session"])
        self.assertIsNone(a.session_ask_area("map", "hideout"))

    def test_overlay_off_or_a_running_session_never_asks(self):
        self.assertIsNone(self.app(ov=False).session_ask_area("map", "hideout"))
        a = self.app()
        a.tk_session = type("S", (), {"ended": None})()
        self.assertIsNone(a.session_ask_area("map", "hideout"))

    def test_leaving_the_map_takes_the_card_away(self):
        a = self.app()
        a.session_ask_area("map", "hideout")
        a.session_ask_area("hideout", "map")
        self.assertIsNone(a.sa_win)
        self.assertEqual(a.started, 0)


if __name__ == "__main__":
    unittest.main()
