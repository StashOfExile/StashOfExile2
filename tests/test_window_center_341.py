"""3.4.1 owner (r110): the start-up screen and the first Full window open in the middle of the screen, at 1080p and
1440p, at 100%, 125% and 150% scaling. The monitor is read in the window's own DPI awareness (style.screen_middle),
so its pixels are the ones Tk places the window in.

    python3.12 -m unittest tests.test_window_center_341"""
import contextlib
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import style as S  # noqa: E402

SCREENS = [(1920, 1080), (2560, 1440)]
SCALES = [1.0, 1.25, 1.5]
TASKBAR = 48


def work(sw, sh, k):
    """The main monitor's work area in a DPI-unaware window's pixels: the real pixels / the scale."""
    return 0, 0, int(sw / k), int((sh - TASKBAR) / k)


class Middle(unittest.TestCase):
    def test_every_screen_and_scale(self):
        seen = []

        @contextlib.contextmanager
        def dpi(hwnd):
            seen.append("in")
            yield
            seen.append("out")
        for sw, sh in SCREENS:
            for k in SCALES:
                with self.subTest(screen=f"{sw}x{sh}", scale=k):
                    r = work(sw, sh, k)
                    calls = []

                    def mon(_w, x, y, full=False, r=r):
                        calls.append(seen[-1])
                        return r
                    with mock.patch.object(S, "monitor_rect", mon), mock.patch("soe2.drawer.root_dpi", dpi):
                        x, y = S.screen_middle(None, 440, 300)
                    self.assertEqual(calls, ["in"], "the monitor is read in the window's DPI awareness")
                    self.assertEqual((x + 220, y + 150), ((r[2]) // 2, r[3] // 2))

    def test_a_window_bigger_than_the_screen_stays_on_it(self):
        with mock.patch.object(S, "monitor_rect", lambda *a, **k: (0, 0, 1536, 826)):
            self.assertEqual(S.screen_middle(None, 1920, 1080), (0, 0))

    def test_the_monitor_of_a_point(self):
        got = []
        with mock.patch.object(S, "monitor_rect", lambda _w, x, y, full=False: got.append((x, y)) or (1920, 0, 3840, 1032)):
            self.assertEqual(S.screen_middle(None, 440, 300, (2500, 400)), (2660, 366))
        self.assertEqual(got, [(2500, 400)])


class Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_first_full_window_is_centered(self):
        from soe2 import app as A
        me = type("Me", (), {"root": self.root, "FIRST_SIZE": A.App.FIRST_SIZE, "first_point": lambda s: None})()
        for sw, sh in SCREENS:
            for k in SCALES:
                r = work(sw, sh, k)
                with self.subTest(screen=f"{sw}x{sh}", scale=k), mock.patch.object(S, "monitor_rect",
                                                                                   lambda *a, r=r, **kw: r):
                    geo = A.App.first_geometry(me)
                    wh, x, y = geo.split("+")
                    w, h = (int(v) for v in wh.split("x"))
                    self.assertEqual((int(x) + w // 2, int(y) + h // 2), (r[2] // 2, r[3] // 2), geo)
                    self.assertLessEqual(w, r[2])
                    self.assertLessEqual(h, r[3])

    def test_splash_is_centered(self):
        from soe2 import splash as SP
        for sw, sh in SCREENS:
            for k in SCALES:
                r = work(sw, sh, k)
                with self.subTest(screen=f"{sw}x{sh}", scale=k), mock.patch.object(S, "monitor_rect",
                                                                                   lambda *a, r=r, **kw: r):
                    sp = SP.Splash(self.root, "", "3.4.1")
                    self.root.update_idletasks()
                    g = sp.win.geometry()
                    wh, x, y = g.split("+")
                    self.assertEqual((int(x) + SP.W // 2, int(y) + SP.H // 2), (r[2] // 2, r[3] // 2), g)
                    sp.win.destroy()


if __name__ == "__main__":
    unittest.main()
