"""Owner: popup dialogs open in the middle of the screen, or over the app window while it shows - never in the
screen's top left corner (a withdrawn or minimized app reports 0, 0 and a 1 px size; a dialog with no placement is
put there by Tk).

    python3.12 -m unittest tests.test_dialog_place_340"""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

from soe2 import style
from soe2.config import SETTINGS


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Placement(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        style.apply_look()
        p = mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: None)     # (no game window)
        p.start()
        self.addCleanup(p.stop)
        self.sw, self.sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def dialog(self, w=300, h=120):
        d = tk.Toplevel(self.root)
        tk.Frame(d, width=w, height=h).pack()
        return d

    def middle(self, d):
        self.root.update()
        return d.winfo_rootx() + d.winfo_width() // 2, d.winfo_rooty() + d.winfo_height() // 2

    def assertNear(self, got, want, what, tol=40):
        self.assertLessEqual(abs(got[0] - want[0]), tol, f"{what}: x {got} vs {want}")
        self.assertLessEqual(abs(got[1] - want[1]), tol, f"{what}: y {got} vs {want}")

    def hide_app(self):
        self.root.geometry("400x300+0+0")
        self.root.update()
        self.root.withdraw()                     # (the app in the tray or a put-away Drawer)
        self.root.update()

    def test_center_over_a_hidden_app_is_the_middle_of_the_screen(self):
        self.hide_app()
        d = self.dialog()
        style.center_over(d, self.root)
        self.assertNear(self.middle(d), (self.sw // 2, self.sh // 2), "center_over")

    def test_center_over_a_shown_app_is_the_middle_of_the_app(self):
        self.root.geometry(f"600x400+{self.sw // 2}+{self.sh // 3}")
        self.root.update()
        d = self.dialog()
        style.center_over(d, self.root)
        want = (self.root.winfo_rootx() + 300, self.root.winfo_rooty() + 200)
        self.assertNear(self.middle(d), want, "center_over")

    def test_over_app_waits_withdrawn_then_centers(self):
        self.hide_app()
        d = self.dialog()
        style.over_app(d, self.root)
        self.assertEqual(d.wm_state(), "withdrawn", "not shown at Tk's top left spot while it is built")
        self.root.update()
        self.assertEqual(d.wm_state(), "normal")
        self.assertNear(self.middle(d), (self.sw // 2, self.sh // 2), "over_app")

    def test_center_over_given_a_size_keeps_it(self):
        self.hide_app()
        d = self.dialog()
        style.center_over(d, self.root, size=(500, 300))
        self.root.update()
        self.assertEqual((d.winfo_width(), d.winfo_height()), (500, 300))
        self.assertNear(self.middle(d), (self.sw // 2, self.sh // 2), "center_over size")

    # ------------------------------------------------------------ a sample of the app's own dialogs
    def app(self):
        class A:
            pass
        a = A()
        a.root = self.root
        a.dlg_parent = lambda: self.root
        return a

    def test_the_tray_notice_opens_in_the_middle(self):
        from soe2.app import App
        self.hide_app()
        with mock.patch.dict(SETTINGS, {}):
            w = App.x_notice(self.app())
        self.assertNear(self.middle(w), (self.sw // 2, self.sh // 2), "x_notice")

    def test_the_tags_window_opens_over_the_app(self):
        from soe2.share_page import SharePage
        self.root.geometry(f"800x600+{self.sw // 2}+{self.sh // 4}")      # (it belongs to the app: shown with it)
        self.root.update()
        w = SharePage.share_tags(self.app(), "A strat", ["Breach"], lambda tags: None)
        want = (self.root.winfo_rootx() + 400, self.root.winfo_rooty() + 300)
        self.assertNear(self.middle(w), want, "share_tags")

    def test_your_reminders_opens_in_the_middle(self):
        from soe2.alerts_page import AlertsPage
        self.hide_app()
        with mock.patch.dict(SETTINGS, {}):
            w = AlertsPage.break_custom_open(self.app())
        self.assertNear(self.middle(w), (self.sw // 2, self.sh // 2), "break_custom_open")


if __name__ == "__main__":
    unittest.main()
