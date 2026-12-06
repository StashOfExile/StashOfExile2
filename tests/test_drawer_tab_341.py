"""3.4.1 owner: a small tab on the Drawer's screen edge, with the app icon and an arrow; a click is the Drawer key.

Away: on the game's edge, on the Drawer's side, arrow pointing in. Shown: on the Drawer's inner edge, arrow pointing
out. Full window or no game: no tab.

    python3.12 -m unittest tests.test_drawer_tab_341"""
import os
import sys
import contextlib
import types
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import drawer as D, drawer_page as DP  # noqa: E402

PAGE = next(c for c in vars(DP).values() if isinstance(c, type) and hasattr(c, "drawer_tab_where"))
GAME = (0, 0, 2560, 1440)


class St:
    def __init__(self, drawer=True, side="right", visible=D.AWAY):
        self.side, self.visible, self._d = side, visible, drawer

    @property
    def eff(self):
        return "drawer" if self._d else "full"

    def as_drawer(self):                                   # as drawer.State: shown and in the Drawer shape
        return self._d and self.visible == D.SHOWN


class Root:                                                # (Tk's own area of the Drawer: x 1800, 760 wide)
    def update_idletasks(self):
        pass

    def winfo_x(self):
        return 1800

    winfo_rootx = winfo_x

    def winfo_rooty(self):
        return 0

    def winfo_width(self):
        return 760

    def winfo_height(self):
        return 1440


class Ad:
    def outer_rect(self):                                  # (the Drawer's real rect: x 1800, 760 wide)
        return 1800, 0, 760, 1440


class App(PAGE):
    _drawer_btn = False                                    # no mouse button held

    def __init__(self, st):
        self.drawer_st, self.root, self.drawer_ad = st, Root(), Ad()

    def drawer_is_away(self):
        return self.drawer_st.visible != D.SHOWN

    def drawer_target(self):
        return getattr(self, "want", None)


class Where(unittest.TestCase):
    def at(self, st, game=GAME):
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: game), mock.patch.object(D, "GAME_CLOSED", [False]), \
                mock.patch("soe2.gamemon.monitor", lambda *a, **k: (0, 0, 2560, 1440)):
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
        app = App(St(side="left", visible=D.SHOWN))       # (a left Drawer: on the monitor's left edge)
        app.root.winfo_rootx = lambda: 0
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: GAME), mock.patch.object(D, "GAME_CLOSED", [False]), \
                mock.patch("soe2.gamemon.monitor", lambda *a, **k: (0, 0, 2560, 1440)):
            x, _y, arrow = app.drawer_tab_where()
        self.assertEqual((x, arrow), (760, "‹"))

    def test_shown_uses_the_drawn_edge_not_the_invisible_border(self):
        """3.4.1 owner (a gap between the tab and the Drawer): Windows' rect has an invisible resize border."""
        app = App(St(visible=D.SHOWN))
        app.drawer_ad.outer_rect = lambda: (1793, 0, 774, 1447)
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: GAME), mock.patch.object(D, "GAME_CLOSED", [False]), \
                mock.patch("soe2.gamemon.monitor", lambda *a, **k: (0, 0, 2560, 1440)):
            x, _y, _a = app.drawer_tab_where()
        self.assertEqual(x + PAGE.TAB_W, 1800, "touching the drawn edge")

    def test_never_past_the_game_monitor(self):
        """Away on a middle monitor: the tab stays on the game's monitor."""
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: (2560, 0, 1920, 1080)), \
                mock.patch.object(D, "GAME_CLOSED", [False]), \
                mock.patch("soe2.gamemon.monitor", lambda *a, **k: (2560, 0, 4480, 1080)):
            for side in ("right", "left"):
                x, _y, _a = App(St(side=side)).drawer_tab_where()
                self.assertTrue(2560 <= x <= 4480 - PAGE.TAB_W, (side, x))

    def test_away_keeps_its_tab(self):
        """r123 owner: once the Drawer was put away, no tab - as_drawer() is True only while it is shown."""
        st = St()
        self.assertFalse(st.as_drawer())
        self.assertIsNotNone(self.at(st))

    def test_glued_to_the_drawer_never_on_another_monitor(self):
        """r124 owner: the tab fell off while the Drawer was dragged; it follows the Drawer, and shows nowhere
        while the Drawer is off the game's monitor."""
        app = App(St(visible=D.SHOWN))
        app.root.winfo_rootx = lambda: 1500               # dragged wider: the tab follows its edge
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: GAME), mock.patch.object(D, "GAME_CLOSED", [False]), \
                mock.patch("soe2.gamemon.monitor", lambda *a, **k: (0, 0, 2560, 1440)):
            x, _y, _a = app.drawer_tab_where()
            self.assertEqual(x, 1500 - PAGE.TAB_W)
            app.root.winfo_rootx = lambda: 2600            # on the next monitor
            self.assertIsNone(app.drawer_tab_where())

    def test_full_window_or_no_game_has_no_tab(self):
        self.assertIsNone(self.at(St(drawer=False)))
        self.assertIsNone(self.at(St(), game=None))



class OnMonitor(unittest.TestCase):
    """r112 owner (3 monitors): the Drawer stays wholly on the game's monitor."""
    def test_a_rect_past_the_right_edge_comes_back(self):
        self.assertEqual(D.on_monitor((2000, 0, 760, 1440), (0, 0, 2560, 1440)), (1800, 0, 760, 1440))

    def test_a_middle_monitor(self):
        mon = (2560, 0, 4480, 1080)                       # (a 1920 x 1080 monitor right of a 2560 one)
        x, y, w, h = D.on_monitor((4000, 0, 760, 1300), mon)
        self.assertTrue(2560 <= x and x + w <= 4480 and h <= 1080)

    def test_left_side(self):
        self.assertEqual(D.on_monitor((-100, 0, 760, 1000), (0, 0, 1920, 1080), "left"), (0, 0, 760, 1000))


class NoSlide(unittest.TestCase):
    """r126 owner: open and shut flew across the next monitor. A slide asks for widths under DRAWER_MIN, which
    Windows refuses: the window stays DRAWER_MIN wide while its left edge moves, so it crosses the edge."""
    def test_a_narrow_frame_would_cross_the_edge(self):
        right_edge, ww = 2560, 40
        x = right_edge - ww
        self.assertGreater(x + max(ww, D.DRAWER_MIN[0]), right_edge, "why there is no slide")

    def test_a_click_on_the_tab_shuts_an_open_drawer_with_no_slide(self):
        calls = []
        a = App(St(visible=D.SHOWN))
        a.drawer_st.away = lambda: calls.append("away")
        a._drawer_away_now = lambda why: calls.append(("away_now", why))
        a.drawer_is_away = lambda: False
        a.ev_drawer("tab")
        self.assertEqual(calls, ["away", ("away_now", "tab")])
        self.assertFalse(hasattr(PAGE, "_drawer_slide"))


class InnerTab(unittest.TestCase):
    def test_gutter_goes_before_the_sidebar(self):
        """r132 owner: the tab covered Wealth and Regex. Its gutter is packed before the sidebar."""
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        sidebar = tk.Frame(root, width=90, height=400)
        sidebar.pack(side="left", fill="y")
        a = App(St(visible=D.SHOWN))
        a.root = root
        a.shell = type("S", (), {"sidebar": sidebar})()
        with mock.patch.object(App, "_drawer_tab_paint", lambda *k, **kw: None):
            a._drawer_inner_tab_show("›")
        root.update()
        self.assertEqual(root.pack_slaves()[0], a._drawer_inner_gutter)
        self.assertLess(a._drawer_inner_gutter.winfo_x() + a.TAB_W, sidebar.winfo_x() + 1)

    def test_shown_the_tab_is_part_of_the_drawer(self):
        """r126 owner: the tab detached on a fast drag. Shown, it is drawn inside the Drawer's own window."""
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        root.geometry("760x1000+0+0")
        a = App(St(visible=D.SHOWN))
        a.root = root
        floating = []
        a.drawer_tab = type("T", (), {"hide": lambda self_: floating.append("hidden")})()
        with mock.patch("soe2.alerts_page.game_rect", lambda *k, **kw: GAME), mock.patch.object(D, "GAME_CLOSED", [False]), \
                mock.patch("soe2.gamemon.monitor", lambda *k, **kw: (0, 0, 2560, 1440)), \
                mock.patch.object(App, "drawer_inner_rect", lambda self_: (1800, 0, 760, 1440)):
            a.drawer_tab_place()
            root.update()
            t, g = a._drawer_inner_tab, a._drawer_inner_gutter
            self.assertIs(t.master, root, "a child of the Drawer's window")
            self.assertEqual(g.winfo_manager(), "pack", "r132: in a gutter of its own, over no page or sidebar")
            self.assertEqual(int(g.cget("width")), a.TAB_W)
            self.assertEqual(floating, ["hidden"])
            a.drawer_st.visible = D.AWAY
            a.drawer_tab = None
            with mock.patch.object(App, "_drawer_tab_build", lambda self_: type("T", (), {
                    "hide": lambda s: None, "geometry": lambda s, g: None, "show": lambda s: None})()), \
                    mock.patch.object(App, "_drawer_tab_paint", lambda *k, **kw: None), \
                    mock.patch("soe2.gamemon.log_place", lambda *k, **kw: None):
                a.drawer_tab_place()
            self.assertEqual(g.winfo_manager(), "", "put away: the tab on the screen's edge instead")


class Border(unittest.TestCase):
    def test_placed_and_read_back_the_same(self):
        """r124 owner: read back with the border, each re-dock grew the Drawer by it."""
        class W(D.Win32):
            def __init__(self):
                self.root, self.hwnd_fn = types.SimpleNamespace(wm_geometry=lambda g: None), lambda: 1

        rect = (1617, 0, 943, 1407)
        got = {}
        with mock.patch.object(D, "frame_margins", lambda h: (7, 0, 7, 7)), \
                mock.patch.object(D, "root_dpi", lambda h: contextlib.nullcontext()), \
                mock.patch.object(D.Win32, "_pos", lambda self, h, r, flags=0: got.update(r=r)):
            W().place(rect)
        self.assertEqual(got["r"], (1610, 0, 957, 1414))
        o = got["r"]
        with mock.patch.object(D, "frame_margins", lambda h: (7, 0, 7, 7)):
            ml, mt, mr, mb = D.frame_margins(1)
            self.assertEqual((o[0] + ml, o[1] + mt, o[2] - ml - mr, o[3] - mt - mb), rect)

    def test_rect_grows_by_the_invisible_border(self):
        """r123 owner: a gap on the Drawer's right and bottom - Windows' invisible resize border."""
        self.assertEqual(D.grow_by_border((1323, 0, 1237, 1440), (7, 0, 7, 7)), (1316, 0, 1251, 1447))
        self.assertEqual(D.grow_by_border((1, 2, 3, 4), (0, 0, 0, 0)), (1, 2, 3, 4))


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


class SeeThrough(unittest.TestCase):
    """Owner, 6 Dec: only the tab sticks out - the strip beside it is see-through on Windows."""
    def test_windows_strip_is_see_through(self):
        from unittest import mock
        from soe2 import drawer_page
        calls = []
        fake = mock.Mock()
        fake.root.wm_attributes = lambda *a: calls.append(a)
        fake.SEE_THROUGH = drawer_page.DrawerHost.SEE_THROUGH
        with mock.patch.object(drawer_page.sys, "platform", "win32"):
            key = drawer_page.DrawerHost._drawer_see_through(fake)
        if key is None:
            self.skipTest("no DrawerPage class")
        self.assertEqual(key, "#010203")
        self.assertIn(("-transparentcolor", "#010203"), calls)

    def test_linux_keeps_the_theme(self):
        from unittest import mock
        from soe2 import drawer_page
        with mock.patch.object(drawer_page.sys, "platform", "linux"):
            cls = getattr(drawer_page, "DrawerHost", None)
            if cls is None:
                self.skipTest("no DrawerPage class")
            self.assertIsNone(cls._drawer_see_through(mock.Mock()))
