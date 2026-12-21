"""r214 owner: "Resizing is still terrible and buggy, laggy." The price check card resizes by an outline: the
window keeps its size while the drag goes on and takes the new size once, when the drag ends. It also asks Windows
to draw it in one step."""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class OutlineResize(unittest.TestCase):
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

    def test_the_window_takes_the_size_once(self):
        from soe2.overlaywin import OverlayWindow
        w = OverlayWindow(self.root, "Price check", "⚖", (100, 100, 400, 500), opacity=255, locked=False,
                          min_size=(320, 260), resizable=True, lockable=False, outline_resize=True, composited=True,
                          place_rules=False)
        self.addCleanup(w.destroy)
        w.deiconify()
        self.root.update()
        g0 = (w.winfo_width(), w.winfo_height())
        w._size.update(x0=500, y0=600, g=(100, 100, 400, 500), sd="se")
        with mock.patch.object(w, "geometry", wraps=w.geometry) as geo:
            for d in range(1, 30):
                w._resize(mock.Mock(x_root=500 + d * 5, y_root=600 + d * 3))
                self.root.update()
            self.assertFalse([c for c in geo.call_args_list if c.args], "no size change while dragging")
            self.assertEqual(w._rs_box.state(), "normal")
            w._resized()
            self.root.update()
            sized = [c for c in geo.call_args_list if c.args]
        self.assertEqual(len(sized), 1, "one size change, at the end")
        self.assertEqual(sized[0].args[0], "545x587+100+100")
        self.assertEqual(w._rs_box.state(), "withdrawn")
        self.assertNotEqual((w.winfo_width(), w.winfo_height()), g0)

    def test_other_overlays_still_resize_live(self):
        from soe2.overlaywin import OverlayWindow
        w = OverlayWindow(self.root, "Notes", "✎", (100, 100, 300, 200), resizable=True, place_rules=False)
        self.addCleanup(w.destroy)
        self.assertFalse(w.outline_resize)
        self.assertFalse(w.composited)


if __name__ == "__main__":
    unittest.main()
