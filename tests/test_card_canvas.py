"""Price check card on one canvas (owner, 21 Dec 2026: "Yes, canvas rebuild."): card C's body is one canvas; only
the Min and Max boxes are widgets on it. A tick, a fold, a listing opened and a price arriving change items in place;
a resize lays out once with the newest width. The layout math in soe2/core/cardlayout.py is tested on its own.

    DISPLAY=:88 python3.12 -m unittest tests.test_card_canvas"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_pcpop_typing as TY                          # noqa: E402 - fixture items, no network
from soe2.core import cardlayout as L                   # noqa: E402


def fixed(sizes):
    """A measure for the layout tests: each key's (width, height); a wrapped one takes as many lines of 10 px as
    its width needs."""
    def measure(key, avail):
        w, h = sizes.get(key, (0, 0))
        if avail is None or w <= avail:
            return w, h
        lines = -(-w // max(1, avail))
        return avail, h * lines
    return measure


class Layout(unittest.TestCase):
    def test_row_left_right_and_fill(self):
        row = L.Row("r", [L.Cell("a"), L.Cell("b", "right", pad=(4, 0, 0, 0)), L.Cell("c", "fill", wrap=True)],
                      padl=8, padr=8)
        out, end = L.layout(L.Box("root", [row]), 0, 200, fixed({"a": (20, 10), "b": (30, 10), "c": (300, 10)}))
        self.assertEqual(out["a"], (8, 0, 28, 10))
        self.assertEqual(out["b"], (162, 0, 192, 10), "right cells from the right, after their padding")
        self.assertEqual(out["c"][:3], (28, 0, 158), "the fill cell takes what is left")
        self.assertEqual(out["c"][3], 30, "wrapped to 3 lines in 130 px")
        self.assertEqual(end, 30)

    def test_width_changes_only_positions(self):
        root = L.Box("root", [L.Row("r", [L.Cell("c", "fill", wrap=True)]), L.Rule("x", h=1, mt=4)])
        m = fixed({"c": (300, 10)})
        narrow, _e1 = L.layout(root, 0, 100, m)
        wide, _e2 = L.layout(root, 0, 400, m)
        self.assertEqual(set(narrow), set(wide), "the same parts at every width")
        self.assertGreater(narrow["x"][1], wide["x"][1], "narrower: the text takes more lines, the rule moves down")

    def test_hidden_takes_no_room(self):
        a = L.Row("a", [L.Cell("ta")])
        b = L.Row("b", [L.Cell("tb")], hidden=True)
        out, end = L.layout(L.Box("root", [a, b]), 0, 100, fixed({"ta": (10, 10), "tb": (10, 10)}))
        self.assertNotIn("b", out)
        self.assertEqual(end, 10)

    def test_table_columns_line_up(self):
        rows = [[L.Cell("a0"), L.Cell("f0", width=0), L.Cell("w0", align="e")],
                L.Rule("d", h=1),
                [L.Cell("a1"), L.Cell("f1", width=0), L.Cell("w1", align="e")]]
        m = fixed({"a0": (10, 10), "a1": (30, 10), "w0": (20, 10), "w1": (40, 10)})
        out, _end = L.layout(L.Table("t", rows, expand=1), 0, 200, m)
        self.assertEqual(out["a0"][2], 10)
        self.assertEqual(out["w0"][2], out["w1"][2], "the right column's cells end on one line")
        self.assertEqual(out["w0"][0], 180)
        self.assertEqual(out["d"][1], 10, "a rule between the rows")

    def test_centered_row(self):
        row = L.Row("r", [L.Cell("a"), L.Cell("b")], center=True)
        out, _end = L.layout(row, 0, 100, fixed({"a": (20, 10), "b": (20, 10)}))
        self.assertEqual((out["a"][0], out["b"][2]), (30, 70))


class OnCanvas(unittest.TestCase):
    setUpClass = classmethod(TY.Typing.setUpClass.__func__)
    tearDownClass = classmethod(TY.Typing.tearDownClass.__func__)
    card = TY.Typing.card

    def test_one_native_window_in_the_body(self):
        """Only the Min and Max boxes are widgets in the card's body; everything else is a canvas item."""
        for name in ("rare_ring", "rare_amulet_fractured"):
            p, rec, _t = self.card(name)
            kids = p.pp_cv.winfo_children()
            self.assertTrue(kids, name)
            self.assertEqual({k.winfo_class() for k in kids}, {"Entry"}, name)
            self.assertEqual(len(kids), len(p.pp_card.refs["_wins"]), name)
            p.pcpop_close()

    def check_kept(self, before, after, what, new_ok=()):
        self.assertEqual({k: after.get(k) for k in before}, before, f"{what}: every item kept")
        extra = set(after) - set(before)
        self.assertTrue(all(k.startswith(tuple(new_ok)) for k in extra), f"{what}: only its own items are new")

    def test_tick_keeps_every_item(self):
        p, rec, _t = self.card("rare_ring")
        before = p.pp_card.items()
        t = next(t for t in p.pp_ticks if "mod" in t)
        was = p.pp_cv.itemcget(t["cb"], "text")
        TY.click_item(p.pp_cv, t["cb"])
        self.root.update()
        self.assertNotEqual(p.pp_cv.itemcget(t["cb"], "text"), was, "the tick changed")
        self.check_kept(before, p.pp_card.items(), "a tick")

    def test_fold_keeps_every_item(self):
        p, rec, _t = self.card("rare_ring")
        cv, card = p.pp_cv, p.pp_card
        before = card.items()
        boxes = card.refs["props_boxes"]["ilvl"]
        TY.click_item(cv, card.it["props.h.t"])            # Base and Properties folds
        self.root.update()
        self.check_kept(before, card.items(), "a fold")
        self.assertEqual(p.pp_props, {}, "folded: no rows")
        self.assertEqual(cv.itemcget(card.it["p.ilvl.tl"], "state"), "hidden")
        self.assertNotIn(boxes["min"], p.pp_boxes.values(), "a folded box is not on the card")
        TY.click_item(cv, card.it["props.h.t"])            # ... and opens again, the same items
        self.root.update()
        self.check_kept(before, card.items(), "an unfold")
        self.assertIs(p.pp_props["ilvl"]["min"], boxes["min"], "the same box")

    def test_price_and_listings_arriving(self):
        p, rec, _t = self.card("rare_ring")
        rec["state"] = "pricing"
        p.pcpop_fill(rec)
        self.root.update()
        before = p.pp_card.items()
        rec.update(state="done", est=3.5)
        ents = [{"id": "L1", "item": {"typeLine": "Sapphire Ring", "rarity": "Rare",
                                      "explicitMods": ["+50 to maximum Life"]},
                 "listing": {"price": {"amount": 3, "currency": "divine"}}}]
        p.pc_entries = lambda r: (ents, 1, 1)
        p.pcpop_fill(rec)                                  # a price arriving, with a listing
        self.root.update()
        self.check_kept(before, p.pp_card.items(), "a price arriving", new_ok=("l0.", "w0"))
        self.assertEqual(p.pp_cv.itemcget(p.pp_card.refs["msg"], "state"), "hidden")
        self.assertEqual(p.pp_cv.itemcget(p.pp_card.refs["price"], "text"), "≈ 3.5")

    def test_listing_open_and_close(self):
        p, rec, _t = self.card("rare_ring")
        rec.update(state="done", est=3.5)
        e = {"item": {"typeLine": "Sapphire Ring", "rarity": "Rare", "explicitMods": ["+50 to maximum Life"]},
             "listing": {"price": {"amount": 3, "currency": "divine"}}}
        p.pc_entries = lambda r: ([dict(e, id="L1"), dict(e, id="L2")], 2, 2)
        p.pcpop_fill(rec)
        self.root.update()
        card, cv = p.pp_card, p.pp_cv
        before = card.items()
        TY.click_item(cv, card.it["l1.amt"])               # the second listing opens
        self.root.update()
        self.check_kept(before, card.items(), "a listing opened", new_ok=("w1",))
        self.assertEqual(cv.itemcget(card.refs["arrows"][1], "text"), "▾")
        opened = card.items()
        TY.click_item(cv, card.it["l1.amt"])               # ... and closes: hidden, kept
        self.root.update()
        self.assertEqual(card.items(), opened)
        self.assertEqual(cv.itemcget(card.it["w1"], "state"), "hidden")

    def test_resize_keeps_items_and_lays_out_once(self):
        p, rec, _t = self.card("rare_ring")
        card, cv = p.pp_card, p.pp_cv
        before, n = card.items(), card.layouts
        tl = next(t for t in card.shown_ticks() if "mod" in t)["tl"]
        wrap = int(cv.itemcget(tl, "width"))
        for w in (300, 320, 360, 380):                     # a burst of size events, as a drag sends
            p._pcpop_resized(w)
        self.assertEqual(card.layouts, n, "nothing laid out yet")
        self.root.update()
        self.assertEqual(card.layouts, n + 1, "laid out once")
        self.assertEqual(card._width, 380, "with the newest width")
        self.assertEqual(card.items(), before, "the same items")
        self.assertLess(int(cv.itemcget(tl, "width")), wrap, "the text wraps narrower")

    def test_first_show_wraps_at_the_real_width(self):
        p, rec, _t = self.card("rare_ring")
        self.assertEqual(p.pp_card._width, p.pp_cv.winfo_width())
        self.assertGreater(p.pp_card._width, 300)
        self.assertIsNone(p.pp_card._job)




class NarrowRange(unittest.TestCase):
    """r215: on a narrow card a mod's text never runs under its range: the range steps out of the row."""

    def test_optional_cell_leaves_a_narrow_row(self):
        from soe2.core import cardlayout as L
        words = {"t": (60, 14), "r": (40, 14)}

        def measure(key, avail):
            if key == "t":
                return (60, 14) if avail is None or avail >= 60 else (60, 28)
            return words[key]
        row = L.Row("row", [L.Cell("r", "right", optional=True), L.Cell("t", "fill", wrap=True)])
        out, _end = L.layout(row, 0, 80, measure)
        self.assertNotIn("r", out, "no room for both: the range goes")
        out, _end = L.layout(row, 0, 200, measure)
        self.assertIn("r", out, "room for both: the range stays")
        self.assertLessEqual(out["t"][2], out["r"][0])


if __name__ == "__main__":
    unittest.main()
