"""B-1, 19 Dec 2026, Windows 11, 3.4.9: after Unlock and a drag, a second overlay stayed that couldn't be closed.
Whatever leaves a copy behind, a rebuild or a × clears it; the overlay's own window is never doubled."""
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-nocopy-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402 - the app starts offline
offline.on()


class NoCopy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.update()
        cls.p = mock.patch("soe2.overlay.game_open", return_value=True)
        cls.p.start()

    @classmethod
    def tearDownClass(cls):
        cls.p.stop()
        try:
            cls.root.destroy()
        except tk.TclError:
            pass

    def sessions(self):
        from soe2.overlaywin import _ALL
        return [w for w in _ALL if w.winfo_exists() and w._title == "Session" and w.on_lock is not None]

    def setUp(self):
        self.app.tracker_cfg().update(mlocked=True, look="bloodsteel", layout="panel")        # (Split is two windows)
        self.app.merged_build()
        self.root.update()

    def test_unlock_then_drag_keeps_one(self):
        self.assertEqual(len(self.sessions()), 1)
        self.app.overlay_lock(False)
        self.root.update()
        w = self.app.mg_win
        w._press(mock.Mock(x_root=w.winfo_x() + 5, y_root=w.winfo_y() + 5))
        w._move(mock.Mock(x_root=w.winfo_x() + 85, y_root=w.winfo_y() + 5))
        w._moved()
        self.root.update()
        self.assertEqual(len(self.sessions()), 1)
        self.app.overlay_lock(True)

    def test_a_window_whose_place_cant_be_read_still_goes(self):
        old = self.app.mg_win
        self.app.mg_built_layout = "panel"
        with mock.patch.object(type(old), "winfo_ismapped", side_effect=tk.TclError("gone")):
            self.app.merged_build()
        self.root.update()
        self.assertFalse(old.winfo_exists())
        self.assertEqual(len(self.sessions()), 1)

    def test_a_stray_copy_goes_with_the_next_rebuild_or_close(self):
        from soe2.overlaywin import OverlayWindow
        stray = OverlayWindow(self.root, "Session", "⏱", (10, 10, None, None), on_close=self.app.merged_close,
                              on_lock=self.app.overlay_lock)
        self.app.overlay_lock(False)
        self.root.update()
        self.assertFalse(stray.winfo_exists(), "the rebuild clears the copy")
        stray2 = OverlayWindow(self.root, "Session", "⏱", (10, 10, None, None), on_close=self.app.merged_close,
                               on_lock=self.app.overlay_lock)
        stray2._close()
        self.root.update()
        self.assertFalse(stray2.winfo_exists(), "its × closes it")
        self.app.tracker_cfg()["overlay"] = True
        self.app.overlay_lock(True)

    def test_the_session_ask_window_stays(self):
        from soe2.overlaywin import OverlayWindow
        ask = OverlayWindow(self.root, "Session", "⏱", (10, 10, None, None), lockable=False)
        self.app.merged_build()
        self.assertTrue(ask.winfo_exists())
        ask.destroy()


if __name__ == "__main__":
    unittest.main()
