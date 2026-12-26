"""Linux: the Overlay answers clicks while the game holds the mouse, as Proton does when its window fills the screen.
A stand-in for the game makes the same X calls as Wine's grab_clipping_window; XTest presses the button."""
import gc
import os
import subprocess
import sys
import time
import tkinter as tk
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import linclicks as C, linsys as L  # noqa: E402

GAME = r'''
import sys, time
from Xlib import X, display
d = display.Display(); s = d.screen(); w, h = s.width_in_pixels, s.height_in_pixels
game = s.root.create_window(0, 0, w, h, 0, s.root_depth, override_redirect=1, event_mask=X.ButtonPressMask)
game.map(); game.configure(stack_mode=X.Below)
clip = s.root.create_window(0, 0, w, h, 0, 0, window_class=X.InputOnly, visual=X.CopyFromParent, override_redirect=1)
clip.map(); d.sync()
m = X.PointerMotionMask | X.ButtonPressMask | X.ButtonReleaseMask
print(clip.grab_pointer(False, m, X.GrabModeAsync, X.GrabModeAsync, clip, 0, X.CurrentTime), flush=True)
sys.stdin.read()
'''


@unittest.skipUnless(sys.platform.startswith("linux") and os.environ.get("DISPLAY"), "X11 only")
class Clicks(unittest.TestCase):
    def setUp(self):
        try:
            from Xlib import display
            from Xlib.ext import xtest  # noqa: F401
        except ImportError:
            self.skipTest("python-xlib is missing")
        gc.collect()                                         # an earlier test's Tk goes here, on its own thread: collected
        gc.disable()                                         # on the click reader's, Tcl stops the whole run
        self.addCleanup(gc.enable)
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.geometry("60x60+900+500")
        self.x = display.Display()
        self.addCleanup(self.x.close)
        self.addCleanup(self.root.destroy)
        if not self.x.has_extension("XTEST") or not self.x.has_extension("RECORD"):
            self.skipTest("no XTEST or RECORD")
        self.assertTrue(C.start(self.root))
        self.addCleanup(C.stop)
        self.got = []
        self.w = tk.Toplevel(self.root)
        self.w.overrideredirect(True)
        self.w.geometry("200x80+300+300")
        self.b = tk.Label(self.w, text="Notes")
        self.b.place(x=0, y=0, width=100, height=80)
        self.b.bind("<Button-1>", lambda e: self.got.append(("press", e.x, e.y, e.x_root, e.y_root)))
        self.b.bind("<ButtonRelease-1>", lambda e: self.got.append(("release",)))
        self.cv = tk.Canvas(self.w, highlightthickness=0)
        self.cv.place(x=100, y=0, width=100, height=80)
        self.cv.create_rectangle(10, 10, 50, 50, fill="red", tags="lock")
        self.cv.tag_bind("lock", "<Button-1>", lambda e: self.got.append(("lock",)))
        self.spin(.5)
        self.w.lift()
        self.spin(.3)

    def spin(self, seconds):
        t = time.time()
        while time.time() - t < seconds:
            self.root.update()
            time.sleep(.005)

    def game(self):
        g = subprocess.Popen([sys.executable, "-c", GAME], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

        def end():
            g.stdin.close()
            g.wait(5)
            g.stdout.close()
        self.addCleanup(end)
        self.assertEqual(g.stdout.readline().strip(), "0", "the stand-in took the mouse")

    def to(self, x, y):
        from Xlib import X
        from Xlib.ext import xtest
        xtest.fake_input(self.x, X.MotionNotify, x=x, y=y)
        self.x.sync()
        self.spin(.05)

    def button(self, down, b=1):
        from Xlib import X
        from Xlib.ext import xtest
        xtest.fake_input(self.x, X.ButtonPress if down else X.ButtonRelease, b)
        self.x.sync()

    def click(self, x, y):
        self.to(x, y)
        self.button(True)
        self.button(False)
        self.spin(.5)

    def test_a_click_reaches_the_button_while_the_game_holds_the_mouse(self):
        self.game()
        self.click(350, 330)
        self.assertEqual(self.got, [("press", 50, 30, 350, 330), ("release",)])

    def test_without_the_fix_it_gets_nothing(self):
        C.stop()
        self.game()
        self.click(350, 330)
        self.assertEqual(self.got, [])

    def test_a_drawn_button_on_a_canvas(self):
        self.game()
        self.click(430, 330)
        self.assertEqual(self.got, [("lock",)])
        self.click(480, 370)
        self.assertEqual(self.got, [("lock",)], "a click beside it does nothing")

    def test_a_windowed_game_gives_one_click_not_two(self):
        self.click(350, 330)
        self.assertEqual(self.got, [("press", 50, 30, 350, 330), ("release",)])

    def test_a_click_kept_from_the_app_wide_binding_is_not_doubled(self):
        """A button that ends the event chain hides the click from the check by time. The mouse is free, so it's real."""
        self.b.bind("<Button-1>", lambda e: self.got.append(("break",)) or "break")
        self.click(350, 330)
        self.assertEqual(self.got, [("break",), ("release",)])

    def test_the_games_clicks_and_the_apps_own_window_are_left_alone(self):
        hit = []
        self.root.bind("<Button-1>", lambda e: hit.append(1))
        self.game()
        self.click(700, 600)                                  # the game
        self.click(930, 530)                                  # the app's normal window, behind the game
        self.assertEqual((self.got, hit), ([], []))

    def test_a_locked_window_still_lets_clicks_through(self):
        wid = int(self.w.wm_frame(), 0)
        if L.x_input_rects(wid) is None:
            self.skipTest("no X Shape extension")
        L.x_click_through(wid, True)
        self.game()
        self.click(350, 330)
        self.assertEqual(self.got, [])

    def test_it_listens_only_while_the_overlay_is_on(self):
        """TOS.md says so."""
        from soe2 import overlaywin as W
        C.stop()
        W._LIVE.clear()
        o = W.OverlayWindow(self.root, "Notes", "N", (500, 100, 200, 120), follow_game=True)
        self.spin(.8)
        self.assertTrue(C._ONE["w"].on)
        heard = C._ONE["w"]
        o.destroy()
        self.spin(.9)
        self.assertFalse(heard.on)
        self.assertNotIn("w", C._ONE)

    def test_a_drag_moves_an_unlocked_overlay(self):
        from soe2.overlaywin import OverlayWindow
        o = OverlayWindow(self.root, "Notes", "N", (500, 100, 200, 120), locked=False)
        self.spin(.6)
        x, y = o.winfo_rootx(), o.winfo_rooty()
        self.game()
        self.to(x + 60, y + 60)
        self.button(True)
        self.spin(.4)
        for i in range(1, 6):
            self.to(x + 60 + i * 16, y + 60 + i * 20)
        self.spin(.1)
        self.button(False)
        self.spin(.3)
        self.assertLessEqual(abs(o.winfo_rootx() - x - 80) + abs(o.winfo_rooty() - y - 100), 24, (x, y, o.geometry()))


if __name__ == "__main__":
    unittest.main()
