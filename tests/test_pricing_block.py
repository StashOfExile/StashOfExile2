"""Pricing block (owner, 8 Dec 2026): Bulk Pricing leaves rare and unique gear to a single price check; every price
result says it is an estimate; a waystone with a line the app doesn't know still reads."""
import os
import unittest

from soe2 import pricefmt, trade, waystone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rec(src="manual", rarity="Rare", gear=True, gclass="ring", cls="Rings", **more):
    return {"src": src, "item": dict({"gear": gear, "gclass": gclass, "class": cls, "rarity": rarity, "mods": []}, **more)}


class BulkScope(unittest.TestCase):
    def test_rare_and_unique_gear_is_not_searched_in_bulk(self):
        self.assertTrue(trade.bulk_gear(rec()))
        self.assertTrue(trade.bulk_gear(rec(rarity="Unique", gclass="body_armour", cls="Body Armours")))
        self.assertTrue(trade.bulk_gear(rec(src="tab:3")), "every Bulk Pricing list")

    def test_the_single_check_is_untouched(self):
        for src in ("pc", "fav", "ledger"):
            self.assertFalse(trade.bulk_gear(rec(src=src)), src)

    def test_what_bulk_pricing_still_prices(self):
        self.assertFalse(trade.bulk_gear(rec(gclass="jewel", cls="Jewels")), "a rare jewel")
        self.assertFalse(trade.bulk_gear(rec(gear=False, gclass=None, cls="Jewel")), "jewels and tablets by their mods")
        self.assertFalse(trade.bulk_gear(rec(gear=False, gclass=None, cls="Tablet", rarity="Unique")))
        self.assertFalse(trade.bulk_gear(rec(waystone=True, gclass=None, cls="Waystones")))
        for rarity in ("Normal", "Magic", "Gem", "Currency"):
            self.assertFalse(trade.bulk_gear(rec(rarity=rarity)), rarity)
        self.assertFalse(trade.bulk_gear({"src": "manual", "opts": {"rarity": "normal"},
                                          "item": {"gear": True, "gclass": "ring", "rarity": "Rare"}}),
                         "a rare searched as its plain base")

    def test_the_engine_says_so_and_never_searches(self):
        src = open(os.path.join(ROOT, "soe2", "engine.py"), encoding="utf-8").read()
        at = src.index("if bulk_gear(rec):")
        self.assertLess(at, src.index('rec["state"] = "pricing"', at - 200), "before any search starts")
        self.assertIn("label=GEAR_SINGLE", src[at:at + 400])
        self.assertEqual(trade.GEAR_SINGLE, "Gear: use a single price check")


class EstimateLine(unittest.TestCase):
    def test_the_words(self):
        self.assertEqual(pricefmt.ESTIMATE, "Estimate: check the listings before you trade.")

    def test_on_the_card_in_bulk_and_over_the_game(self):
        card = open(os.path.join(ROOT, "soe2", "pricecheck_page.py"), encoding="utf-8").read()
        self.assertIn("set_cfg(ns.est, text=ESTIMATE if priced else \"\")", card)
        self.assertIn("self.bk_price = self.price_card_build(", open(os.path.join(ROOT, "soe2", "bulk_page.py"),
                                                                     encoding="utf-8").read(), "Bulk shares the card")
        pop = open(os.path.join(ROOT, "soe2", "pcpop.py"), encoding="utf-8").read()
        self.assertEqual(pop.count("ESTIMATE"), 4, "Full and Compact: an import and a use each")

    def test_painted_only_with_a_price(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2.pricecheck_page import PriceCheckPage
        try:
            class P(PriceCheckPage):
                def __init__(self):
                    pass
                pc_ticked = lambda self, r: []
                pc_entries = lambda self, r: ([], 12, 5)
                pc_price_how = lambda self, r: ("", "")
                _detail_note = lambda self, r: None
                _pc_why_resized = lambda self, e, lab: None
            p = P()
            ns = p.price_card_build(tk.Frame(root))
            p.price_card_paint(ns, {"state": "done", "est": 2.0, "conf": "high", "total": 12, "item": {"mods": []}})
            self.assertEqual(ns.est.cget("text"), pricefmt.ESTIMATE)
            p.price_card_paint(ns, {"state": "done", "est": None, "item": {"mods": []}})
            self.assertEqual(ns.est.cget("text"), "", "no price: no estimate line")
        finally:
            root.destroy()


WAYSTONE = """Item Class: Waystones
Rarity: Rare
Grim Passage
Waystone (Tier 15)
--------
Waystone Tier: 15
Monster Level: 79
Waystone Drop Chance: +120% (augmented)
Pack Size: +15% (augmented)
Revives Available: 2
--------
Item Level: 81
--------
{ Prefix Modifier "Teeming" }
25% increased Pack Size
--------
Can be used in a Map Device.
"""


class WaystoneNewLine(unittest.TestCase):
    def test_a_line_the_app_does_not_know_is_skipped_not_fatal(self):
        it = waystone.parse_waystone(WAYSTONE)
        self.assertIsNotNone(it)
        shown = {m["shown"] for m in it["mods"] if m.get("endgame")}
        self.assertIn("Pack Size: +15%", shown)
        self.assertIn("Waystone Drop Chance: +120%", shown)
        self.assertIn("Revives Available: 2", shown)
        self.assertFalse(any("Monster Level" in m.get("text", "") and m.get("sid") for m in it["mods"]),
                         "never searched on")
        same = waystone.parse_waystone(WAYSTONE.replace("Monster Level: 79\n", ""))
        self.assertEqual([m["sid"] for m in it["mods"] if m.get("endgame")],
                         [m["sid"] for m in same["mods"] if m.get("endgame")], "the new line changes no search")


if __name__ == "__main__":
    unittest.main()
