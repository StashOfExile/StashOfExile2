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

LAYOUTS = ("compact", "full")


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

    def setUp(self):
        self._old = SETTINGS.get(pcpop.LAYOUT_KEY)
        self.addCleanup(lambda: SETTINGS.__setitem__(pcpop.LAYOUT_KEY, self._old or "compact"))

    def each(self, name):
        """[(layout, card, record)] - one card per layout."""
        out = []
        for lay in LAYOUTS:
            SETTINGS[pcpop.LAYOUT_KEY] = lay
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
            p._pcpop_drag_start(ticks[0])
            for t in ticks[1:3]:
                p.root.winfo_containing = lambda _x, _y, w=t["tl"]: w     # (no real mouse under Xvfb)
                p._pcpop_drag_over(0, 0)
                self.assertEqual(t["cb"].cget("text"), "☑" if to else "☐", lay)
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
            shown = p.pp_card.refs.get("flag_words") if lay == "compact" else p.pp_flag_words
            words = {lb.cget("text"): lb.cget("fg") for lb in shown or ()}
            self.assertEqual(words.get("Fractured"), ink("fractured", P), lay)
            row = next(t for t in p.pp_ticks if "mod" in t and "fractured" in (t["mod"].get("flags") or ()))
            self.assertEqual(row["tl"].cget("fg"), ink("fractured", P), lay + ": the fractured mod's row")

    # f
    def test_f_price_box_stands_out(self):
        for lay, p, _rec in self.each("rare_ring"):
            P = p.pp_P
            box = p.pp_card.refs["price_box"] if lay == "compact" else p.pp_price_box
            self.assertEqual(int(box.cget("highlightthickness")), 2, lay)
            self.assertEqual(box.cget("highlightbackground"), P["accent"], lay)
            self.assertNotEqual(box.cget("bg"), P.get("field", P["bg"]), lay)

    # e (Full): a listing's flag words in color
    def test_e_full_listing_flags_in_color(self):
        SETTINGS[pcpop.LAYOUT_KEY] = "full"
        p, _rec, _t = self.card("rare_ring")
        P = p.pp_P
        f = {"id": "x1", "price": (2, "divine"), "flags": ["fractured", "desecrated", "crafted"],
             "mods": [("", "+95 to maximum Life", "fractured")], "parts": [], "ts": None}
        from soe2.pricecheck_page import RARITY_COL, cur_label
        from soe2.trade import ago
        before = set(labels(p.pp_inner))
        p._pcpop_listing(p.pp_inner, P, f, P["font"], P["font"], cur_label, ago, RARITY_COL)
        new = {lb.cget("text"): lb.cget("fg") for lb in labels(p.pp_inner) if lb not in before}
        for k in ("fractured", "desecrated", "crafted"):
            self.assertEqual(new.get(k.capitalize()), ink(k, P), k)
        p.pcpop_close()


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
        c = w.bar
        grip = c.bbox("ov_grip")
        title = c.bbox("title_text") or [c.bbox(i) for i in c.find_withtag("title") if c.type(i) == "text"][0]
        self.assertIsNotNone(grip)
        self.assertGreater(title[0], grip[2], "the title starts after the grip ends")


if __name__ == "__main__":
    unittest.main()
