"""Owner d60: the price card's Card layout keeps its own dark design on every app theme, light ones too.

    DISPLAY=:88 python3.12 -m unittest tests.test_card_dark_d60"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import themes as TH  # noqa: E402


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class CardDark(unittest.TestCase):
    def test_light_theme_leaves_the_card_alone(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        from soe2 import style
        style.apply_look("frost")
        TH.set_theme(TH.packs()["frost"])
        from soe2.overlaywin import OverlayWindow, theme_palette
        from soe2.ovcard import tokens as T
        from soe2.ovcard.cardart import palette
        P = palette(theme_palette())
        w = OverlayWindow(root, "Price check", "⚖", (10, 10, 300, 300), palette=P, follow_game=False)
        lab = tk.Label(w.body, text="x", bg=T.BG_PANEL, fg=T.TEXT)
        mixed = tk.Label(w.body, text="y", bg="#26253a", fg="#7aa6dd")      # a shade the card works out itself
        cv = tk.Canvas(w.body)
        r = cv.create_rectangle(0, 0, 5, 5, fill="#1a1a1e", outline="#30302f")
        self.assertEqual(lab.cget("bg").lower(), T.BG_PANEL.lower())
        self.assertEqual(lab.cget("fg").lower(), T.TEXT.lower())
        self.assertEqual(mixed.cget("bg").lower(), "#26253a")
        self.assertEqual(cv.itemcget(r, "fill").lower(), "#1a1a1e")
        outside = tk.Label(root, bg="#26253a")                                # the app's own windows still follow
        self.assertNotEqual(outside.cget("bg").lower(), "#26253a")
        w.destroy()
        self.assertFalse(TH.raw_widget(".!overlaywindow"))


if __name__ == "__main__":
    unittest.main()
