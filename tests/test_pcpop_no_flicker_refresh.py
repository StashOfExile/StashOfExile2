"""Worm, 21 Dec 2026: the price check card's redraw flicker came back. A refresh - a search starting or ending, a
price arriving, more listings, a listing opened - changes the card in place.

Canvas card: the card's canvas items, its Min and Max boxes and the buttons stay the same; more listings add only
their own items; opening a listing adds or shows only its view."""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_pcpop_compact_341 as CC                    # noqa: E402  (its harness: fixture items, no network)
import test_pcpop_typing as TY                          # noqa: E402

ROW = {"price": "3 Divine Orb", "when": "2 h ago", "flags": (), "base": "Sapphire Ring", "rarity": "Rare",
       "props": [], "ilvl": 82, "mods": [("+50 to maximum Life", True, "explicit", "P1")]}
ITEM = {"id": (9, False), "name": "X", "price": "1 div", "basis": "", "type_line": "", "type_meta": "", "mods": [],
        "flags": ()}


class CardInPlace(CC.CardFrame):
    for _n in [n for n in dir(CC.CardFrame) if n.startswith("test_")]:
        locals()[_n] = None

    def test_refresh_keeps_card_rows_and_buttons(self):
        p, rec, _t = self.card("rare_ring")
        items, boxes, foot = p.pp_card.items(), dict(p.pp_boxes), list(p.pp_foot.winfo_children())
        for _ in range(3):                                # a price refresh, the same record
            p.pcpop_fill(rec)
            self.root.update()
        self.assertEqual(p.pp_card.items(), items, "the card's items stay")
        self.assertEqual(p.pp_boxes, boxes, "the Min and Max boxes stay")
        self.assertEqual(list(p.pp_foot.winfo_children()), foot, "the buttons stay")

    def test_more_listings_add_only_their_rows(self):
        card, cv = TY.bare_card(self.root, self._P(), ITEM, [ROW])
        self.addCleanup(cv.destroy)
        before, price = card.items(), card.refs["price"]
        card.show(dict(ITEM, price="2 div"), [ROW, dict(ROW, price="4 Divine Orb")], TY.bare_rows())
        after = card.items()
        self.assertEqual({k: after[k] for k in before}, before, "more listings: every item stays")
        self.assertTrue(all(k.startswith("l1.") for k in set(after) - set(before)), "only the new row's items")
        self.assertIs(card.refs["price"], price)
        self.assertEqual(cv.itemcget(price, "text"), "2")
        self.assertIn("4 Divine Orb", [t for _i, t in TY.canvas_texts(cv)])

    def test_opening_a_listing_keeps_the_card(self):
        card, cv = TY.bare_card(self.root, self._P(), ITEM, [ROW, dict(ROW, price="4 Divine Orb")])
        self.addCleanup(cv.destroy)
        before = card.items()
        card.flip(1)                                       # r212 owner: opening a listing redraws nothing else
        after = card.items()
        self.assertEqual({k: after[k] for k in before}, before, "a listing opened: every item stays")
        self.assertTrue(all(k.startswith("w1") for k in set(after) - set(before)), "only its view is new")
        self.assertIn(1, card.refs["wells"])
        card.flip(1)
        self.assertEqual(card.items(), after, "closed: hidden, kept")
        self.assertEqual(cv.itemcget(card.it["w1"], "state"), "hidden")


if __name__ == "__main__":
    unittest.main()
