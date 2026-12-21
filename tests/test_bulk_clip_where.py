"""3.0.6 (owner: Megalomaniacs didn't add; Bulk Pricing takes what Price Checks takes): accept_clip says where each Ctrl+Alt+C copy really went, and a copy that
waits on 'Same item again?' says so over the game too."""
import os
import re
import types
import unittest

from soe2 import app as A

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mega():
    src = open(os.path.join(ROOT, "tests", "fixtures", "pricecheck_items.txt"), encoding="utf-8").read()
    return [b for b in re.split(r"^=== .*$", src, flags=re.M) if "Megalomaniac" in b][0].strip()


def fake(**over):
    f = types.SimpleNamespace(records={}, dup_pending=[], dup_win=None, own_clip=None, status_text="", status_until=0,
                              added=[], notices=[], ADVANCED=A.App.ADVANCED)
    f.fd_capturing = lambda: False
    f.fl_capturing = lambda: False
    f.fl_ed_open = lambda: False
    f.favours_copy_learn = lambda t: False
    f.read_any = A.App.read_any
    f.item_sig = A.App.item_sig
    f.same_records = lambda text, item: A.App.same_records(f, text, item)
    f.show_dup = lambda: setattr(f, "dup_win", object())
    f.dup_notice = lambda it: f.notices.append(it["name"])
    f.add_clean = lambda t: f.added.append(t)
    f.list_src = lambda: "manual"                     # (Bulk Pricing's tab shown: bulk_tabs)
    f.not_priceable_yet = lambda t: None
    f.copy_currency = A.App.copy_currency
    f.status_line_unpriced = lambda t: "not priced"
    f.stack_price = lambda *a, **k: f.notices.append("rate")
    for k, v in over.items():
        setattr(f, k, v)
    return f


class BulkClipWhere(unittest.TestCase):
    def test_new_item_goes_to_bulk_pricing(self):
        f = fake()
        self.assertEqual(A.App.accept_clip(f, mega()), "Bulk Pricing")
        self.assertEqual(len(f.added), 1)

    def test_same_item_waits_and_says_so_over_the_game(self):
        f = fake()
        item = A.App.read_any(mega())
        f.records = {1: {"id": 1, "item": item, "src": "manual"}}
        self.assertIn("Same item again", A.App.accept_clip(f, mega()))
        self.assertEqual(f.added, [])
        self.assertEqual(f.notices, ["Megalomaniac"])

    def test_strat_loot_box_is_named(self):
        f = fake(fl_capturing=lambda: True, fl_take_clip=lambda t: None)
        self.assertEqual(A.App.accept_clip(f, mega()), "the Strat Tracker's loot box")

    def test_same_intake_as_price_checks_no_plain_copy_gate(self):
        """Owner: whatever Price Checks prices, Bulk Pricing prices - a copy without the { } headers too."""
        plain = re.sub(r"\{[^}]*\}\n", "", mega()).replace("Rarity: Unique", "Rarity: Rare")
        f = fake()
        self.assertEqual(A.App.accept_clip(f, plain), "Bulk Pricing")

    def test_currency_gets_its_rate_like_price_checks(self):
        cur = ("Item Class: Stackable Currency\nRarity: Currency\nDivine Orb\n--------\nStack Size: 3/20\n--------\n"
               "Randomises the numeric values of the random modifiers on an item\n")
        f = fake()
        where = A.App.accept_clip(f, cur)
        if A.App.copy_currency(cur):
            self.assertIn("exchange rate", where)
            self.assertEqual(f.added, [])

    def test_megalomaniac_enhancement_copy_is_advanced(self):
        """The game copies a Megalomaniac's passives as '{ Enhancement }' lines - it was turned away as a plain copy."""
        text = ("Item Class: Jewels\nRarity: Unique\nMegalomaniac\nDiamond\n--------\nItem Level: 84\n--------\n"
                "{ Enhancement }\nAllocates Paragon() — Unscalable Value\n{ Enhancement }\n"
                "Allocates Empowering Remnants() — Unscalable Value\n--------\nThe weak imagine; the strong decide.\n"
                "--------\nCorrupted\n")
        self.assertTrue(A.App.ADVANCED.search(text))
        f = fake()
        self.assertEqual(A.App.accept_clip(f, text), "Bulk Pricing")
        it = A.App.read_any(text)
        self.assertTrue(it and any("Paragon" in m["text"] for m in it["mods"]))


    def test_clear_all_asks_only_the_question(self):
        """r211, owner: Clear all's old line about the Mod Book is gone; the question stays."""
        src = open(os.path.join(ROOT, "soe2", "app.py"), encoding="utf-8").read()
        self.assertNotIn("Mod Book is kept", src)
        self.assertIn('askyesno("Clear All", f"Remove all items from {what}?")', src)


if __name__ == "__main__":
    unittest.main()
