"""3.4.1 owner: a small tab on the Drawer's screen edge, with the app icon and an arrow; a click is the Drawer key.

Away: on the game's edge, on the Drawer's side, arrow pointing in. Shown: on the Drawer's inner edge, arrow pointing
out. Full window or no game: no tab.

    python3.12 -m unittest tests.test_drawer_tab_341"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import drawer as D, drawer_page as DP  # noqa: E402

PAGE = next(c for c in vars(DP).values() if isinstance(c, type) and hasattr(c, "drawer_tab_where"))
GAME = (0, 0, 2560, 1440)


class St:
    def __init__(self, drawer=True, side="right", visible=D.AWAY):
        self.side, self.visible, self._d = side, visible, drawer

    def as_drawer(self):
        return self._d


class Root:
    def winfo_x(self):
        return 1800

    def winfo_width(self):
        return 760


class Ad:
    def outer_rect(self):                                  # (the Drawer's real rect: x 1800, 760 wide)
        return 1800, 0, 760, 1440


class App(PAGE):
    def __init__(self, st):
        self.drawer_st, self.root, self.drawer_ad = st, Root(), Ad()

    def drawer_is_away(self):
        return self.drawer_st.visible != D.SHOWN


class Where(unittest.TestCase):
    def at(self, st, game=GAME):
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: game), mock.patch.object(D, "GAME_CLOSED", [False]):
            return App(st).drawer_tab_where()

    def test_away_on_the_right_edge(self):
        x, _y, arrow = self.at(St())
        self.assertEqual(x, 2560 - PAGE.TAB_W)
        self.assertEqual(arrow, "‹")

    def test_away_on_the_left_edge(self):
        x, _y, arrow = self.at(St(side="left"))
        self.assertEqual((x, arrow), (0, "›"))

    def test_shown_sits_on_the_inner_edge(self):
        x, _y, arrow = self.at(St(visible=D.SHOWN))
        self.assertEqual((x, arrow), (1800 - PAGE.TAB_W, "›"))

    def test_shown_touches_the_drawer_on_the_left_side_too(self):
        x, _y, arrow = self.at(St(side="left", visible=D.SHOWN))
        self.assertEqual((x, arrow), (1800 + 760, "‹"))

    def test_full_window_or_no_game_has_no_tab(self):
        self.assertIsNone(self.at(St(drawer=False)))
        self.assertIsNone(self.at(St(), game=None))



class Slide(unittest.TestCase):
    """r112 owner: one click on the tab slides the Drawer open from the screen's edge, one click slides it shut."""
    def run_slide(self, opening, side="right"):
        placed, done = [], []

        class A(App):
            pass
        a = A(St(side=side, visible=D.SHOWN))
        a._drawer_rect_now, a._drawer_side_now = (1800, 0, 760, 1440), side
        a.drawer_ad = type("Ad", (), {"place": lambda self_, r: placed.append(r[0])})()
        a.root = type("R", (), {"after": lambda self_, ms, fn: fn()})()
        a._drawer_slide(opening, lambda: done.append(1))
        return placed, done

    def test_opens_from_the_edge_to_its_place(self):
        placed, done = self.run_slide(True)
        self.assertEqual(placed[0], 2560)                     # (just past the right edge)
        self.assertEqual(placed[-1], 1800)
        self.assertEqual(placed, sorted(placed, reverse=True), "it only moves one way")
        self.assertEqual(done, [1])

    def test_shuts_toward_the_edge(self):
        placed, _done = self.run_slide(False)
        self.assertEqual(placed[-1], 2560)
        self.assertEqual(placed, sorted(placed))

    def test_a_click_on_the_tab_shuts_an_open_drawer(self):
        calls = []
        a = App(St(visible=D.SHOWN))
        a.drawer_st.away = lambda: calls.append("away")
        a._drawer_slide = lambda opening, done=None: calls.append(("slide", opening))
        a.drawer_is_away = lambda: False
        a.ev_drawer("tab")
        self.assertEqual(calls, ["away", ("slide", False)])


if __name__ == "__main__":
    unittest.main()


class Look(unittest.TestCase):
    """r112 owner: the tab looked like a floating icon. It is one themed surface, open on the side it attaches to."""

    def test_attached_and_themed(self):
        import tkinter as tk
        from soe2 import style as S, themes as TH
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        root.withdraw()
        for theme in (TH.DEFAULT, "catppuccin_latte"):
            S.apply_look(theme, root)
            for right in (True, False):
                with self.subTest(theme=theme, right=right):
                    a = App(St(side="right" if right else "left"))
                    a.root = root
                    w = a._drawer_tab_build()
                    a._drawer_tab_paint(w, "‹", right)
                    root.update_idletasks()
                    self.assertEqual(int(w.cget("highlightthickness")), 0, "no overlay outline")
                    self.assertEqual(w.cv.cget("bg"), S.C["panel"], "the theme's panel color")
                    ax = PAGE.TAB_W - 1 if right else 0
                    lines = [w.cv.coords(i) for i in w.cv.find_all() if w.cv.type(i) == "line"
                             and w.cv.itemcget(i, "fill") == S.C["line"]]
                    self.assertFalse([c for c in lines if c[0] == ax and c[2] == ax], "open where it attaches")
                    accent = [i for i in w.cv.find_all() if w.cv.itemcget(i, "fill") == S.C["accent"]]
                    self.assertGreaterEqual(len(accent), 2, "accent stripe and chevron")
                    w.destroy()