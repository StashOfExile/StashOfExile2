"""r191 owner: "Hover on a light theme: Everywhere except mod lab and parts of search 'go to anything'". On a light
theme the picked row in Go to anything and a hovered row or grade in Mod Lab were re-toned to near-black. Both now
show the theme's own hover color, as the r189 fix does for lists and menus.

    DISPLAY=:88 python3.12 -m unittest tests.test_light_hover_r191"""
import os
import sys
import tkinter as tk
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import style as S, themes as TH  # noqa: E402

LIGHT = [t.id for t in TH.ordered() if t.light]


def lum(w, c):
    r, g, b = (v / 65535 for v in w.winfo_rgb(c))
    f = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in (r, g, b)]
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class LightHover191(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.geometry("500x400+0+0")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        S.apply_look(TH.DEFAULT, None)

    def look(self, theme):
        S.apply_look(theme, self.root)
        S.setup_style(self.root)

    def test_go_to_anything_picked_row_stays_light(self):
        from soe2.goto import GoTo
        for theme in LIGHT:
            with self.subTest(theme=theme):
                self.look(theme)
                g = GoTo(types.SimpleNamespace(root=self.root))
                g.list = tk.Frame(self.root)
                g._place = lambda: None
                g.rows = [("Page", "Boss Ledger", "Codex", "", None), ("Page", "Bulk Pricing", "Trade", "", None)]
                g.sel = 1
                g.paint()
                row, _bar, _k, title, _w = g._row_ws[1]
                want = TH.ST.theme.c("hover")
                self.assertEqual(row.cget("bg").lower(), want.lower())
                self.assertGreater(lum(row, row.cget("bg")), 0.4, f"{theme}: {row.cget('bg')}")
                self.assertLess(lum(row, title.cget("fg")), 0.2, f"{theme}: {title.cget('fg')}")
                g.list.destroy()

    def test_mod_lab_hover_keeps_the_theme_color(self):
        from soe2.stratview import StratCanvas

        def draw(cv):
            t = TH.ST.theme
            i = cv.create_rectangle(0, 0, 100, 30, fill=t.c("surface"), tags=("row",))
            cv.acts["row"] = lambda: None
            cv.lifts["row"] = [(i, {"fill": t.c("surface")}, {"fill": t.c("hover")})]
            return 40
        for theme in LIGHT:
            with self.subTest(theme=theme):
                self.look(theme)
                cv = StratCanvas(self.root, None, draw)
                cv.pack()
                self.root.update()
                cv.redraw()
                cv._set_hover(("row",))
                item = cv.find_withtag("row")[0]
                fill = cv.itemcget(item, "fill")
                self.assertEqual(fill.lower(), TH.ST.theme.c("hover").lower())
                self.assertGreater(lum(cv, fill), 0.4, f"{theme}: {fill}")
                cv.destroy()


if __name__ == "__main__":
    unittest.main()
