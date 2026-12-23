"""r221 owner, A121: "Nothing found here." on an open Runeshape Combinations book with 2 rows, "1x Vorana's Saga" and
"3x Greater Exalted Orb". Its parchment is darker than the books before it, so the parchment test said no book and
the book was never read. The screen is game art: it stays in testdata/screens, outside git; the test skips without it.

    python3.12 -m unittest tests.test_remnant_dark_book"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import remnant as RM  # noqa: E402
from tests import artfixture  # noqa: E402

BOOK = "expedition_book_1221.png"
GROUND = (600, 280, 1286, 762)        # the map's ground right of the book, in the same screen


def screen():
    from PIL import Image
    return Image.open(artfixture.screen(BOOK)).convert("RGB")


def book_area(shot, game_h):
    """The reading area the Read Key looks at, with the cut-out screen at the top left of a game this tall."""
    from PIL import Image
    full = Image.new("RGB", (int(game_h * 16 / 9), game_h), (20, 18, 15))
    full.paste(shot, (0, 0))
    return full.crop(RM.area_rect(RM.AREA, (0, 0, full.width, game_h)))


class DarkBook(unittest.TestCase):
    def test_dark_parchment_is_a_book(self):
        shot = screen()
        for game_h in (shot.height, 1080):
            self.assertGreaterEqual(RM.parchment_share(book_area(shot, game_h)), RM.PARCHMENT, game_h)

    def test_map_ground_is_not(self):
        self.assertLess(RM.parchment_share(screen().crop(GROUND)), RM.PARCHMENT)

    def test_its_two_rows_make_a_book(self):
        rows = [{"text": t, "total": None, "unknown": True} for t in ("1x Vorana's Saga", "3x Greater Exalted Orb")]
        self.assertTrue(RM.is_book(rows, RM.parchment_share(book_area(screen(), 1080))))


class Amounts(unittest.TestCase):
    def test_one_and_three(self):
        self.assertEqual(RM.split_qty("1x Vorana's Saga")[1], 1)
        self.assertEqual(RM.split_qty("lx Vorana's Saga")[1], 1)
        self.assertEqual(RM.split_qty("3x Greater Exalted Orb")[1], 3)

    def test_no_book_screen(self):
        from PIL import Image
        dark_ground = Image.new("RGB", (400, 400), (70, 74, 89))
        self.assertLess(RM.parchment_share(dark_ground), RM.PARCHMENT)


if __name__ == "__main__":
    unittest.main()
