"""r110 (owner, 2 Dec, _deploy190 screenshot): the Price check overlay's breaks, each checked in both layouts.

a. drag across ticks sets many    b. Min / Max boxes    c. opens 80% tall, centered    d. flag words in color
e. Similar Listings mods and flags in color    f. the price box stands out    g. the ⠿ grip clear of the title

    python3.12 -m unittest tests.test_pcpop_r110"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_pcpop_typing as TY                          # noqa: E402  (a fixture item, no network)
from soe2 import pccard, pccard_feed as F, pcpop        # noqa: E402
from soe2.config import SETTINGS                        # noqa: E402
from soe2.style import MOD_COL                          # noqa: E402

LAYOUTS = ("card",)                                    # 3.4.12: card C is the only layout


def labels(w):
    out = []

    def walk(x):
        for c in x.winfo_children():
            if isinstance(c, tk.Label):
                out.append(c)
            walk(c)
    walk(w)
    return out


def ink(kind, P):
    return pcpop.ink(MOD_COL[kind], P["bg"])


class Card(unittest.TestCase):
    setUpClass = classmethod(TY.Typing.setUpClass.__func__)
    tearDownClass = classmethod(TY.Typing.tearDownClass.__func__)
    card = TY.Typing.card

    def each(self, name):
        """[(layout, card, record)] - one card per layout."""
        out = []
        for lay in LAYOUTS:
            p, rec, _t = self.card(name)
            out.append((lay, p, rec))
            if lay != LAYOUTS[-1]:
                p.pp_win.withdraw()
        return out

    # a
    def test_a_drag_across_mods(self):
        for lay, p, rec in self.each("rare_ring"):
            ticks = [t for t in p.pp_ticks if "mod" in t]
            self.assertGreaterEqual(len(ticks), 3, lay)
            to = not ticks[0]["on"]
            cv = p.pp_cv
            p._pcpop_drag_start(ticks[0])
            for t in ticks[1:3]:
                p._pcpop_drag_over(*TY.item_root_xy(cv, t["tl"]))      # the mouse over the row's text
                self.assertEqual(cv.itemcget(t["cb"], "text"), "☑" if to else "☐", lay)
            p._pcpop_drag_end(rec)
            on = {id(m) for m in p.pc_ticked(rec)}
            for t in ticks[:3]:
                self.assertEqual(id(t["mod"]) in on, to, lay)

    # b
    def test_b_min_max_boxes(self):
        for lay, p, _rec in self.each("rare_ring"):
            boxes = [t["boxes"] for t in p.pp_ticks if "mod" in t and t.get("boxes")]
            self.assertTrue(boxes, lay)
            self.assertEqual(set(boxes[0]), {"min", "max"}, lay)
            self.assertIsInstance(boxes[0]["min"], tk.Entry, lay)

    # d
    def test_d_flag_words_in_color(self):
        for lay, p, _rec in self.each("rare_amulet_fractured"):
            P = p.pp_P
            cv = p.pp_cv                                  # canvas card: the words are canvas texts
            shown = p.pp_card.refs.get("flag_words")
            words = {cv.itemcget(i, "text"): cv.itemcget(i, "fill") for i in shown or ()}
            self.assertEqual(words.get("Fractured"), ink("fractured", P), lay)
            row = next(t for t in p.pp_ticks if "mod" in t and "fractured" in (t["mod"].get("flags") or ()))
            self.assertEqual(cv.itemcget(row["tl"], "fill"), ink("fractured", P), lay + ": the fractured mod's row")

    # f
    def test_f_price_box_stands_out(self):
        for lay, p, _rec in self.each("rare_ring"):
            P = p.pp_P
            from soe2.ovcard import tokens as T          # r212 owner: the price at the top, big and gold
            refs, cv = p.pp_card.refs, p.pp_cv           # canvas card: the price item right of the picture
            item = refs["price"] if not refs["_msg"] else refs["msg"]
            px0, py0, px1, py1 = cv.bbox(refs["pic"]) if cv.bbox(refs["pic"]) else cv.bbox(p.pp_card.it["pic"])
            x0, y0, _x1, _y1 = cv.bbox(item)
            self.assertGreater(x0, px1, "beside the picture")
            self.assertLess(y0, py1, "on the picture's line")
            if not refs["_msg"]:
                self.assertIn("bold", str(cv.itemcget(item, "font")), lay)
                self.assertEqual(cv.itemcget(item, "fill"), T.PRICE_NUM, lay)


class Listings(unittest.TestCase):
    """e (Compact): Similar Listings keeps each mod's kind and draws it in that color."""

    def test_feed_keeps_the_kinds(self):
        f = {"mods": [("T1", "+95 to maximum Life", "fractured"), ("", "12% increased Cast Speed", "crafted"),
                      ("", "11% chance to Gain Arcane Surge", "desecrated"), ("", "+60 to maximum Mana", "explicit")],
             "parts": [], "flags": ["fractured"]}
        kinds = [m[2] for m in F.listing(f, None, 0, "2 divine", "1 h ago")["mods"]]
        self.assertEqual(kinds, ["fractured", "crafted", "desecrated", "explicit"])

    def test_card_draws_them_in_color(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        self.addCleanup(root.destroy)
        root.withdraw()
        from soe2.overlaywin import pal
        P = pal()
        fr = tk.Frame(root, bg=P["bg"])
        cv = pccard.CardView(fr, P)
        item = {"id": 1, "top": "Rare Gloves", "head": [], "mods": [], "flags": ("fractured", "crafted"),
                "price": "≈ 2 div", "basis": "1 cheapest of 2"}
        lst = [{"price": "2 divine", "when": "", "match": 1, "of": 1, "stats": "", "flags": ("desecrated",),
                "mods": [("+95 to maximum Life", True, "fractured"), ("12% increased Cast Speed", False, "crafted"),
                         ("11% chance to Gain Arcane Surge", True, "desecrated")]}]
        cv.show(item, lst, "compact")
        got = [(lb.cget("fg"), k) for lb, k in cv.refs["listing_mods"]]
        self.assertEqual([c for c, _k in got], [cv.mod_col(k) for _c, k in got])
        self.assertEqual({k for _c, k in got}, {"fractured", "crafted", "desecrated"})
        words = {lb.cget("text"): lb.cget("fg") for lb in cv.refs["flag_words"]}
        self.assertEqual(words["Fractured"], pcpop.ink(MOD_COL["fractured"], P["bg"]))
        self.assertEqual(words["Crafted"], pcpop.ink(MOD_COL["crafted"], P["bg"]))
        self.assertEqual(words["Desecrated"], pcpop.ink(MOD_COL["desecrated"], P["bg"]))


class Opening(unittest.TestCase):
    """c: the card opens 80% of the game's height tall, centered on it, until you move or resize it."""

    def test_centered_geo(self):
        self.assertEqual(pcpop.centered_geo((0, 0, 2560, 1440)), (1065, 144, 430, 1152))
        self.assertEqual(pcpop.centered_geo((1920, 0, 1920, 1080)), (2665, 108, 430, 864))

    def test_an_older_saved_size_is_not_used(self):
        page = next(c for c in vars(pcpop).values() if isinstance(c, type) and hasattr(c, "pcpop_geo"))
        me = type("Me", (page,), {})()
        me.root = type("R", (), {"winfo_screenwidth": lambda s: 2560, "winfo_screenheight": lambda s: 1440})()
        old = SETTINGS.pop(page.GEO_KEY, None), SETTINGS.get("pc_pop_geo")
        try:
            SETTINGS["pc_pop_geo"] = [10, 10, 300, 300]
            from unittest import mock
            with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: (0, 0, 2560, 1440)):
                self.assertEqual(me.pcpop_geo(), (1065, 144, 430, 1152))
                SETTINGS[page.GEO_KEY] = [5, 6, 400, 500]
                self.assertEqual(me.pcpop_geo(), (5, 6, 400, 500))
        finally:
            SETTINGS.pop(page.GEO_KEY, None)
            if old[0] is not None:
                SETTINGS[page.GEO_KEY] = old[0]
            if old[1] is None:
                SETTINGS.pop("pc_pop_geo", None)
            else:
                SETTINGS["pc_pop_geo"] = old[1]


class Grip(unittest.TestCase):
    """g: the ⠿ grip and a left title never overlap."""

    def test_title_clear_of_the_grip(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        self.addCleanup(root.destroy)
        root.withdraw()
        from soe2.overlaywin import OverlayWindow, pal
        w = OverlayWindow(root, "Price check", "⚖", (100, 100, 430, 600), opacity=255, locked=False,
                          palette=pal(), lockable=False)
        root.update()
        self.assertFalse(w.bar.find_withtag("ov_grip"), "r121 owner: no grip - an unlocked window drags from anywhere")


if __name__ == "__main__":
    unittest.main()
