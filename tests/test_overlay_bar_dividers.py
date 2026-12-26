"""The Session timer on its own: its window over the game, and the two boxes of its one switch. (The Bar in every style:
test_every_bar_a153.)

    DISPLAY=:99 python3.12 -m unittest tests.test_overlay_bar_dividers"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk  # noqa: E402

import test_split_layout as T  # noqa: E402  (its FakeApp: the overlay's drawing parts with the rest stubbed)
  # noqa: E402



class QuickOverTheGame(unittest.TestCase):
    """Quick settings over the game (the Session timer's own window went on 25 Dec, owner)."""

    @classmethod
    def setUpClass(cls):
        T._fresh_caches()
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        T._fresh_caches()

    def quick(self):
        """Quick settings opened over the game."""
        class App(T.FakeApp):
            def __getattr__(self, n):                       # (the app's other parts: off / nothing)
                if n.startswith(("_", "tk_", "ovq_")) or n in ("ov_quick_win", "ses_win"):
                    raise AttributeError(n)
                return lambda *r, **k: False
        a = App(self.root, "micro", layout="xpbar")
        a._hud_k = 1.0
        a.ov_game_rect = lambda: (0, 0, 1920, 1080)
        a.ov_tip = lambda *r, **k: None
        a.ov_spots = lambda: {"bottom": "Bottom"}
        a.look_key_text = lambda: "Ctrl+Shift+R"
        a.search_options = lambda: []
        a.alert_states, a.ovr_cfg, a.bar_cfg = (lambda: {}), (lambda: {"on": False}), (lambda: {})
        a.built = 0

        def rebuild():
            a.built += 1
        a.merged_build = rebuild
        a.ov_quick_show()
        return a

    def test_quick_settings_has_the_capture_switch(self):
        """Owner, 3 Dec: Hide all overlay information from screen captures, beside Click-through."""
        from soe2.ovquick import HIDECAP
        a = self.quick()
        try:
            every, todo = [], [a.ov_quick_win]
            while todo:
                todo += todo[0].winfo_children()
                every.append(todo.pop(0))
            texts = [c.cget("text") for c in every if isinstance(c, tk.Checkbutton)]
            self.assertIn(HIDECAP, texts)
            self.assertEqual(texts.index(HIDECAP), texts.index("Click-through") + 1)
            self.assertIs(a.ovq_vars[HIDECAP], a.ovq_hidecap)
        finally:
            a.ov_quick_close()

    def test_no_session_timer_on_its_own(self):
        a = self.quick()
        try:
            self.assertFalse([k for k in a.ovq_vars if "own" in str(k).lower()])
        finally:
            a.ov_quick_close()


if __name__ == "__main__":
    unittest.main()
