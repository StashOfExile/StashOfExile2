"""A110, player request S-2: on Wealth's Overview each section folds with its strip's arrow, and the grip under the
cards drags them taller or shorter, so Items gets the room. Saved per screen size; a double-click resets.

    DISPLAY=:88 python3.12 -m unittest tests.test_wealth_fold_a110"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-a110-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()

import tkinter as tk  # noqa: E402


class WealthFold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.geometry("1600x1000")
        cls.app.shell.open("wealth")
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass
        from soe2 import lineicons
        lineicons._CACHE.clear()

    def setUp(self):
        from soe2.config import SETTINGS
        SETTINGS.pop("wealth_layout", None)
        p = mock.patch("soe2.wealth_page.save_json")
        p.start()
        self.addCleanup(p.stop)
        SETTINGS["wealth_steps_hidden"] = True              # the one status line, as once anything is counted
        self.app.wealth_steps_refresh()
        self.app.wealth_layout_apply()
        self.root.update()

    def test_glance_folds_to_its_strip_and_back(self):
        a = self.app
        tall = a.w_tiles.winfo_reqheight()
        a.wealth_fold("glance")
        self.root.update()
        self.assertTrue(a.w_tiles.folded)
        self.assertLess(a.w_tiles.winfo_reqheight(), tall)
        a.wealth_fold("glance")
        self.root.update()
        self.assertFalse(a.w_tiles.folded)

    def test_cards_fold_and_keep_their_widgets(self):
        a = self.app
        kids = [b for _bar, _t, b in a.w_card_parts]
        a.wealth_fold("cards")
        self.root.update()
        self.assertTrue(all(not b.winfo_manager() for b in kids))
        self.assertFalse(a.w_grip.winfo_manager())
        self.assertTrue(all(bar.title.startswith("▸ ") for bar, _t, _b in a.w_card_parts))
        a.wealth_fold("cards")
        self.root.update()
        self.assertEqual([b for _bar, _t, b in a.w_card_parts], kids)
        self.assertTrue(all(b.winfo_manager() for b in kids))
        self.assertTrue(a.w_grip.winfo_manager())

    def _items_h(self):
        self.root.update()
        return self.app.w_items_vp.winfo_height()

    def test_grip_drag_up_gives_items_the_room(self):
        a = self.app
        cards, kids, chart = a.w_cards, [b for _bar, _t, b in a.w_card_parts], a.w_chart
        before, items = cards.winfo_height(), self._items_h()
        a.wealth_cards_drop(-60)
        self.root.update()
        self.assertEqual(cards.winfo_height(), before - 60)
        self.assertAlmostEqual(self._items_h(), items + 60, delta=4)
        self.assertIs(a.w_cards, cards)
        self.assertIs(a.w_chart, chart)
        self.assertEqual([b for _bar, _t, b in a.w_card_parts], kids)
        self.assertTrue(all(b.winfo_manager() for b in kids))

    def test_grip_drag_down_gives_the_cards_more(self):
        a = self.app
        before, chart = a.w_cards.winfo_height(), a.w_chart.winfo_height()
        a.wealth_cards_drop(80)
        self.root.update()
        self.assertEqual(a.w_cards.winfo_height(), before + 80)
        self.assertGreater(a.w_chart.winfo_height(), chart + 60)

    def test_grip_clamps_to_strips_and_a_line_and_resets(self):
        a = self.app
        natural = a.w_cards.winfo_height()
        a.wealth_cards_drop(-5000)
        self.root.update()
        lo, hi = a._wealth_cards_bounds()
        self.assertEqual(a.w_cards.winfo_height(), lo)
        strip = max(bar.winfo_reqheight() for bar, _t, _b in a.w_card_parts)
        self.assertLess(lo, strip + 80)
        a.wealth_cards_drop(10000)
        self.root.update()
        self.assertEqual(a.w_cards.winfo_height(), hi)
        self.assertGreaterEqual(self._items_h(), 2 * 38)
        a.wealth_cards_reset()
        self.root.update()
        self.assertEqual(a.w_cards.winfo_height(), natural)

    def test_shrunk_cards_never_make_the_page_scroll(self):
        a = self.app
        a.wealth_cards_drop(-5000)
        self.root.update()
        need, view = a.w_ov_area.min_height, a.w_ov_area.canvas.winfo_height()
        self.assertLess(need, view)
        self.assertEqual(a.w_ov_area.inner.winfo_height(), view)
        area = a.w_ov_area                                  # SbGuard may hold the bar up for 2 s while a page settles,
        area._guard.hold = 0.0                              # and Tk 9 on CI flips it more: this tests the settled page
        area._sb_set(*area.canvas.yview())
        self.root.update()
        self.assertEqual(tuple(float(v) for v in area.canvas.yview()), (0.0, 1.0), "nothing to scroll")
        self.assertFalse(area.sb.winfo_ismapped())

    def test_the_saved_height_comes_back_after_a_restart(self):
        from soe2.config import SETTINGS
        from soe2.ui.grip import screen_key
        a = self.app
        a.wealth_cards_drop(-40)
        self.root.update()
        want = a.w_cards.winfo_height()
        self.assertEqual(SETTINGS["wealth_layout"][screen_key(self.root)]["cards_h"], want)
        a.w_cards.grid_propagate(True)                  # as a fresh page: natural height until the layout is applied
        self.root.update()
        a.wealth_layout_apply()
        self.root.update()
        self.assertEqual(a.w_cards.winfo_height(), want)

    def test_saved_per_screen(self):
        from soe2.config import SETTINGS
        from soe2.ui.grip import screen_key
        self.app.wealth_fold("glance")
        self.assertTrue(SETTINGS["wealth_layout"][screen_key(self.root)]["glance"])

    def test_the_grip_reports_one_drop(self):
        from soe2.ui.grip import Grip
        got = []
        g = Grip(self.app.w_ov_area.inner, got.append)
        g.pack(fill="x")
        self.root.update()
        ev = mock.Mock(y_root=500)
        g._start(ev)
        for y in (510, 530, 560):
            g._move(mock.Mock(y_root=y))
        g._end(mock.Mock(y_root=560))
        self.assertEqual(got, [60])
        self.assertIsNone(g._line)
        g.destroy()


if __name__ == "__main__":
    unittest.main()
