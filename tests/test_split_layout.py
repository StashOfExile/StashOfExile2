"""The Split layout (owner decision: Layout and Style are separate choices - Bar, Panel or Split, in every style).
Split replaced the old "flanks" style (removed): a saved one becomes Layout Split, Style Hairline. ⇄ Swap sides flips them; the windows over the game take
the style's palette (and its body font for small text).

    DISPLAY=:99 python3.12 -m unittest tests.test_split_layout"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402

from soe2 import ovlight as OL, ovsplit as SP  # noqa: E402
from soe2.merged_page import LAYOUTS, MergedOverlay  # noqa: E402
from soe2.ova8 import OverlayA8  # noqa: E402
from soe2.ovlight import LightOverlay  # noqa: E402
from soe2.ovquick import OverlayQuick  # noqa: E402
from soe2.ovsplit import SplitOverlay  # noqa: E402

ALL_STYLES = list(OL.STYLES)


class _Notes:
    cfg = {"notes_enabled": True}

    def notes_shown(self):
        return False


class FakeApp(SplitOverlay, LightOverlay, OverlayA8, OverlayQuick, MergedOverlay):
    """The overlay's drawing parts of the App, with the rest stubbed."""

    def __init__(self, root, style="micro", layout="split", swap=False):
        self.root = root
        self.cfg = {"look": style, "layout": layout, "split_swap": swap, "mlocked": True, "clock": True,
                    "lines": {"map": True, "where": True, "session": True, "maps": True, "avg": True, "rank": True}}
        self.overlay = _Notes()
        self._hud_k = 1440 / 1080
        self.tk_ov_lbls, self.tk_ov_alerts, self.tk_ov_clock, self.tk_ov_cv = {}, {}, None, None

    def tracker_cfg(self):
        return self.cfg

    def tracker_save(self):
        pass

    def tracker_numbers(self):
        return {"maps": "6", "avg": "6:01"}

    def ov_spot(self):
        return "bottom"

    def ov_camp_mode(self):
        return False

    def bar_buttons(self):
        return ["notes", "calc", "regex", "rates", "app"]

    def mp_on(self):
        return True

    def mp_bar_bind(self, cv, item):
        cv.addtag_withtag("mg_profit", item)

    def calc_ov_shown(self):
        return False

    def ovr_shown(self):
        return False

    def calc_ov_toggle(self):
        pass

    def ovr_toggle(self):
        pass

    def camp_vendor_toggle(self):
        pass

    def app_show(self, **_kw):
        pass

    def merged_set(self, layout=None):
        if layout in LAYOUTS:
            self.cfg["layout"] = layout
        self.rebuilt = getattr(self, "rebuilt", 0) + 1


def _fresh_caches():
    """Fonts and gear pictures are kept per run (one Tk root in the app); each test class has its own root."""
    from soe2 import gearicon
    OL._FM_CACHE.clear()
    gearicon._CACHE.clear()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _fresh_caches()
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        _fresh_caches()


class Layouts(unittest.TestCase):
    def test_bar_panel_split(self):
        self.assertEqual(list(LAYOUTS.values()), ["Bar", "Panel", "Split"])
        self.assertEqual(LAYOUTS["split"], "Split")

    def test_split_is_not_a_style(self):
        self.assertNotIn("flanks", OL.STYLES)            # (removed: a Layout now)
        self.assertNotIn("Split", OL.STYLES.values())

    def test_names_has_split_and_no_swap(self):
        from soe2 import names
        self.assertIn("Split", names.FEATURES)
        self.assertNotIn("Swap sides", names.FEATURES)             # owner, 25 Dec: "that checkbox can be removed"


class Migration(unittest.TestCase):
    def test_saved_flanks_becomes_split(self):        # (test data: the removed style's key)
        cfg = {"look": "flanks", "layout": "xpbar", "lt_pos": {"flanks": [[1, 2]]}}  # removed: old setting, migration test data
        self.assertTrue(OL.retire_look(cfg))
        self.assertEqual((cfg["look"], cfg["layout"]), ("hairline", "split"))
        self.assertNotIn("lt_pos", cfg)
        self.assertFalse(OL.retire_look(cfg))

    def test_migration_step(self):
        from soe2 import migrations as M
        S = {"tracker": {"look": "flanks", "layout": "panel"}}          # (removed style, test data)
        self.assertIn("split_layout", M.run(S, "settings"))
        self.assertEqual((S["tracker"]["look"], S["tracker"]["layout"]), ("hairline", "split"))

    def test_ov_look_reads_through_it(self):
        a = type("A", (LightOverlay,), {})()
        cfg = {"look": "flanks"}                                          # (removed style, test data)
        a.tracker_cfg = lambda: cfg
        self.assertEqual(a.ov_look(), "hairline")
        self.assertEqual(cfg["layout"], "split")

    def test_gilded_still_falls_back(self):
        self.assertEqual(OL.look_valid("gilded"), "bloodsteel")


class Halves(Base):
    def test_hairline_is_the_old_boxless_look(self):
        P = OL.palette("hairline", OL.DEFAULT_COLORS)
        self.assertEqual(bool(P["boxless"]), OL.can_see_through())
        self.assertIn("hairline", OL.BOXLESS)


class Swap(Base):
    def test_a_half_too_wide_for_beside_the_army_bar_goes_by_the_orb(self):
        x, y = SP.place("left", 384, 72, (0, 0, 2560, 1440))
        self.assertTrue(270 <= x <= 300 and 1150 <= y <= 1165, (x, y))
        x, y = SP.place("right", 384, 72, (0, 0, 2560, 1440))
        self.assertTrue(1860 <= x <= 1880 and 1140 <= y <= 1160, (x, y))
        x, y = SP.place("right", 384, 72, (0, 0, 3440, 1440))         # ultrawide: room for it beside the army bar
        self.assertTrue(1720 + 247 <= x <= 1720 + 260 and y > 1300, (x, y))

    def test_quick_settings_has_no_swap(self):
        from soe2 import ovquick as Q
        self.assertNotIn("Swap sides", Q.QUICK_TIPS)
        self.assertIn("Split", Q.QUICK_TIPS["Layout"])


class Windows(Base):
    """The windows over the game take the overlay's palette - colors, frame - and its body font for small text."""

    def setUp(self):
        from soe2 import overlaywin as OW
        self.OW = OW
        self.was = OW.OV_PAL[0]
        from soe2 import ovskins
        self.P = ovskins.palette("warbanner")
        OW.OV_PAL[0] = lambda: self.P

    def tearDown(self):
        self.OW.OV_PAL[0] = self.was

    def test_pal_is_the_style(self):
        self.assertIs(self.OW.pal(), self.P)
        self.assertEqual(self.OW.body_font(self.P), self.P["body"])

    def test_windows_use_pal_and_body_font(self):
        import inspect
        from soe2 import alertcard, calc, music_page, overlay, ovrates
        for mod, fn in ((calc.CalcOverlay, "calc_ov_build"), (music_page.MusicPage, "music_build"),
                        (ovrates.OverlayRates, "ovr_fill"), (MergedOverlay, "rx_ov_show")):
            src = inspect.getsource(getattr(mod, fn))
            self.assertNotIn('font=(P["font"]', src, f"{fn}: small text in the display font")
        self.assertIn("pal()", inspect.getsource(alertcard.Card.render))
        self.assertIn("skin_inner", inspect.getsource(alertcard.Card.render))
        self.assertIn("body_font", inspect.getsource(overlay))

    def test_quick_settings_takes_the_style(self):
        a = FakeApp(self.root, "warbanner")
        a.ov_look = lambda: "warbanner"
        Q = a.ov_quick_style()
        self.assertEqual((Q["bg"], Q["band"], Q["body"]), (self.P["bg"], self.P["band"], self.P["body"]))

    def test_overlay_window_frame_and_colors(self):
        w = self.OW.OverlayWindow(self.root, "Calculator", "x", (0, 0, None, None), palette=self.OW.pal(),
                                  locked=True)
        try:
            self.assertEqual(w.cget("bg"), self.P["leather"])
            self.assertEqual(w.body.cget("bg"), self.P["bg"])
        finally:
            w.destroy()


if __name__ == "__main__":
    unittest.main()
