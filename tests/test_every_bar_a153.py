"""A153, owner, 24 Dec 2026: every style's Bar has Bloodsteel's and Ledger's layout, shorter; the Name badge is a small
badge in all of them; the Bar says which key hides it; Split's halves go left and right of the army bar.

    DISPLAY=:88 python3.12 -m unittest tests.test_every_bar_a153"""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_ovframed as V  # noqa: E402
import test_split_layout as T  # noqa: E402

from soe2 import hudart, merged_page as MP, ovbars as B, ovframes as F, ovlight as OL, ovsplit as SP  # noqa: E402

SCREENS = ((2560, 1440), (1920, 1080), (1920, 1200), (2560, 1600), (1680, 1050), (1280, 720), (3840, 2160), (3440, 1440))
NAME = "Cemetery of the Eternals"
CAMP = {"step": "Hand in quests, check boots", "next": "then your waypoint", "at": "2 / 16", "rows": F.SAMPLE["rows"]}


class App(V.App):
    name = "Bluff"

    def tracker_numbers(self):
        return dict(super().tracker_numbers(), where=self.name)

    def fr_camp_part(self):
        return dict(CAMP)


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Bars(T.Base):
    def bar(self, style, screen=(2560, 1440), name="Bluff", camp=False, layout="xpbar", **cfg):
        """The running Overlay's Bar on a game that size. -> (app, its page)"""
        p = mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: (0, 0, *screen))
        p.start()
        self.addCleanup(p.stop)
        a = App(self.root, style, layout)
        a.cfg.update(cfg)
        a.name, a.camp = name, camp
        a._fr_build({"timer": True})
        self.addCleanup(lambda: [w.destroy() for _p, w, _cv in a.fr_wins if w.winfo_exists()])
        return a, a.fr_wins[0][2]._page

    def words(self, p):
        return [s for _it, s in p.words if s]

    def test_every_style_is_one_layout_on_every_screen(self):
        for style in OL.STYLES:
            for screen in SCREENS:
                for camp in (False, True):
                    with self.subTest(style=style, screen=screen, camp=camp):
                        a, p = self.bar(style, screen, NAME, camp)
                        got = self.words(p)
                        for w in ("1:24:07", *(("Hand in quests, check boots", "2 / 16") if camp else (f"{NAME} · ★ A", "3:12", "+1.2 div"))):
                            self.assertIn(w, got)
                        self.assertEqual(got.count(F.BADGE), 1)
                        self.assertEqual(F.clashes(p), [])
                        cv, k = p.cv, p.k
                        for x, y in p.rules:                  # no word runs past a divider
                            for it, s in p.words:
                                x0, y0, x1, y1 = cv.bbox(it)
                                self.assertFalse(x0 + 1 < x * k < x1 - 1 and y0 < y * k < y1, (s, x))
                        self.assertLessEqual(p.pic.width, a.hud_spots("xpbar")[0][2] + 2, "no wider than the experience bar")
                        self.assertLessEqual(p.pic.height, round(51 * MP.hud_k(screen[1])), "and one short window")

    def test_a_dragged_bar_of_an_older_style_stays(self):
        a, p = self.bar("micro", lt_pos={"micro": [[700, 1200]]}, lt_res={"micro": [2560, 1440]})
        x, y = a.fr_wins[0][1].geometry().split("+")[1:]
        was_h = a.hud_spots("xpbar")[0][3]
        self.assertEqual((int(x), int(y) + p.pic.height), (700, 1200 + was_h), "its bottom edge where it was")

    def test_halves_dragged_before_stay(self):
        a, _p = self.bar("micro", layout="split", sp_pos={"run": [300, 1100]}, sp_res=[2560, 1440])
        (_n, run, cv), (_m, tools, _c) = a.fr_wins
        x, y = (int(v) for v in run.geometry().split("+")[1:])
        self.assertEqual((x, y + cv._page.pic.height), (300, 1100 + 72), "its bottom edge where it was")
        self.assertGreater(int(tools.geometry().split("+")[1]), 1280, "the other one at its own place")

    def test_every_style_has_the_same_parts_in_the_same_places(self):
        """A153 27, owner: "they all need to match with their layouts (button placement, etc?)"."""
        for layout in ("split", "panel", "xpbar"):
            spots = {}
            for style in OL.STYLES:
                if (style, layout) == ("ledger", "panel"):   # (its two windows)
                    continue
                a, _p = self.bar(style, layout=layout, camp=True)
                spots[style] = [(sorted(cv._page.spots), cv._page.spots["fr_play" if n != "tools" else "mg_app"], cv._page.pic.size)
                                for n, _w, cv in a.fr_wins]
            want = spots["bloodsteel"]
            for style, got in spots.items():
                with self.subTest(style=style, layout=layout):
                    for (tags, box, size), (t0, b0, s0) in zip(got, want):
                        self.assertEqual((tags, size), (t0, s0))
                        self.assertTrue(all(abs(p - q) <= 14 for p, q in zip(box, b0)), (box, b0))

    def test_a_bar_picked_again_keeps_your_place(self):
        """A157, owner: "One position for every style"; Reset position puts it back."""
        a, _p = self.bar("micro", fr_xy={"xpbar": {"bar": [1, 2]}, "panel": {"tools": [3, 4]}})
        a.cfg["layout"] = "panel"
        for n in ("merged_destroy", "tracker_helpers_destroy", "merged_build", "log_error"):
            setattr(a, n, lambda *x, **k: None)
        a.overlay = mock.Mock(cfg={}, notes=None)
        MP.MergedOverlay.merged_set(a, layout="xpbar")
        self.assertEqual(a.cfg["fr_xy"], {"xpbar": {"bar": [1, 2]}, "panel": {"tools": [3, 4]}})

    def test_both_halves_go_the_same_way(self):
        y = [SP.place(s, w, 72, (0, 0, 2560, 1440), widest=384)[1] for s, w in (("left", 384), ("right", 300))]
        self.assertLess(abs(y[0] - y[1]), 5)

    def test_the_session_on_its_own_leaves_the_bar_in_the_campaign_too(self):
        for camp in (False, True):
            a, p = self.bar("micro", camp=camp, ses_own=True)       # owner, 25 Dec: no timer on its own any more
            self.assertIn("1:24:07", self.words(p))
            a, p = self.bar("micro", camp=camp, lines={"session": False})
            self.assertNotIn("1:24:07", self.words(p))

    def test_the_bar_says_the_key_that_hides_it(self):
        for style in OL.STYLES:
            for key, said in (("F6", "F6"), ("Ctrl+F9", "Ctrl+F9"), ("", "Hide")):
                with self.subTest(style=style, key=key):
                    a, p = self.bar(style, key_overlay=key)
                    self.assertIn(said, self.words(p))
                    self.assertIn("Hide", self.words(p))
                    tip = a.fr_tip("fr_hide")
                    self.assertTrue(tip.endswith("Set the key in Settings › Keybinds."))
                    self.assertEqual("hides or shows" in tip, bool(key))

    def test_the_other_layouts_say_it_too(self):
        for style in OL.STYLES:
            for layout in ("split", "panel"):
                a, _p = self.bar(style, layout=layout, key_overlay="F7")
                got = " ".join(s for _n, _w, cv in a.fr_wins for s in self.words(cv._page))
                self.assertIn("Hide F7", got, (style, layout))

    def test_the_name_badge_stays_small(self):
        for style in OL.STYLES:
            p = F.Page(tk.Canvas(self.root), 1.0)
            P = None if style in F.STYLES else self.bar(style)[0].fr_skin(style)
            x0, y0, x1, y1 = F.badge_box(p, F.look(style, P), 0, 20)
            self.assertEqual(y1 - y0, 13)
            self.assertLess(x1 - x0, 125, style)

    def test_a_lit_tool_is_the_badges_color(self):
        for style in [s for s in OL.STYLES if s not in OL.FRAMED]:
            P = hudart.palette({"warn": "#e0a352"}) if style == "classic" else OL.palette(style, OL.DEFAULT_COLORS)
            S, art = B.Skin(style, P), mock.Mock()
            S.tool(art, None, 0, 0, 24, 19, "calc", "calc", True)
            self.assertEqual((art.icon.call_args.args[4], S.GLOW), (S.HEAD, S.HEAD), style)
            S.tool(art, None, 0, 0, 24, 19, "calc", "calc", False)
            self.assertNotEqual(art.icon.call_args.args[4], S.HEAD, style)

    def test_hairline_has_an_outline_round_its_words_where_there_is_no_box(self):
        with mock.patch.object(OL, "can_see_through", lambda: True):
            P = OL.palette("hairline", OL.DEFAULT_COLORS)
        for draw in (lambda cv, d: F.draw_split(cv, "hairline", 1.0, "run", d, P=P), lambda cv, d: F.draw_panel(cv, "hairline", 1.0, d, P=P)):
            p = draw(tk.Canvas(self.root), F.MAP)
            self.assertTrue(p.halo)
            self.assertEqual(sum(1 for _it, s in p.words if s is None), len(F.OUTLINE) * len(self.words(p)))
            draw(p.cv, dict(F.MAP, session="1:24:08"))
            self.assertIn("1:24:08", self.words(p.cv._page))
        p = F.draw_bar(tk.Canvas(self.root), "hairline", 1.0, F.MAP, P=P)
        self.assertTrue(p.halo, "owner, 25 Dec: see-through like the Panel and Split")

    def test_splits_halves_clear_the_army_bar(self):
        for style in OL.STYLES:
            for screen in SCREENS:
                with self.subTest(style=style, screen=screen):
                    a, _p = self.bar(style, screen, layout="split")
                    size = {part: (cv._page.pic.width, cv._page.pic.height) for part, _w, cv in a.fr_wins}
                    gw, gh = screen
                    for part, side in (("run", "left"), ("tools", "right")):
                        ww, hh = size[part]
                        x, y = SP.place(side, ww, hh, (0, 0, *screen))
                        self.assertTrue(x >= 0 and x + ww <= gw and y + hh <= gh)
                        army = gw / 2 - SP.HALF_ARMY * gh, gw / 2 + SP.HALF_ARMY * gh
                        self.assertTrue(x + ww <= army[0] + 1 or x >= army[1] - 1, (part, x, ww, army))

    def test_on_the_owners_screen_they_sit_beside_it(self):
        for style in OL.STYLES:
            a, _p = self.bar(style, layout="split")
            (_n, run, rcv), (_m, tools, tcv) = a.fr_wins
            rx, ry = (int(v) for v in run.geometry().split("+")[1:])
            tx, ty = (int(v) for v in tools.geometry().split("+")[1:])
            self.assertTrue(700 <= rx and 1015 <= rx + rcv._page.pic.width <= 1032, (style, rx))     # army bar: 1032 to 1526
            self.assertTrue(1526 <= tx <= 1545 and tx + tcv._page.pic.width <= 1857, (style, tx))
            for y, cv in ((ry, rcv), (ty, tcv)):
                self.assertAlmostEqual(y + cv._page.pic.height, 1440 * (1 - SP.ON_XP), delta=2, msg="on the experience bar")


if __name__ == "__main__":
    unittest.main()
