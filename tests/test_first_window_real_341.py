"""r112 (owner: at his scaling the first window and What's new were off center): a real Tk window, placed by
App.first_geometry / first_center, lands in the middle of the game's monitor (else the main one), and the What's
new card in the middle of the app window. Two monitors: 1920x1080 left, 2560x1440 right.

    python3.12 -m unittest tests.test_first_window_real_341"""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import app as A, style as S  # noqa: E402

MON = [(0, 0, 1920, 1032), (1920, 0, 4480, 1392)]


def mon(_w, x, y, full=False):
    return next((m for m in MON if m[0] <= x < m[2] and m[1] <= y < m[3]), MON[0])


def mid(m):
    return (m[0] + m[2]) // 2, (m[1] + m[3]) // 2


class Real(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        self.addCleanup(self.root.destroy)
        if self.root.winfo_screenwidth() < 4480:
            self.skipTest("needs a 4480 px wide screen (Xvfb :90 -screen 0 4480x1440x24)")

    def place(self, game):
        me = type("Me", (), {"root": self.root, "FIRST_SIZE": A.App.FIRST_SIZE,
                             "first_point": A.App.first_point})()
        with mock.patch.object(S, "monitor_rect", mon), mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: game):
            self.root.geometry(A.App.first_geometry(me))
            self.root.update()
            A.App.first_center(me)
            self.root.update()
            r = self.root
            return me, (r.winfo_rootx() + r.winfo_width() // 2, r.winfo_rooty() + r.winfo_height() // 2)

    def assertNear(self, a, b, what):
        self.assertLessEqual(abs(a[0] - b[0]) + abs(a[1] - b[1]), 40, f"{what}: {a} vs {b}")   # (a frame's border)

    def test_main_monitor_without_the_game(self):
        _me, c = self.place(None)
        self.assertNear(c, mid(MON[0]), "the first window")

    def test_the_games_monitor(self):
        _me, c = self.place((1920, 0, 2560, 1440))
        self.assertNear(c, mid(MON[1]), "the first window")

    def test_whats_new_on_the_app_window(self):
        self.place((1920, 0, 2560, 1440))
        ww, hh, x, y = A.whatsnew_rect(self.root)
        card = tk.Toplevel(self.root)
        card.geometry(f"{ww}x{hh}+{x}+{y}")
        self.root.update()
        r = self.root
        app_mid = (r.winfo_rootx() + r.winfo_width() // 2, r.winfo_rooty() + r.winfo_height() // 2)
        self.assertNear((card.winfo_rootx() + ww // 2, card.winfo_rooty() + hh // 2), app_mid, "What's new")


if __name__ == "__main__":
    unittest.main()
