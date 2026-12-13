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
        self.assertEqual(trade.GEAR_SINGLE, "Skipped: use a single price check")
        self.assertIn("skip=True", src[at:at + 400], "the Status column reads Skipped, never Priced")


class EstimateLine(unittest.TestCase):
    def test_the_words(self):
        self.assertEqual(pricefmt.ESTIMATE, "Estimate")

    def test_on_the_card_in_bulk_and_over_the_game(self):
        card = open(os.path.join(ROOT, "soe2", "pricecheck_page.py"), encoding="utf-8").read()
        self.assertIn("set_cfg(ns.est, text=ESTIMATE)", card)
        self.assertIn('fg=C["accent"]', card[card.index("est = tk.Label(top"):card.index("est = tk.Label(top") + 200])
        self.assertIn("self.bk_price = self.price_card_build(", open(os.path.join(ROOT, "soe2", "bulk_page.py"),
                                                                     encoding="utf-8").read(), "Bulk shares the card")
        pop = open(os.path.join(ROOT, "soe2", "pcpop.py"), encoding="utf-8").read()
        self.assertEqual(pop.count("ESTIMATE"), 2, "the Full card: an import and a use")
        self.assertIn('item["estimate"] = st == "done" and rec.get("est") is not None', pop, "the other card layouts")
        self.assertIn('self.refs["estimate"]', open(os.path.join(ROOT, "soe2", "pccard.py"), encoding="utf-8").read())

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
            self.assertEqual((ns.est.cget("text"), ns.est.winfo_manager()), ("Estimate", "pack"))
            from soe2.style import C
            self.assertEqual(str(ns.est.cget("fg")), C["accent"], "the accent color")
            p.price_card_paint(ns, {"state": "done", "est": None, "item": {"mods": []}})
            self.assertFalse(ns.est.winfo_manager(), "no price: no tag")
        finally:
            root.destroy()


class ColumnsFit(unittest.TestCase):
    """The Bulk Pricing list: the columns fill the width and refit, so every column stays in view."""
    def test_shares(self):
        from soe2.listkit import fit_shares
        self.assertEqual(sum(fit_shares([200, 100, 100], [140, 40, 40], 800)), 800)
        self.assertEqual(fit_shares([200, 100, 100], [140, 40, 40], 800), [400, 200, 200])
        narrow = fit_shares([200, 100, 100], [140, 40, 40], 250)
        self.assertEqual((sum(narrow), narrow[0]), (250, 140), "a column at its floor gives its share away")
        self.assertEqual(fit_shares([200, 100, 100], [140, 40, 40], 200), [140, 40, 40], "floors don't fit: it scrolls")

    def test_the_list_refits_when_it_resizes(self):
        import tkinter as tk
        from tkinter import ttk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2.listkit import fit_columns
        try:
            root.geometry("900x200")
            tv = ttk.Treeview(root, columns=("a", "b", "c"), show="headings")
            for c in ("a", "b", "c"):
                tv.column(c, width=100, stretch=False)
            tv.pack(fill="both", expand=True)
            fit_columns(tv)
            root.update()
            self.assertEqual(sum(int(tv.column(c, "width")) for c in ("a", "b", "c")), tv.winfo_width() - 4)
            root.geometry("500x200")
            root.update()
            root.update()
            self.assertEqual(sum(int(tv.column(c, "width")) for c in ("a", "b", "c")), tv.winfo_width() - 4)
        finally:
            root.destroy()

    def test_a_list_with_a_first_tree_column_fits_too(self):
        """i0502: Play Time's Day column is the tree column; the other columns fill only what it leaves."""
        import tkinter as tk
        from tkinter import ttk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2.listkit import fit_columns
        try:
            root.geometry("900x200")
            tv = ttk.Treeview(root, columns=("a", "b", "c"), show="tree headings")
            tv.column("#0", width=110, stretch=False)
            for c in ("a", "b", "c"):
                tv.column(c, width=100, stretch=False)
            tv.pack(fill="both", expand=True)
            fit_columns(tv)
            root.update()
            used = int(tv.column("#0", "width")) + sum(int(tv.column(c, "width")) for c in ("a", "b", "c"))
            self.assertEqual(used, tv.winfo_width() - 4)
        finally:
            root.destroy()

    def test_a_wide_tree_column_shrinks_with_the_others_when_asked(self):
        """bl-s: Craft Cost's Scan stash list in the Drawer - its Currency tree column took most of the width and
        Now and Used ran past the edge. with_tree fits the tree column too."""
        import tkinter as tk
        from tkinter import ttk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2.listkit import fit_columns
        try:
            root.geometry("280x200")
            tv = ttk.Treeview(root, columns=("a", "b", "c"), show="tree headings")
            tv.column("#0", width=180, stretch=False)
            for c in ("a", "b", "c"):
                tv.column(c, width=64, stretch=False)
            tv.pack(fill="both", expand=True)
            fit_columns(tv, with_tree=True)
            root.update()
            root.update()
            used = int(tv.column("#0", "width")) + sum(int(tv.column(c, "width")) for c in ("a", "b", "c"))
            self.assertEqual(used, tv.winfo_width() - 4)
            self.assertLess(int(tv.column("#0", "width")), 180)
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
