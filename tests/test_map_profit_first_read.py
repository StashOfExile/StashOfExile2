"""Player report, 21 Dec: with no read before a map, the read after it counted what was already in the inventory,
an Exalted Orb and Tier 10 waystones, as that map's loot. Items you already had are never loot: with no read
before a map, the first read is the starting point and the map claims no loot."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from soe2 import mapprofit as MP  # noqa: E402
from soe2 import topup as TU  # noqa: E402
from soe2.mapprofit_page import MapProfitPage, NOTE_NO_MAP  # noqa: E402
import test_map_profit_noread as NR  # noqa: E402

setUpModule, tearDownModule = NR.setUpModule, NR.tearDownModule
App = NR.App

PLAYER_READ = {"Exalted Orb": 1, "Waystone (Tier 10)": 12}


def patched(reads, logged, reviews, notes):
    seq = [dict(r) for r in reads]
    return [mock.patch.object(MP, "identify", lambda *x, **k: (seq.pop(0), 0)),
            mock.patch.object(MP, "log_add", logged.append),
            mock.patch.object(TU, "learned", lambda: {}),
            mock.patch.object(TU, "cfg", lambda: {"items": []}),
            mock.patch.object(MapProfitPage, "mp_review", lambda s, p: reviews.append(p)),
            mock.patch.object(MapProfitPage, "mp_note", lambda s, t, sub="": notes.append(t))]


class FirstReadIsTheStart(unittest.TestCase):
    def _run(self, reads, steps):
        a = App()
        logged, reviews, notes = [], [], []
        ps = patched(reads, logged, reviews, notes)
        for p in ps:
            p.start()
        try:
            out = steps(a)
        finally:
            for p in reversed(ps):
                p.stop()
        return a, out, logged, reviews, notes

    def test_the_players_case_claims_no_loot(self):
        def steps(a):
            a.mp_area("map", "hideout", ("MapSunTemple", 1), False)      # in, no read first
            a.mp_area("hideout", "map", None, True)                        # back home
            a.mp_seen({"cells": [1]})                                      # 1 Exalted Orb, 12 Tier 10 waystones
            return a.mp_done()
        a, e, logged, reviews, notes = self._run([PLAYER_READ], steps)
        self.assertIsNone(e, "no loot is claimed for a map with no read before it")
        self.assertEqual(logged, [])
        self.assertEqual(reviews, [], "no check window with items you already had")
        self.assertIsNone(a.mp_so_far())
        self.assertEqual(notes, [NOTE_NO_MAP])
        self.assertEqual(a.mp_home["counts"], {"Exalted Orb": 1}, "the read is the next map's start, no waystone")

    def test_the_next_map_counts_from_that_read(self):
        def steps(a):
            a.mp_area("map", "hideout", ("MapSunTemple", 1), False)
            a.mp_area("hideout", "map", None, True)
            a.mp_seen({"cells": [1]})                                      # the starting point
            a.mp_area("map", "hideout", ("MapGrotto", 2), False)
            a.mp_area("hideout", "map", None, True)
            a.mp_seen({"cells": [1]})
            return a.mp_done()
        a, e, logged, reviews, notes = self._run(
            [PLAYER_READ, {"Exalted Orb": 3, "Divine Orb": 1, "Waystone (Tier 10)": 14}], steps)
        self.assertFalse(e.get("est"))
        self.assertEqual(sorted((r[0], r[2] - r[1]) for r in e["rows"]), [("Divine Orb", 1), ("Exalted Orb", 2)])
        self.assertEqual(len(reviews), 1)
        self.assertFalse(any(MP.is_waystone(n) for n in MapProfitPage._mp_gain(reviews[0])))


class SuppliesButton(unittest.TestCase):
    """Owner, 21 Dec: the check window opens Top Up's items window, so supplies kept in the inventory are set there."""

    def test_opens_top_up_items_and_keeps_the_window(self):
        import tkinter as tk
        from tkinter import ttk
        from soe2.app import App as RealApp
        from soe2.config import SETTINGS
        from soe2 import mapprofit_page as MPP
        try:
            root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        root.withdraw()
        old = SETTINGS.get("topup")
        SETTINGS["topup"] = {"on": True, "items": [{"name": "Exalted Orb", "keep": 20}], "below": 0.3}
        try:
            a = RealApp.__new__(RealApp)
            a.root, a.status_text, a.status_until = root, "", 0
            a.look_key_text = lambda: "Ctrl+Shift+R"
            a.mp_price = lambda n: NR.PRICES.get(n)
            a.mp_save = a.mp_paint = lambda: None
            with mock.patch("soe2.alerts_page.game_rect", lambda: None):
                dlg = a.mp_review({"gain": {"Divine Orb": 1}})
            root.update_idletasks()
            before = [str(w) for w in dlg.winfo_children()]
            btns = dlg.winfo_children()[-1].winfo_children()
            self.assertEqual([b.cget("text") for b in btns if str(b.cget("style")) == "Primary.TButton"], ["Save"])
            self.assertEqual(dlg.mp_supplies.cget("text"), MPP.SUPPLIES_BUTTON)
            dlg.mp_supplies.invoke()
            root.update_idletasks()
            w = a.tu_items_win
            self.assertTrue(w.winfo_exists())
            self.assertEqual(w.title(), "Top Up Reminders")
            self.assertTrue(dlg.winfo_exists(), "the check window stays open")
            self.assertEqual([str(x) for x in dlg.winfo_children()], before, "the check window keeps its widgets")
            self.assertIsInstance(dlg.mp_supplies, ttk.Button)
            w.destroy()
            dlg.destroy()
        finally:
            if old is None:
                SETTINGS.pop("topup", None)
            else:
                SETTINGS["topup"] = old
            root.destroy()


if __name__ == "__main__":
    unittest.main()
