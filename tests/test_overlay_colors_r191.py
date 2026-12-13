"""r191 owner, on the Overlay:
- step 3: "see screenshot for campaign -> Campaign window needs to close with esc also like other screens do." The
  Campaign window's Routes list showed light rows with pale text on a light theme.
- step 38: "color inconsistencies on header of quick settings and dropdown box backgrounds". Classic's header and
  dropdowns took the app theme's colors.

    DISPLAY=:88 python3.12 -m unittest tests.test_overlay_colors_r191"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import style as S, themes as TH  # noqa: E402

LIGHT = [t.id for t in TH.ordered() if t.light]


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class OverlayColors191(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.geometry("400x300+0+0")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        S.apply_look(TH.DEFAULT, None)

    def look(self, theme):
        S.apply_look(theme, self.root)
        S.setup_style(self.root)

    def classic(self):
        from soe2 import hudart
        from soe2.overlaywin import OV_PAL, _seed, theme_palette
        was = OV_PAL[0]
        self.addCleanup(lambda: OV_PAL.__setitem__(0, was))

        def P():
            p = hudart.palette(theme_palette())
            _seed(TH, p)
            return p
        OV_PAL[0] = P
        return P()

    def test_quick_settings_header_is_the_styles_own(self):
        from soe2.ovquick import OverlayQuick
        for theme in LIGHT + ["midnight", "emberforge"]:
            with self.subTest(theme=theme):
                self.look(theme)
                P = self.classic()
                Q = OverlayQuick.ov_quick_style(None)
                self.assertEqual(Q["band"], P["bg_top"])
                self.assertNotEqual(Q["band"], TH.ST.theme.c("surface_raised"))

    def test_a_marked_window_counts_as_on_the_overlay(self):
        from soe2 import soft
        w = tk.Toplevel(self.root)
        lab = tk.Label(w)
        self.assertFalse(soft._over_game(lab))
        w._soe2_over_game = True
        self.assertTrue(soft._over_game(lab))
        w.destroy()

    def test_campaign_card_closes_on_esc(self):
        import inspect
        from soe2.campaign_ui import CampaignUI
        src = inspect.getsource(CampaignUI.camp_route_show)
        self.assertIn('"<Escape>"', src)
        self.assertIn("self.camp_route_close()", src)
        self.assertIn("_camp_take_keys", src)


if __name__ == "__main__":
    unittest.main()
