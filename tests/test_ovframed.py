"""Bloodsteel and Ledger in the running Overlay: the page's words, clicks, places, and players on a removed style."""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_split_layout as T  # noqa: E402

from soe2 import ovframes as F, ovlight as OL  # noqa: E402
from soe2.ovframed import FramedOverlay  # noqa: E402

GAME = (0, 0, 1920, 1080)


class App(FramedOverlay, T.FakeApp):
    """The Overlay's parts of the App with a session running."""
    camp = False

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.tk_session = mock.Mock(ended=None, paused_at=None, where={"kind": "map"}, maps=[])
        self.did, self._mr_in = [], "Bluff"

    def ov_camp_mode(self):
        return self.camp

    def tracker_numbers(self):
        return {"time": "1:24:07", "maps": "12", "avg": "6:01", "where": "Bluff", "map": "3:12"}

    def rank_text(self, where):
        return "★ A" if where else ""

    def mp_bar_text(self):
        return "+1.2 div"

    def mp_breakdown(self):
        return ["1.2 div"]

    def ov_panel_xy(self, w=0, h=0):
        return 234, 922 - h

    def mg_tool_table(self):
        return {k: (k, lambda k=k: k == "rates", lambda k=k: self.did.append(k)) for k in self.bar_buttons()}


for _name in ("ov_quick_toggle", "tracker_play_click", "maprank_click", "mp_list_open", "merged_close", "overlay_lock",
              "tracker_helpers_paint", "ov_tip_hide"):              # every other action: only noted
    setattr(App, _name, lambda self, *a, _n=_name, **k: self.did.append(_n))


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Running(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        p = mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: GAME)
        p.start()
        self.addCleanup(p.stop)

    def build(self, style, layout, app=None, **cfg):
        a = app or App(self.root, style, layout)
        a.cfg.update(cfg, look=style, layout=layout)
        for _p, w, _cv in getattr(a, "fr_wins", None) or ():
            w.destroy()
        a._hud_k = 1.0
        with mock.patch.object(type(a), "hud_spots", lambda s, layout=None: [(573, 1024, 774, 40)]):
            a._fr_build({"timer": True})
        a.hud_spots = lambda layout=None: [(573, 1024, 774, 40)]
        self.addCleanup(lambda: [w.destroy() for _p, w, _cv in a.fr_wins if w.winfo_exists()])
        for _p, w, _cv in a.fr_wins:                         # (no game is in front in a test: shown by hand)
            w.deiconify()
        self.root.update()
        return a

    def move(self, a, i, x, y):
        w = a.fr_wins[i][1]
        w.geometry(f"+{x}+{y}")
        self.root.update()
        a.fr_moved(a.fr_wins[i][0], x, y)

    def words(self, a):
        return [s for _p, _w, cv in a.fr_wins for _it, s in cv._page.words]

    def click(self, a, tag, slide=0):
        for _p, _w, cv in a.fr_wins:
            if tag in cv._fr_at:
                x0, y0, x1, y1 = cv._fr_at[tag]
                at = {"x": (x0 + x1) // 2, "y": (y0 + y1) // 2, "rootx": 500, "rooty": 500}
                cv.event_generate("<ButtonPress-1>", **at)
                cv.event_generate("<ButtonRelease-1>", **dict(at, rootx=500 + slide))

    def test_a_map_page_says_the_map(self):
        for style in F.STYLES:
            for layout in ("panel", "split", "xpbar"):
                a = self.build(style, layout)
                got = " ".join(self.words(a))
                for w in ("Bluff", "3:12", "1:24:07", "6:01", "12", "+1.2 div", F.BADGE):
                    self.assertIn(w, got, (style, layout))
                self.assertEqual([c for _p, _w, cv in a.fr_wins for c in F.clashes(cv._page)], [], (style, layout))

    def test_a_click_does_its_action_and_a_drag_does_not(self):
        for style in F.STYLES:
            for layout in ("panel", "split", "xpbar"):
                a = self.build(style, layout)
                for tag, did in (("mg_cog", "ov_quick_toggle"), ("fr_play", "tracker_play_click"), ("mg_calc", "calc"),
                                 ("fr_step", "maprank_click"), ("fr_profit", "mp_list_open")):
                    a.did.clear()
                    self.click(a, tag, slide=30)
                    self.assertNotIn(did, a.did, (style, layout, tag))
                    self.click(a, tag)
                    self.assertEqual(a.did.count(did), 1, (style, layout, tag))

    def test_ledgers_two_windows_keep_their_own_places(self):
        a = self.build("ledger", "panel")
        self.assertEqual([p for p, _w, _cv in a.fr_wins], ["campaign", "tools"])
        self.move(a, 1, 900, 300)
        self.move(a, 0, 100, 50)
        a = self.build("ledger", "panel", app=a)
        self.assertEqual(a.fr_saved(GAME), {"campaign": (100, 50), "tools": (900, 300)})
        self.assertIn("+900+300", a.fr_wins[1][1].geometry())
        self.assertIn("+100+50", a.fr_wins[0][1].geometry())
        a = self.build("bloodsteel", "panel", app=a)
        self.assertEqual(len(a.fr_wins), 1)

    def test_a_long_step_wraps_and_is_not_cut(self):
        d = dict(F.SAMPLE, step="Kill Beira of the Rotten Pack (+10% cold res), then take the waypoint")
        for style in F.STYLES:
            for p in [F.draw_bar(tk.Canvas(self.root), style, 1.0, d), F.draw_split(tk.Canvas(self.root), style, 1.0, "run", d),
                      F.draw_panel(tk.Canvas(self.root), style, 1.0, d, F.pieces(style)[0])]:
                self.assertEqual(F.clashes(p), [], style)
                self.assertIn("waypoint", " ".join(s for _it, s in p.words))

    def test_only_what_changed_is_drawn_again(self):
        a = self.build("bloodsteel", "panel")
        cv = a.fr_wins[0][2]
        photo, items = cv._page.photo, [it for it, _s in cv._page.words]
        a.fr_paint(dict(a.tracker_numbers(), time="1:24:08"))
        self.assertIn("1:24:08", self.words(a))
        self.assertIs(cv._page.photo, photo)
        self.assertEqual([it for it, _s in cv._page.words], items)

    def test_paused_and_no_session(self):
        a = self.build("ledger", "panel")
        a.tk_session.paused_at = 5
        a.fr_paint()
        self.assertIn("Resume Session", self.words(a))
        a.tk_session = None
        a.fr_paint()
        self.assertIn("Start Session", self.words(a))


class Moving(unittest.TestCase):
    def test_guildhall_is_gone_and_its_players_get_the_default(self):
        self.assertNotIn("guildhall", OL.STYLES)
        cfg = {"look": "guildhall", "layout": "split"}
        self.assertTrue(OL.retire_look(cfg))
        self.assertEqual(cfg, {"look": "bloodsteel", "layout": "split"})

    def test_a_new_install_starts_with_bloodsteel_as_a_panel_and_a_pick_stays(self):
        cfg = {}
        OL.new_install_look(cfg)
        self.assertEqual(cfg, {"look": "bloodsteel", "layout": "panel"})
        old = {"look": "herald"}
        OL.new_install_look(old)
        self.assertEqual(old, {"look": "herald"})


if __name__ == "__main__":
    unittest.main()
