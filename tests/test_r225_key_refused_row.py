"""r225, B-3 follow-up: a key refused in Settings › Keybinds says why on its own row, the way the owner clicks.

r224: the price check key set to the Read Key's key went back to Ctrl+D with no line in sight. The one line said why
at the foot of the Hotkeys section, far below the row and often scrolled out of view. Now:
  * the refused row shows its red ✖ line right under its key box, in view, and the old key stays
  * the line stays until the next change, and the next good change takes it away
  * the same for every key on the Keybinds tab, the Read Key included

    DISPLAY=:88 python3.12 -m unittest tests.test_r225_key_refused_row"""
import os
import sys
import tempfile
import time
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r225k-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()

import tkinter as tk                                    # noqa: E402

CTRL_SHIFT_R = (0x52, True, False, True)


class RefusedKeyRow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.geometry("1280x800+0+0")
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass

    def pump(self, secs=0.3):
        t = time.time()
        while time.time() - t < secs:
            self.root.update()

    def setUp(self):
        from soe2.config import SETTINGS
        SETTINGS.update(pc_key="Ctrl+D", look_key="Ctrl+Shift+R")
        self.app.hotkeys_open("checks:pc_key")
        self.pump(0.6)

    def press_in_box(self, kid, vk, ctrl, alt, shift):
        """The owner's clicks: click the row's box, press the key. The key comes the Windows way, through the key
        watcher's queue, as it does on his PC."""
        _lab, kc = self.app.hk_rows[kid]
        kc.event_generate("<Button-1>")
        self.pump(0.05)
        self.assertTrue(kc.waiting)
        self.app.ev_keycap(vk, ctrl, alt, shift)
        self.pump(0.3)
        return kc

    def line(self, kid):
        return self.app.hk_refused_rows[kid]

    def in_view(self, w):
        self.root.update_idletasks()
        p = w
        while p is not None and not hasattr(p, "canvas"):
            p = getattr(p, "master", None)
        cv = p.canvas
        top, bottom = cv.winfo_rooty(), cv.winfo_rooty() + cv.winfo_height()
        return top <= w.winfo_rooty() and w.winfo_rooty() + w.winfo_height() <= bottom

    def test_price_check_key_on_the_read_key_says_why_on_its_row(self):
        from soe2.config import SETTINGS
        from soe2.style import C
        kc = self.press_in_box("checks:pc_key", *CTRL_SHIFT_R)
        self.assertEqual(SETTINGS["pc_key"], "Ctrl+D", "the old key stays")
        self.assertEqual(kc.var.get(), "Ctrl+D")
        msg = self.line("checks:pc_key")
        self.assertTrue(msg.winfo_ismapped(), "the line shows")
        self.assertIn('Ctrl+Shift+R is already "Read Key" - pick a key only for this.', msg.cget("text"))
        self.assertTrue(msg.cget("text").startswith("✖ Price Check not changed: "), "a mark and a word")
        self.assertEqual(msg.cget("fg"), C["red"])
        self.assertTrue(self.in_view(msg), "the line is on screen next to the row, not scrolled away")
        lab, _kc = self.app.hk_rows["checks:pc_key"]
        self.assertLess(msg.winfo_rooty() - lab.winfo_rooty(), 60, "right under the row")
        self.pump(1.0)
        self.assertTrue(msg.winfo_ismapped(), "it stays until the next change")
        self.app.fill_hotkeys()
        self.assertTrue(self.line("checks:pc_key").winfo_ismapped(), "a redraw keeps it")
        self.press_in_box("checks:pc_key", 0x7A, True, False, True)            # Ctrl+Shift+F11, free: saved
        self.assertEqual(SETTINGS["pc_key"], "Ctrl+Shift+F11")
        self.assertFalse(self.line("checks:pc_key").winfo_ismapped(), "the next good change takes it away")
        SETTINGS["pc_key"] = "Ctrl+D"
        self.app.fill_hotkeys()

    def test_every_key_on_the_tab_refuses_the_read_key_on_its_row(self):
        from soe2.config import SETTINGS
        kids = [k for k in self.app.hk_rows if k != "checks:look_key"]
        self.assertIn("checks:drawer_key", kids)
        for kid in kids:
            with self.subTest(kid=kid):
                was = self.app.hk_vars[kid].get()
                self.press_in_box(kid, *CTRL_SHIFT_R)
                self.assertEqual(self.app.hk_vars[kid].get(), was, "the old key stays")
                self.assertTrue(self.line(kid).winfo_ismapped())
                self.assertIn('is already "Read Key"', self.line(kid).cget("text"))
                others = [k for k in kids if k != kid and self.line(k).winfo_ismapped()]
                self.assertEqual(others, [], "only the row just refused shows a line")
        self.assertEqual(SETTINGS["look_key"], "Ctrl+Shift+R")

    def test_the_read_key_on_the_price_check_key_says_why_on_its_row(self):
        from soe2.config import SETTINGS
        self.press_in_box("checks:look_key", 0x44, True, False, False)        # Ctrl+D
        self.assertEqual(SETTINGS["look_key"], "Ctrl+Shift+R")
        msg = self.line("checks:look_key")
        self.assertTrue(msg.winfo_ismapped())
        self.assertIn('Ctrl+D is already "Price Check"', msg.cget("text"))
        self.assertTrue(msg.cget("text").startswith("✖ Read Key not changed: "))

    def test_the_line_is_one_line_and_leaves_the_hint_in_place(self):
        """r227 owner: the red line wrapped into two lines and pushed the hint beside the box to the right. It is
        one line under the box and the hint, and the hint keeps its place. The window here is 1280 wide, less than
        a 1080p screen."""
        import tkinter.font as tkfont
        lab, kc = self.app.hk_rows["checks:pc_key"]
        hint = [w for w in kc.master.grid_slaves(row=kc.grid_info()["row"], column=2)][0]
        self.root.update_idletasks()
        x0, kc_w = hint.winfo_rootx(), kc.winfo_width()
        self.press_in_box("checks:pc_key", *CTRL_SHIFT_R)
        self.root.update_idletasks()
        msg = self.line("checks:pc_key")
        self.assertTrue(msg.winfo_ismapped())
        self.assertEqual(hint.winfo_rootx(), x0, "the hint keeps its place")
        self.assertEqual(kc.winfo_width(), kc_w)
        f = tkfont.Font(font=msg.cget("font"))
        self.assertLessEqual(msg.winfo_height(), f.metrics("linespace") + 8, "one line")
        self.assertLessEqual(f.measure(msg.cget("text")), msg.winfo_width(), "the whole line shows")
        self.assertEqual(msg.winfo_rootx(), kc.winfo_rootx(), "it starts under the box")
        self.assertGreater(msg.winfo_rooty(), hint.winfo_rooty() + hint.winfo_height() - 2, "under the hint too")
        from soe2.config import SETTINGS
        SETTINGS["pc_key"] = "Ctrl+D"
        self.app._hk_refused = {}
        self.app.fill_hotkeys()


if __name__ == "__main__":
    unittest.main()
