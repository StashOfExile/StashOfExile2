"""3.4.0 owner: the overlay Panel opens at the left of the game, not where the Bar was: just right of the life globe,
above the flask bar (2560 x 1440: x 312..700, y 1025..1230). A place you dragged the Panel to is kept."""
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

HOME = tempfile.mkdtemp(prefix="soe2-panel-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import migrations  # noqa: E402
from soe2.merged_page import MergedOverlay  # noqa: E402
from soe2.tracker_page import TrackerPage  # noqa: E402


class _Win:
    def __init__(self, x, y):
        self.x, self.y, self.gone = x, y, False

    def winfo_ismapped(self):
        return True

    def winfo_width(self):
        return 300

    def winfo_height(self):
        return 40

    def winfo_x(self):
        return self.x

    def winfo_y(self):
        return self.y

    def destroy(self):
        self.gone = True


def closing(built, win, cfg):
    """merged_destroy of a window built for the `built` layout; -> cfg after."""
    me = SimpleNamespace(mg_win=win, mg_win2=None, mg_built_layout=built, mg_built={}, mg_notes_in=False,
                         _gb_h=0, tk_overlay=None, goalbar_destroy=lambda keep_place=True: None, ses_piece_close=lambda: None,
                         tracker_cfg=lambda: cfg, merged_layout=lambda: cfg.get("layout", "xpbar"))
    MergedOverlay.merged_destroy(me)
    return cfg


class Closing(unittest.TestCase):
    def test_closing_the_bar_leaves_the_panels_place_alone(self):
        cfg = closing("xpbar", _Win(573, 1380), {"layout": "panel"})      # (merged_set: the new layout is set)
        self.assertNotIn("mx", cfg)
        self.assertNotIn("my", cfg)

    def test_closing_split_leaves_it_alone(self):
        self.assertNotIn("mx", closing("split", _Win(10, 10), {"layout": "split"}))

    def test_a_dragged_panel_keeps_its_place(self):
        cfg = closing("panel", _Win(900, 200), {"layout": "panel", "mx": 900, "my": 200})
        self.assertEqual((cfg["mx"], cfg["my"]), (900, 200))

    def test_a_panel_never_dragged_saves_no_place(self):
        # (the Windows bug: a rebuild saved wherever the Panel was - Right, then Left, still opened on the right)
        cfg = closing("panel", _Win(2400, 260), {"layout": "panel"})
        self.assertNotIn("mx", cfg)
        self.assertNotIn("my", cfg)


def own_place(rect, spot="left", w=0, h=0, win=False, hwnd=None):
    from unittest import mock
    from soe2 import alerts_page
    seen = {}

    def gr(title="Path of Exile 2", dpi_hwnd=None):
        seen["dpi_hwnd"] = dpi_hwnd
        return rect
    me = SimpleNamespace(ov_spot=lambda: spot, _hwnd=lambda: hwnd,
                         root=SimpleNamespace(winfo_screenwidth=lambda: 2560, winfo_screenheight=lambda: 1440),
                         PANEL_LEFT_X=TrackerPage.PANEL_LEFT_X, PANEL_LEFT_TOP=TrackerPage.PANEL_LEFT_TOP,
                         PANEL_LEFT_BOTTOM=TrackerPage.PANEL_LEFT_BOTTOM)
    me.ov_game_rect = lambda: TrackerPage.ov_game_rect(me)
    with mock.patch.object(alerts_page, "game_rect", gr), \
            mock.patch("soe2.tracker_page.sys.platform", "win32" if win else "linux"):
        return TrackerPage.ov_panel_xy(me, w, h), seen


class OwnPlace(unittest.TestCase):
    def test_by_the_life_globe_at_2560(self):
        (x, y), _s = own_place((0, 0, 2560, 1440))
        self.assertEqual((x, y), (312, 1025))                # (the owner's screenshot)

    def test_its_bottom_above_the_flask_bar(self):
        (x, y), _s = own_place((0, 0, 2560, 1440), w=388, h=205)
        self.assertEqual((x, y + 205), (312, 1230))

    def test_scaled_to_1920(self):
        (x, y), _s = own_place((0, 0, 1920, 1080), h=150)
        self.assertEqual((x, y + 150), (234, 922))

    def test_on_the_games_window_not_the_screen(self):
        (x, y), _s = own_place((2560, 100, 1920, 1080), h=150)     # (the game on a second monitor)
        self.assertEqual((x, y + 150), (2560 + 234, 100 + 922))
        (x, _y), _s = own_place((-1920, 0, 1920, 1080))            # (a monitor left of the main one)
        self.assertEqual(x, -1920 + 234)

    def test_ultrawide_follows_the_height(self):
        (x, _y), _s = own_place((0, 0, 3440, 1440))
        self.assertEqual(x, 312)

    def test_no_game_window_the_main_screen(self):
        (x, y), _s = own_place(None)
        self.assertEqual((x, y), (312, 1025))

    def test_read_in_the_app_windows_dpi_on_windows(self):
        _xy, seen = own_place((0, 0, 2560, 1440), win=True, hwnd=4242)
        self.assertEqual(seen["dpi_hwnd"], 4242)

    def test_right_is_still_right(self):
        (x, _y), _s = own_place((0, 0, 2560, 1440), spot="right", w=300)
        self.assertGreater(x, 2560 * 0.8)

    def test_every_build_puts_it_at_its_own_place_once_laid_out(self):
        import inspect
        src = inspect.getsource(MergedOverlay._merged_build)
        self.assertIn('if "mx" not in cfg:', src)
        self.assertNotIn('if "mx" not in cfg and self.ov_spot() == "right"', src)
        from soe2 import ovlight
        self.assertIn("self.ov_panel_xy(W, H)", inspect.getsource(ovlight))

    def test_kept_on_screen_saves_only_a_dragged_place(self):
        import inspect
        src = inspect.getsource(MergedOverlay._mg_on_screen_now)
        self.assertIn('if "mx" in cfg:', src)


class Migration(unittest.TestCase):
    def others_done(self):
        return [s[0] for s in migrations.STEPS if s[0] != "panel_place_340"]

    def test_the_bars_place_leaves_the_panel(self):
        S = {"tracker": {"layout": "xpbar", "mx": 573, "my": 1380}, "migrations_done": self.others_done()}
        self.assertEqual(migrations.run(S, "settings"), ["panel_place_340"])
        self.assertNotIn("mx", S["tracker"])
        self.assertNotIn("my", S["tracker"])

    def test_saved_places_go_once(self):
        S = {"tracker": {"layout": "panel", "mx": 2400, "my": 260},
             "migrations_done": [s[0] for s in migrations.STEPS if s[0] != "panel_own_place_340"]}
        self.assertEqual(migrations.run(S, "settings"), ["panel_own_place_340"])
        self.assertNotIn("mx", S["tracker"])

    def test_a_panel_keeps_its_place(self):
        S = {"tracker": {"layout": "panel", "mx": 900, "my": 200}, "migrations_done": self.others_done()}
        migrations.run(S, "settings")
        self.assertEqual((S["tracker"]["mx"], S["tracker"]["my"]), (900, 200))


if __name__ == "__main__":
    unittest.main()
