"""A157 2 to 5, Scan stash on his screens of 25 Dec: poe.ninja moved its currency pictures, so nothing but uniques had a
name; runes and soul cores; numbers over gold art; prices big enough to read. The screens and the item pictures are game art:
they stay out of git, and those tests skip without them (artfixture.screen)."""
import json
import os
import tkinter as tk
import unittest
from unittest import mock

import cv2
import numpy as np

import artfixture
import test_any_tab_a156 as A
from soe2 import anytab as AT
from soe2 import favours as FV
from soe2 import gameart as GA
from soe2 import pricecheck_page as PCP
from soe2 import pricetags as PT
from soe2 import stashread as SR
from soe2 import stashscan_page as SP

NINJA = "https://assets.poe.ninja/poe2/items/stackablecurrency/currencyrerollrare.webp"
SITE = GA.CDN + "/gen/image/abc/CurrencyRerollRare.png"


class PictureLinks(unittest.TestCase):
    """The pictures come from the game's own server only. poe.ninja's own server is left out, not the item."""

    def setUp(self):
        p = mock.patch.object(PCP, "static_icons", lambda: {"Chaos Orb": SITE})
        p.start()
        self.addCleanup(p.stop)

    def test_the_trade_sites_link_stands_in(self):
        self.assertEqual(GA.link("Chaos Orb", NINJA), SITE)
        self.assertEqual(GA.link("Chaos Orb", None), SITE)
        self.assertIsNone(GA.url(GA.link("No Such Orb", NINJA)))

    def test_a_link_to_the_games_server_stays(self):
        for link in (GA.CDN + "/gen/image/x/Y.png", "/gen/image/x/Y.png"):
            self.assertEqual(GA.link("Chaos Orb", link), link)

    def test_every_list_of_exchange_items_uses_it(self):
        parts = {"Currency": {"names": {"chaos": "Chaos Orb"}, "images": {"chaos": NINJA}}}
        self.assertEqual(FV.ninja_items(parts), {"chaos": ("Chaos Orb", SITE)})
        from soe2 import rates_view as RV
        from soe2.wealth import WPRICES
        with mock.patch.object(WPRICES, "parts", parts):
            self.assertEqual(RV.picture_paths()["chaos orb"], SITE)


class Reading(unittest.TestCase):
    def test_an_item_a_few_pixels_off_its_cell_is_still_named(self):
        pics = AT.Pictures()
        for i in range(30):
            pics.add([f"Item {i}"], A.art(i))
        for dx, dy in ((0, 0), (-2, -1), (-3, -2), (1, 1)):
            img = np.full((200, 200, 3), 14, np.uint8)
            A.put(img, A.art(7), 60 + dx, 60 + dy, 70, 70)
            A.number(img, "12", 60 + dx, 60 + dy, 1.0)
            got = AT.read(img, AT.Grid("tab", 60, 60, 70.1, 1, 1), pics)
            self.assertEqual([(f.name, f.count) for f in got], [("Item 7", 12)], (dx, dy))

    def test_a_filled_slot_no_layout_knows_is_found(self):
        img = np.full((1440, 2560, 3), 14, np.uint8)
        for x, y in ((120, 300), (400, 300), (650, 700)):
            img[y:y + 70, x:x + 70] = A.NAVY
        self.assertEqual(sorted((x, y) for x, y, _s in AT.slots(img)), [(120, 300), (400, 300), (650, 700)])

    def test_a_faint_digit_counts_only_on_white(self):
        digit = np.zeros((10, 6), np.float32)
        digit[:, 2:4] = 1
        band = np.zeros((20, 20), np.float32)
        self.assertFalse(SR._white(band, digit, 5, 15))
        band[5:15, 5:11] = digit
        self.assertTrue(SR._white(band, digit, 5, 15))


class PriceSize(unittest.TestCase):
    def test_short_words_for_a_small_cell(self):
        self.assertEqual([PT.brief(t) for t in ("4.9c", "0.95ex", "1.9d", "12ex", "<1ex", "?")], ["5c", "1ex", "2d", None, None, None])

    def test_no_price_on_a_quad_tab_is_under_14_px(self):
        try:
            root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(f"no display: {e}")
        self.addCleanup(root.destroy)
        w = PT.sheet(root, 10, 10, 200, 60, [(i * 35, 0, 35, 35, t, "common") for i, t in enumerate(("<1ex", "0.95ex", "4.9c", "?"))], 18)
        for f in w[0]._tag_font:
            self.assertGreaterEqual(abs(int(f.cget("size"))), 14)
            self.assertEqual(f.cget("weight"), "bold")


class HisScreens(unittest.TestCase):
    """Every item on them, checked by eye once."""

    @classmethod
    def setUpClass(cls):
        root = os.path.dirname(artfixture.screen(os.path.join("a157", "01.png")))
        with mock.patch("soe2.config.P", lambda f: os.path.join(root, f)):
            PCP._STATIC.update(key=None, urls={})
            with open(os.path.join(root, "wealth_prices.json"), encoding="utf-8") as f:
                parts = json.load(f)["parts"]
            cls.pics, which, _missing = SP.pictures(parts)
            cls.read = {n: SR.read_any(cv2.imread(os.path.join(root, n + ".png")), cls.pics, which)
                        for n in ("01", "02", "03", "04", "05", "06")}
        PCP._STATIC.update(key=None, urls={})

    def tab(self, n):
        return [(a, b) for a, b, _r in self.read[n]["tab"]["placed"]]

    def test_01_a_normal_tab_all_22(self):
        got = dict(self.read["01"]["grids"])["tab"]
        self.assertEqual(len(got), 22)
        self.assertNotIn(None, [f.name for f in got])
        at = {(f.col, f.row): (f.name, f.count) for f in got}
        for k, v in {(0, 0): ("Orb of Transmutation", 40), (11, 1): ("Greater Jeweller's Orb", 20), (0, 4): ("Chaos Orb", 2),
                     (3, 3): ("Exalted Orb", 4), (11, 9): ("Artificer's Orb", 20), (10, 11): ("Armourer's Scrap", 7)}.items():
            self.assertEqual(at[k], v)

    def test_02_and_06_the_guilds_currency(self):
        want = [("Orb of Transmutation", 41), ("Orb of Augmentation", 4), ("Regal Orb", 18), ("Chaos Orb", 1),
                ("Orb of Alchemy", 23), ("Lesser Jeweller's Orb", 8), ("Regal Shard", 1), ("Mystic Alloy", 1)]
        self.assertEqual(sorted(self.tab("06")), sorted(want))
        self.assertEqual(sorted(self.tab("02")), sorted(want + [("Vaal Orb", 20)]))

    def test_03_uniques(self):
        got = dict(self.read["03"]["grids"])["quad"]
        self.assertGreaterEqual(sum(f.name is not None for f in got), 70)
        self.assertNotIn("Kulemak's Invitation", [f.name for f in got])

    def test_04_runes(self):
        got = dict(self.tab("04"))
        self.assertEqual(len(got), 17)
        self.assertEqual((got["Greater Glacial Rune"], got["Lesser Resolve Rune"], got["Resolve Rune"]), (6, 4, 2))

    def test_05_soul_cores(self):
        self.assertEqual(self.tab("05"), [("Soul Core of Topotante", 1), ("Soul Core of Citaqualotl", 1)])


if __name__ == "__main__":
    unittest.main()
