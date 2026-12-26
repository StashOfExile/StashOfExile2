"""A160, the owner's r238 answers: an Essence tab with two items is read, a press costs one read and one core, a click
anywhere over the game or Space takes the prices off, and the line under the stash is easier to read."""
import json
import os
import subprocess
import sys
import tkinter as tk
import unittest
from unittest import mock

import cv2
import numpy as np

import artfixture
import test_any_tab_a156 as A
from soe2 import anytab as AT
from soe2 import pricecheck_page as PCP
from soe2 import pricetags as PT
from soe2 import stashread as SR
from soe2 import stashscan_page as SP

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Load(unittest.TestCase):
    def test_numpy_uses_one_thread_unless_told_otherwise(self):
        """One a core waited on each other while the game ran: a tab took a minute, every core busy."""
        env = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
        code = "import soe2, sys, os; print('numpy' in sys.modules, os.environ['OPENBLAS_NUM_THREADS'])"
        for given, want in ((None, "False 1"), ("3", "False 3")):
            out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60,
                                 env=env if given is None else {**env, "OPENBLAS_NUM_THREADS": given})
            self.assertEqual(out.stdout.strip(), want, out.stderr[-300:])

    def test_bigger_items_are_compared_many_at_a_time(self):
        pics = AT.Pictures()
        for i in range(3):
            pics.add([f"Item {i}"], np.dstack([cv2.resize(A.art(100 + i)[..., :3], (70, 140)), np.full((140, 70), 255, np.uint8)]), 1, 2)
        img = np.random.default_rng(1).integers(0, 255, (700, 700, 3), np.uint8)
        grid, places = AT.Grid("quad", 0, 0, 35, 20, 20), [(c, r) for c in range(5) for r in range(0, 10, 2)]
        one = [AT._again(img, grid, pics, (1, 2), [p])[0] for p in places]
        with mock.patch.object(pics, "scores", wraps=pics.scores) as scores:
            many = AT._again(img, grid, pics, (1, 2), places)
        self.assertEqual(scores.call_count, 2, "25 places, 20 at a time")
        for a, b in zip(one, many):
            self.assertEqual(a[2], b[2])
            self.assertAlmostEqual(a[0], b[0], 4)


class Spot(unittest.TestCase):
    def test_the_tab_is_found_to_the_pixel(self):
        img = np.full((1440, 2560, 3), 14, np.uint8)
        for _n, (x, y, w, h) in SR.TABS["essence"]["slots"]:
            cv2.rectangle(img, (19 + x, 171 + y), (19 + x + w, 171 + y + h), (90, 90, 90), 1)
        for dx, dy in ((0, 0), (1, -5), (-4, 3), (6, 6)):
            p = SR._settle(img, "essence", {"x": 19 + dx, "y": 171 + dy, "k": 1.0})
            self.assertLessEqual(max(abs(p["x"] - 19), abs(p["y"] - 171)), 1, (dx, dy, p))


class Press(A.Flow):
    """The same page as A156's, with these checks."""
    test_a_click_only_gets_it_ready = test_tabs_in_any_order_add_up_and_a_second_read_replaces = None
    test_prices_go_on_the_next_key_or_click = test_not_found_and_pictures_still_loading = None
    test_a_few_in_the_inventory_never_replace_the_count_of_their_own_tab = None

    def test_a_press_while_one_is_read_starts_nothing(self):
        self.p.ss["armed"] = True
        ctx = {"rect": (0, 0, 2560, 1440)}
        self.assertIsNotNone(self.p.stash_scan_job(ctx))
        self.assertEqual(self.p.stash_scan_words()[0], "Reading…")
        for _ in range(10):
            self.assertIsNone(self.p.stash_scan_job(ctx))

    def test_pictures_are_loaded_again_only_when_new_ones_came(self):
        self.p.ss_pics = (AT.Pictures(), None, ["a", "b"])
        with mock.patch("soe2.gameart.cache_file", lambda _link: None):
            self.assertFalse(self.p._ss_pics_new(), "two that never arrive")
        with mock.patch("soe2.gameart.cache_file", lambda link: "b.png" if link == "b" else None):
            self.assertTrue(self.p._ss_pics_new())
        self.p.ss_pics = None
        self.assertTrue(self.p._ss_pics_new())

    def test_a_click_anywhere_over_the_game_takes_the_prices_off(self):
        """His r238 answer: anywhere, not only on the item. Windows: a window that can't be seen covers the game."""
        set_, raised, was = [], [], tk.Toplevel.attributes

        def attributes(win, *a):
            set_.append((win, *a))
            return True if a == ("-topmost",) else was(win, *a)
        with mock.patch.object(PT, "CATCH", True), mock.patch.object(tk.Toplevel, "attributes", attributes), \
                mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: (10, 20, 900, 700)), \
                mock.patch("soe2.alerts_page.force_topmost", raised.append):
            self.p.ss.pop("rect", None)
            self.p.ev_stash_scan_done({"ok": True, "tab": None, "grids": [self.found("tab", ("Orb A", 1, False))]})
        prices, catch = self.p.ss_tags
        self.assertIn((catch, "-alpha", .01), set_)
        self.root.update()
        self.assertEqual((catch.winfo_width(), catch.winfo_height()), (900, 700), "the whole game, not only the squares")
        self.assertLess(raised.index(catch), raised.index(prices), "the prices stand above it")
        catch.event_generate("<Button-1>", x=850, y=650)
        self.root.update()
        self.assertIsNone(self.p.ss_tags)

    def test_the_apps_other_windows_stay_above_it(self):
        raised, a, b, c = [], *(tk.Toplevel(self.root) for _ in range(3))
        names = [str(w) for w in (a, b, c)]
        tops = {a: True, b: False, c: True}
        fake = mock.Mock(tk=mock.Mock(splitlist=lambda v: v, call=lambda *_a: names), nametowidget=self.root.nametowidget)
        under = tk.Toplevel(self.root)
        names.append(str(under))
        with mock.patch.object(tk.Toplevel, "attributes", lambda w, *_a: tops.get(w, True)), \
                mock.patch("soe2.alerts_page.force_topmost", raised.append):
            PT._above(fake, under)
        self.assertEqual(raised, [a, c], "in their order, without the one that isn't kept on top")
        for w in (a, b, c, under):
            w.destroy()

    def test_space_takes_them_off(self):
        from types import SimpleNamespace
        from soe2.app import App
        gone = []
        app = SimpleNamespace(keys=SimpleNamespace(space_last=5.0, esc_last=0, esc_double=0, combo_time=0),
                              stash_scan_moved=lambda: gone.append(1), rm_win=None)
        app.esc_hide_tags = lambda only=None: App.esc_hide_tags(app, only)
        App.copy_mark_check(app)
        App.copy_mark_check(app)
        self.assertEqual(gone, [1], "once a press")

    def test_the_first_line_reads_well(self):
        from soe2.style import C, contrast
        self.p.stash_scan_card()
        self.root.update()
        box = self.p.ss_win.winfo_children()[0]
        self.assertEqual(str(box.cget("highlightbackground")), C["accent"], "the orange edge stays")
        for w in box.winfo_children():
            self.assertGreaterEqual(contrast(str(w.cget("bg")), str(w.cget("fg"))), 7, w.cget("text"))


class HisScreen(unittest.TestCase):
    """His screen of 26 Dec stays out of git; this skips without it."""

    def test_two_essences_are_read_wherever_the_window_sits(self):
        shot = artfixture.screen(os.path.join("a157", "a160_ess.png"))
        root = os.path.dirname(shot)
        with mock.patch("soe2.config.P", lambda f: os.path.join(root, f)):
            PCP._STATIC.update(key=None, urls={})
            with open(os.path.join(root, "wealth_prices.json"), encoding="utf-8") as f:
                pics, which, _missing = SP.pictures(json.load(f)["parts"])
        PCP._STATIC.update(key=None, urls={})
        img = cv2.imread(shot)
        for d in range(4):
            moved = cv2.copyMakeBorder(img, d, 0, d, 0, cv2.BORDER_REPLICATE)[:img.shape[0], :img.shape[1]]
            res = SR.read_any(moved, pics, which)
            self.assertEqual((res["tab"] or {}).get("tab"), "essence", d)
            self.assertEqual([n for _name, n, _box in res["tab"]["placed"]], [1, 1], d)


if __name__ == "__main__":
    unittest.main()
