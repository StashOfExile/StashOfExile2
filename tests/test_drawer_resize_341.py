"""3.4.1 owner (Measure resizing: "page fixed" 3-6x faster than "normal"): while a resize drag holds the mouse, the
open pages keep their size and are laid out once on release; a page under Settings waits until it shows again;
style.fit can debounce a drawing that fills its box.

    python3.12 -m unittest tests.test_drawer_resize_341          (or tests/runall.sh)"""
import os
import sys
import tkinter as tk
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import shell as SH  # noqa: E402


class Win:
    def __init__(self, key, shown=True):
        self.key, self.state_, self._shown, self.fits = key, "open", shown, 0

    def reposition(self):
        self.fits += 1


def fake_shell(root, down):
    s = types.SimpleNamespace(root=root, app=types.SimpleNamespace(_drawer_mouse_down=lambda: down[0]),
                              windows={})
    for name in ("_pages_fit_soon", "_drag_held", "_drag_poll", "_pages_fit", "_fit_stale_soon"):
        setattr(s, name, types.MethodType(getattr(SH.Shell, name), s))
    return s


class DragHold(unittest.TestCase):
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

    def wait(self, ms):
        end = self.root.tk.call("clock", "milliseconds") + ms
        while self.root.tk.call("clock", "milliseconds") < end:
            self.root.update()

    def test_pages_wait_for_the_release_then_fit_once(self):
        down = [True]
        s = fake_shell(self.root, down)
        page = Win("pricecheck")
        s.windows = {"pricecheck": page}
        for _ in range(5):                         # (a drag: many size changes, the button held)
            s._pages_fit_soon()
            self.wait(80)
        self.assertEqual(page.fits, 0)
        down[0] = False                            # (let go)
        self.wait(SH.DRAG_POLL_MS * 3)
        self.assertEqual(page.fits, 1)

    def test_without_a_drag_it_fits_after_the_size_settles(self):
        s = fake_shell(self.root, [False])
        page = Win("regex")
        s.windows = {"regex": page}
        s._pages_fit_soon()
        s._pages_fit_soon()
        self.wait(120)
        self.assertEqual(page.fits, 1)

    def test_a_page_under_settings_waits_until_it_shows(self):
        s = fake_shell(self.root, [False])
        under, over = Win("checks"), Win("settings")
        s.windows = {"checks": under, "settings": over}
        s._pages_fit()
        self.assertEqual((under.fits, over.fits), (0, 1))
        self.assertTrue(under._fit_stale)
        over.state_ = "closed"                     # (Settings closes)
        s._fit_stale_soon()
        self.wait(120)
        self.assertEqual(under.fits, 1)
        self.assertFalse(under._fit_stale)


class FitBoth(unittest.TestCase):
    def test_height_counts_and_the_first_size_draws(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        try:
            from soe2.style import fit
            cv = tk.Canvas(root, width=200, height=100)
            drawn = []
            fit(cv, lambda: drawn.append(1), min_delta=1, delay=30, both=True, draw_first=True)
            cv.pack()
            root.update()
            self.assertEqual(drawn, [1])                       # (the first size: immediately)
            cv.configure(height=140)
            root.update()
            cv.configure(height=180)
            root.update()
            self.assertEqual(drawn, [1])                       # (then it waits for the size to settle)
            root.after(80, root.quit)
            root.mainloop()
            self.assertEqual(drawn, [1, 1])
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
