"""Owner, 3 Dec: one highlight color on the Overlay. A lit tool - Notes, Calc, Regex, Exchange Rates while its
window is open - and the Name badge share one color in every style and in Bar, Panel and Split.

    DISPLAY=:99 python3.12 -m unittest tests.test_one_lit_color"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_name_badge as NB  # noqa: E402  sets HOME first
import tkinter as tk  # noqa: E402

from soe2 import hudart, ovlight as OL  # noqa: E402


class App(NB.App):
    def calc_ov_shown(self):
        return True


class OneLitColor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.geometry("1400x700+0+0")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def fills(self, style, layout):
        a = App(self.root, style, layout)
        host = tk.Frame(self.root)
        host.place(x=0, y=0)
        try:
            a.ov_preview(host, style, width=1000)
            self.root.update_idletasks()
            got = {}
            for cv in [w for w in NB.walk(host) if isinstance(w, tk.Canvas)]:
                for tag in ("ov_badge", "mg_calc", "mg_notes"):
                    for i in cv.find_withtag(tag):
                        if cv.type(i) == "text":
                            got.setdefault(tag, set()).add(cv.itemcget(i, "fill"))
            return got
        finally:
            host.destroy()

    def test_lit_tool_and_badge_match_everywhere(self):
        for style in [k for k in OL.STYLES if k not in OL.FRAMED]:   # (those: test_ovframed)
            for layout in ("xpbar", "panel", "split"):
                with self.subTest(style=style, layout=layout):
                    got = self.fills(style, layout)
                    self.assertEqual(len(got.get("ov_badge", ())), 1)
                    self.assertEqual(got.get("mg_calc"), got["ov_badge"], "the open Calc is the badge's color")
                    self.assertNotEqual(got.get("mg_notes"), got["ov_badge"], "a closed tool is not lit")

    def test_classic_bar_accent_is_its_heading_gold(self):
        P = hudart.palette({})
        self.assertEqual(P["accent"], P["head"])
        self.assertEqual(hudart.panel_palette({})["accent"], P["accent"])


if __name__ == "__main__":
    unittest.main()
