"""A96, Worm, 20 Dec 2026: "Ritual uniques is global unique drop pool, so if any other expensive uniques show up in
ritual window, it needs to identify them. We can see the expensive uniques list from poe.ninjas info."
Every unique poe.ninja's lists put at RITUAL_MIN_DIV or more gets a ★ in the Favours window, any size, each league;
a cheap one doesn't; with no current price it keeps its ★ and shows no price, as before."""
import base64
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp(prefix="soe2-a96-")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import favours as FV  # noqa: E402
from soe2.core import uniqueprice as UP  # noqa: E402


def icon(name, w, h):
    blob = base64.urlsafe_b64encode(json.dumps([25, 14, {"f": "2DItems/" + name, "w": w, "h": h, "scale": 1,
                                                          "realm": "poe2"}]).encode()).decode().rstrip("=")
    return f"https://web.poecdn.com/gen/image/{blob}/abc123/{name}.png"


ICONS = {"Mageblood": icon("Mageblood", 2, 1), "Kaom's Heart": icon("KaomsHeart", 2, 3),
         "Rite of Passage": icon("RiteOfPassage", 1, 1), "Bluetongue": icon("Bluetongue", 1, 1),
         "Lone Seller": icon("LoneSeller", 1, 1), "Bitterbind Point": icon("Bitterbind", 1, 3)}


class Prices:
    """wealth.Prices as uniqueprice and favours read it: uniques {lower name: [(base, div, listings, corrupted, src)]}."""

    def __init__(self, age=60, league=True):
        self._age, self._league = age, league
        self.parts = {"UniqueArmours": {"icons": ICONS}}
        self.uniques = {
            "mageblood": [("heavy belt", 3200.0, 41, False, "x")],
            "kaom's heart": [("vaal cuirass", 9.5, 12, False, "x")],
            "rite of passage": [("prismatic jewel", 6.0, 30, False, "x")],
            "bluetongue": [("ring", 0.4, 300, False, "x")],
            "lone seller": [("ring", 400.0, 1, False, "x")],
            "bitterbind point": [("spear", 0.2, 80, False, "x"), ("spear", 50.0, 9, True, "x")],
        }

    def for_league(self):
        return self._league

    def age(self):
        return self._age


class Picks(unittest.TestCase):
    def test_size_from_the_picture_address(self):
        real = ("https://web.poecdn.com/gen/image/WzI1LDE0LHsiZiI6IjJESXRlbXMvQXJtb3Vycy9Cb2R5QXJtb3Vycy9VbmlxdWVzL1"
                "BpbGdyaW1zSW1hZ2UiLCJ3IjoyLCJoIjozLCJzY2FsZSI6MSwicmVhbG0iOiJwb2UyIn1d/69db95b9aa/PilgrimsImage.png")
        self.assertEqual(FV.icon_size(real), (2, 3))
        self.assertEqual(FV.icon_size("https://example.invalid/no.png"), (1, 1))

    def test_expensive_not_hand_picked(self):
        got = FV.expensive(Prices())
        self.assertEqual(got, {"Mageblood": (2, 1), "Kaom's Heart": (2, 3), "Rite of Passage": (1, 1)})
        self.assertNotIn("Bluetongue", got, "cheap")
        self.assertNotIn("Lone Seller", got, "one listing is one seller's price")
        self.assertNotIn("Bitterbind Point", got, "only its corrupted line is dear")

    def test_line_moves(self):
        self.assertNotIn("Rite of Passage", FV.expensive(Prices(), min_div=8))

    def test_no_lists_yet_the_old_three(self):
        p = Prices()
        p.uniques = {}
        self.assertEqual(set(FV.expensive(p)), {"Mageblood", "Rite of Passage"}, "Headhunter has no picture here")


class NoCurrentPrice(unittest.TestCase):
    def test_stale_keeps_the_star_without_a_price(self):
        old = Prices(age=UP.STALE + 60)
        self.assertIn("Kaom's Heart", FV.expensive(old), "still marked")
        self.assertIsNone(UP.lookup(old, "Kaom's Heart"), "no price: the tag shows ★ and the name, as before")
        self.assertEqual(UP.lookup(Prices(), "Kaom's Heart")["div"], 9.5)


class AnySize(unittest.TestCase):
    """find_belts compares every block of cells of a ★ unique's size; cheap or other-size blocks are not marked."""

    def setUp(self):
        import numpy as np
        self.np = np
        rng = np.random.default_rng(7)
        self.grid = (0, 0, 70)
        self.img = np.full((70 * 4, 70 * 5, 3), 20, np.uint8)
        self.art = rng.integers(0, 255, (70 * 3, 70 * 2, 3), dtype=np.uint8)
        self.img[70:280, 140:280] = self.art                      # a 2 x 3 item at row 1, column 2

    def refs(self):
        e = FV.EDGE
        return {"Kaom's Heart": ((2, 3), FV.feats(self.art[e:int(3 * 70 * FV.TOP), e:2 * 70 - e]))}

    def test_found_at_its_block(self):
        occ = {(r, c) for r in range(1, 4) for c in range(2, 4)} | {(0, 0)}
        got = FV.find_belts(self.img, self.grid, occ, self.refs())
        self.assertEqual([(n, box) for n, _s, box in got], [("Kaom's Heart", (140, 70, 140, 210))])

    def test_a_cell_its_art_fills_is_no_miss(self):
        """B-4, a player's gold gloves: the color check calls a cell with no backing showing empty."""
        occ = {(r, c) for r in range(1, 3) for c in range(2, 4)}
        got = FV.find_belts(self.img, self.grid, occ, self.refs())
        self.assertEqual([(n, box) for n, _s, box in got], [("Kaom's Heart", (140, 70, 140, 210))])

    def test_with_a_cell_missing_only_a_sure_match_counts(self):
        occ = {(r, c) for r in range(1, 3) for c in range(2, 4)}
        with mock.patch.object(FV, "score", lambda a, b: 0.80):
            self.assertEqual(FV.find_belts(self.img, self.grid, occ, self.refs()), [])
            full = {(r, c) for r in range(1, 4) for c in range(2, 4)}
            self.assertEqual(len(FV.find_belts(self.img, self.grid, full, self.refs())), 1)

    def test_nothing_where_no_cell_holds_an_item(self):
        self.assertEqual(FV.find_belts(self.img, self.grid, set(), self.refs()), [])

    def test_overlap_once(self):
        self.assertTrue(FV._overlap((0, 0, 140, 210), (70, 70, 70, 70)))
        self.assertFalse(FV._overlap((0, 0, 70, 70), (70, 0, 70, 70)))


if __name__ == "__main__":
    unittest.main()
