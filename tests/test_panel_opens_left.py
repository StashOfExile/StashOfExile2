"""3.4.0 owner: the overlay Panel opens at the left of the game, not where the Bar was. A place you dragged the Panel
to is kept."""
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
                         _gb_h=0, tk_overlay=None, goalbar_destroy=lambda keep_place=True: None,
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


class OwnPlace(unittest.TestCase):
    def test_the_panel_starts_at_the_games_left(self):
        from unittest import mock
        from soe2 import alerts_page
        me = SimpleNamespace(ov_spot=lambda: "left", root=None)
        with mock.patch.object(alerts_page, "game_rect", lambda: (0, 0, 2560, 1440)):
            x, y = TrackerPage.ov_panel_xy(me)
        self.assertLess(x, 2560 * 0.1)
        self.assertLess(y, 1440 * 0.5)


class Migration(unittest.TestCase):
    def others_done(self):
        return [s[0] for s in migrations.STEPS if s[0] != "panel_place_340"]

    def test_the_bars_place_leaves_the_panel(self):
        S = {"tracker": {"layout": "xpbar", "mx": 573, "my": 1380}, "migrations_done": self.others_done()}
        self.assertEqual(migrations.run(S, "settings"), ["panel_place_340"])
        self.assertNotIn("mx", S["tracker"])
        self.assertNotIn("my", S["tracker"])

    def test_a_panel_keeps_its_place(self):
        S = {"tracker": {"layout": "panel", "mx": 900, "my": 200}, "migrations_done": self.others_done()}
        migrations.run(S, "settings")
        self.assertEqual((S["tracker"]["mx"], S["tracker"]["my"]), (900, 200))


if __name__ == "__main__":
    unittest.main()
