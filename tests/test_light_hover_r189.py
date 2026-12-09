"""r189 owner: on a light theme a hovered list row went near-black and its text vanished; a menu's hovered entry
had pale text; the price card over the game had a pale price box; the New Campaign window's picked button was pale.
A color worked out from the theme's own colors goes to Tk as it is, never toned a second time.

    DISPLAY=:88 python3.12 -m unittest tests.test_light_hover_r189"""
import os
import sys
import tkinter as tk
import types
import unittest
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import style as S, themes as TH  # noqa: E402

LIGHT = [t.id for t in TH.ordered() if t.light]


def lum(w, c):
    r, g, b = (v / 65535 for v in w.winfo_rgb(c))
    f = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in (r, g, b)]
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]


def contrast(w, a, b):
    la, lb = sorted((lum(w, a), lum(w, b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class LightHover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.geometry("400x300+0+0")                   # shown: a list row needs its place on screen

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        S.apply_look(TH.DEFAULT, None)

    def look(self, theme):
        S.apply_look(theme, self.root)
        S.setup_style(self.root)

    def test_there_are_light_themes(self):
        self.assertGreaterEqual(len(LIGHT), 2, LIGHT)

    def test_a_hovered_row_stays_light_and_readable(self):
        from soe2 import listkit, motion
        for theme in LIGHT:
            with self.subTest(theme=theme):
                self.look(theme)
                tv = ttk.Treeview(self.root, columns=("a",), show="headings")
                for _ in range(3):
                    tv.insert("", "end", values=("Bramble Hand",))
                tv.pack()
                listkit.restripe(tv)
                self.root.update()
                iid = tv.get_children()[1]
                motion._tree_motion(types.SimpleNamespace(widget=tv, y=tv.bbox(iid)[1] + 4))
                bg = tv.tag_configure("_hover", "background")
                fg = ttk.Style(self.root).lookup("Treeview", "foreground")
                self.assertGreater(lum(tv, bg), 0.4, f"{theme}: the hovered row is {bg}")
                self.assertGreaterEqual(contrast(tv, fg, bg), 4.5, f"{theme}: {fg} on {bg}")
                tv.destroy()

    def test_a_hovered_link_label_stays_readable(self):
        from soe2 import motion
        for theme in LIGHT:
            with self.subTest(theme=theme):
                self.look(theme)
                lab = tk.Label(self.root, text="Any ▾", bg=S.C["panel"], fg=S.C["text"], cursor="hand2")
                was = contrast(lab, lab.cget("fg"), lab.cget("bg"))
                motion._label_enter(types.SimpleNamespace(widget=lab))
                self.assertNotEqual(lab.cget("fg"), S.C["text"], "it still changes under the mouse")
                self.assertGreaterEqual(contrast(lab, lab.cget("fg"), lab.cget("bg")), min(was, 4.5), theme)
                motion._label_leave(types.SimpleNamespace(widget=lab))
                self.assertEqual(lab.cget("fg"), S.C["text"], "back as it was")
                lab.destroy()

    def test_a_label_on_a_dark_overlay_stays_bright_under_the_mouse(self):
        """The price card over the game is dark on a light theme: Any ▾ there went dark on dark."""
        from soe2 import motion
        from soe2.overlaywin import PALETTES
        self.look(LIGHT[0])
        P = PALETTES["codex"]
        lab = tk.Label(self.root, text="Any ▾", bg=P["bg"], fg=P["text"], cursor="hand2")
        motion._label_enter(types.SimpleNamespace(widget=lab))
        self.assertGreaterEqual(contrast(lab, lab.cget("fg"), P["bg"]), 7, lab.cget("fg"))
        lab.destroy()

    def test_a_menu_hover_is_readable(self):
        from soe2 import listkit
        for theme in LIGHT:
            with self.subTest(theme=theme):
                self.look(theme)
                m = listkit._menu(self.root)
                fg, bg = m.cget("activeforeground"), m.cget("activebackground")
                self.assertGreaterEqual(contrast(m, fg, bg), 4.5, f"{theme}: {fg} on {bg}")
                m.destroy()

    def test_the_price_box_stays_dark_on_a_dark_card(self):
        from soe2.overlaywin import PALETTES
        from soe2.pccard import price_box_colors
        P = dict(PALETTES["codex"])
        for theme in LIGHT:
            with self.subTest(theme=theme):
                self.look(theme)
                P["accent"] = S.C["accent"]                  # the price box takes the theme's accent
                fill, _edge = price_box_colors(P)
                f = tk.Frame(self.root, bg=fill)
                self.assertEqual(f.cget("bg").lower(), fill.lower())
                self.assertLess(lum(f, f.cget("bg")), 0.1, f"{theme}: {f.cget('bg')}")
                self.assertGreaterEqual(contrast(f, P["big"], f.cget("bg")), 7)
                f.destroy()

    def test_the_overlay_picked_button_stays_dark(self):
        """New Campaign: Speedrun is the Primary button, in the overlay style's colors."""
        from soe2 import merged_page
        from soe2.overlaywin import OV_PAL, PALETTES
        host = next(c for c in vars(merged_page).values() if isinstance(c, type) and hasattr(c, "ov_btn"))
        P = PALETTES["codex"]
        was = OV_PAL[0]
        OV_PAL[0] = lambda: P
        self.addCleanup(lambda: OV_PAL.__setitem__(0, was))
        for theme in LIGHT:
            with self.subTest(theme=theme):
                self.look(theme)
                h = host.__new__(host)
                h.root = self.root
                h.ov_font = lambda n: n
                h.ov_px = lambda n: n
                name = h.ov_btn("Primary.TButton")
                st = ttk.Style(self.root)
                b = ttk.Button(self.root, text="Speedrun", style=name)
                for state in ("!disabled", "active", "pressed"):
                    bg = st.lookup(name, "background", (state,))
                    fg = st.lookup(name, "foreground", (state,))
                    self.assertLess(lum(b, bg), 0.15, f"{theme} {state}: {bg}")
                    self.assertGreaterEqual(contrast(b, fg, bg), 4.5, f"{theme} {state}: {fg} on {bg}")
                b.destroy()


if __name__ == "__main__":
    unittest.main()
