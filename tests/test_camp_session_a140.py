"""A140, owner, 23 Dec 2026: "no session timer on campaign bar". A running session's timer shows in the campaign in every
layout, as on the map's Bar: on the Bar, or in its own window when the Bar has no room; on the Panel; and on Split."""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import test_split_layout as T  # noqa: E402

CAMP = {"c_zone": "Cemetery of the Eternals · lvl 11", "c_you": "Lvl 12 · 1 over", "c_got": "Points 24/24 · Spirit 100/100 · Res 30/30%",
        "c_act": "0:41:07", "c_lvl": "Lvl 11", "session": "14:47:43", "a8_chip": "● CAMPAIGN", "a8_label": "", "a8_place": "Clearfell",
        "a8_timer": "3:30"}


class Camp(T.FakeApp):
    room = None

    def ov_camp_mode(self):
        return True

    def camp_zone_text(self):
        return CAMP["c_zone"]

    def _camp_fonts(self, P, cv):
        f = self._lt_fm(cv, P, 10)
        return f, f, f, f

    def camp_rows(self, P, width, d=None):
        return [[("Kill the boss", ("Segoe UI", 10), "do")]]

    def camp_draw_lines(self, *a):
        return []

    camp_zone_tip = camp_you_tip = camp_got_tip = camp_act_tip = lambda self: ""
    camp_you_menu = lambda self, e=None: None              # noqa: E731

    def fill(self):
        for k, lab in self.tk_ov_lbls.items():
            lab.config(text=CAMP.get(k, ""))


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class InTheCampaign(T.Base):
    def app(self, style="slate", layout="xpbar"):
        from soe2 import themes as TH
        from soe2.overlaywin import _seed
        a = Camp(self.root, style, layout)
        a.mg_P = P = a.split_palette(style)
        _seed(TH, P)
        cv = tk.Canvas(self.root)
        self.addCleanup(cv.destroy)
        return a, P, cv

    def bar(self, a, P, cv, right):
        return a.a8_camp_bar(cv, P, 8, right, 20, 13, 26, lambda x: None)

    def test_the_bar_has_it_in_every_style(self):
        for style in T.ALL_STYLES:
            with self.subTest(style=style):
                a, P, cv = self.app(style)
                end = self.bar(a, P, cv, None)
                a.fill()
                self.assertIn("session", a.tk_ov_lbls)
                self.assertFalse(a._a8_ses_away)
                self.assertLessEqual(cv.bbox("mg_a8ses")[2], end + 4)

    def test_it_stays_when_the_bar_gets_narrow_and_then_has_its_own_window(self):
        a, P, cv = self.app()
        full = self.bar(a, P, cv, None)
        kept = away = 0
        for right in range(full, 200, -20):
            a.tk_ov_lbls.clear()
            end = self.bar(a, P, cv, right)
            if "session" in a.tk_ov_lbls:
                self.assertEqual(away, 0)
                self.assertLessEqual(end, right)
                kept += 1
            else:
                self.assertTrue(a._a8_ses_away, "never just gone")
                away += 1
        self.assertGreater(kept, 5)
        self.assertGreater(away, 0)
        self.assertNotIn("c_act", a.tk_ov_lbls)

    def test_its_switches_count_in_the_campaign_too(self):
        a, P, cv = self.app()
        a.cfg["ses_own"] = True
        self.bar(a, P, cv, None)
        self.assertNotIn("session", a.tk_ov_lbls)
        a.tk_overlay = object()
        self.assertTrue(a.ses_piece_wanted(), "on its own: its window shows in the campaign")
        a, P, cv = self.app()
        a.cfg["lines"]["session"] = False
        self.bar(a, P, cv, None)
        self.assertNotIn("session", a.tk_ov_lbls)
        self.assertFalse(a._a8_ses_away, "turned off: nowhere")

    def test_the_panels_card_has_it(self):
        a, P, cv = self.app(layout="panel")
        with mock.patch.object(Camp, "camp_line_text_now", staticmethod(lambda: "")):
            y = a.a8_camp_card(cv, P, 10, 380, 40)
        a.fill()
        self.assertIn("session", a.tk_ov_lbls)
        self.assertLessEqual(cv.bbox("mg_a8ses")[3], y)

    def test_split_has_it_in_every_style(self):
        with mock.patch.object(T, "FakeApp", Camp):
            for style in T.ALL_STYLES:
                with self.subTest(style=style):
                    a, f, cv = T.build_half(self.root, style, "run")
                    self.assertIn("session", a.tk_ov_lbls)
                    self.assertLessEqual(cv.bbox("mg_a8ses")[2], int(cv.cget("width")) + 3)
                    f.destroy()


if __name__ == "__main__":
    unittest.main()
