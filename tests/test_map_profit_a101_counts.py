"""A101, Worm 20 Dec: Map Profit misread two maps. A stack of 4 Exalted Orbs counted as 1, a stack of 2 Chaos Orbs
counted as 1, and waystones and an Irradiated Tablet came out as Tier 10 waystones.

Root cause of the stacks: the stack number reader found a learned 1 inside the 4 and called the count sure, so OCR
never read it. The inventory fixtures below are typed from the owner's screenshots bug_mapprofit_1220_b.png and
bug_mapprofit_1220_c.png, not from the app's own read: names come from the check window and the item pictures."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from soe2 import mapprofit as MP  # noqa: E402
from soe2 import topup as TU  # noqa: E402
from soe2.mapprofit_page import MapProfitPage  # noqa: E402
import test_map_profit_noread as NR  # noqa: E402

setUpModule, tearDownModule = NR.setUpModule, NR.tearDownModule

PRICES = dict(NR.PRICES, **{"Arcanist's Etcher": 0.01, "Orb of Transmutation": 0.002, "Chaos Orb": 0.005,
                            "Orb of Alchemy": 0.006, "Regal Shard": 0.001, "Orb of Augmentation": 0.001})


class App(NR.App):
    def mp_price(self, n):
        return PRICES.get(n)


def stack(name, count):
    """A cell with a stack number: sig is the item's name, which the patched Top Up matcher answers."""
    return {"sig": name, "count": count, "sure": count is not None, "shown": True, "img": None}


def bare(kind):
    """A cell with no stack number: gear, a waystone, a tablet."""
    return {"sig": None, "count": 1, "sure": True, "shown": False, "img": kind}


# Typed from bug_mapprofit_1220_b.png, inventory columns 1 and 2 after the map. The two runes are cells no picture
# names in this test, so they stay not known.
CASE_B = [stack(None, 1), bare("Irradiated Tablet"),
          stack("Arcanist's Etcher", 1), bare("gold coin, red backing"),
          stack("Exalted Orb", 4), bare("Waystone XV"),
          stack(None, 1), bare("Waystone XV"),
          stack("Orb of Transmutation", 1), bare("Waystone XV")]
# Typed from bug_mapprofit_1220_c.png, after the map: the currency in rows 4 and 5, the rest gear and waystones.
CASE_C = [bare("amulet"), bare("ring"), bare("belt"), bare("Waystone XV"), bare("spider jewel"), bare("ring"),
          stack("Regal Shard", 1), bare("gold coin, red backing"), bare("Waystone XV"), bare("Waystone XV"),
          stack("Chaos Orb", 2), stack("Orb of Alchemy", 1), stack("Orb of Augmentation", 1)]


def tier_as_read(img):
    """What the waystone reader said on the owner's PC: Tier 10 for the waystones and for the tablet."""
    return 10 if img in ("Waystone XV", "Irradiated Tablet") else None


def run_map(a, before, after):
    reads = [list(before), list(after)]
    with mock.patch.object(TU, "which", lambda s, _t: s), \
            mock.patch.object(TU, "learned", lambda: {"taught": []}), \
            mock.patch.object(TU, "cfg", lambda: {"items": []}), \
            mock.patch.object(MP, "waystone_tier", tier_as_read), \
            mock.patch.object(MP, "log_add", lambda e: None), \
            mock.patch.object(MapProfitPage, "mp_review", lambda *x: None):
        a.mp_seen({"cells": reads.pop(0)})
        a.mp_area("map", "hideout", ("MapSunTemple", 1), False)
        a.mp_area("hideout", "map", None, True)
        a.mp_seen({"cells": reads.pop(0)})
        return a.mp_done()


def gained(e):
    return sorted((r[0], r[2] - r[1]) for r in e["rows"])


class OwnersMaps(unittest.TestCase):
    def test_case_b_counts_all_four_exalted_and_no_waystone(self):
        e = run_map(App(), [], CASE_B)
        self.assertEqual(gained(e), [("Arcanist's Etcher", 1), ("Exalted Orb", 4), ("Orb of Transmutation", 1)])
        self.assertEqual(e["unknown"], 2, "the two runes")

    def test_case_c_counts_both_chaos_orbs(self):
        e = run_map(App(), [], CASE_C)
        self.assertEqual(gained(e), [("Chaos Orb", 2), ("Orb of Alchemy", 1), ("Orb of Augmentation", 1),
                                     ("Regal Shard", 1)])

    def test_map_profit_names_no_waystone_or_tablet(self):
        info = {}
        with mock.patch.object(TU, "which", lambda s, _t: s), mock.patch.object(MP, "waystone_tier", tier_as_read):
            got, _unknown = MP.identify(CASE_B, {"taught": []}, info=info, waystones=False)
        self.assertFalse([n for n in got if MP.is_waystone(n)])
        self.assertEqual(info["skipped"], 5, "tablet, gold coin and 3 waystones")

    def test_top_up_still_names_waystones(self):
        with mock.patch.object(TU, "which", lambda s, _t: s), mock.patch.object(MP, "waystone_tier", tier_as_read):
            got, _unknown = MP.identify(CASE_B, {"taught": []})
        self.assertEqual(got.get("Waystone (Tier 10)"), 4)

    def test_a_stack_number_not_read_is_logged(self):
        info = {}
        cells = [stack("Exalted Orb", None), stack("Chaos Orb", 2)]
        with mock.patch.object(TU, "which", lambda s, _t: s):
            got, _unknown = MP.identify(cells, {"taught": []}, info=info)
        self.assertEqual(got, {"Exalted Orb": 1, "Chaos Orb": 2})
        self.assertEqual(info["unsure"], {"Exalted Orb": 1})


def serif_cell(text):
    """A cell with a serif stack number, as the game draws one: white, dark outline, top left."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype("DejaVuSerif-Bold.ttf", 17)
    im = Image.new("RGB", (70, 70), (14, 10, 30))
    d = ImageDraw.Draw(im)
    d.ellipse((22, 22, 60, 60), fill=(150, 90, 40))
    d.text((4, 3), text, font=f, fill=(240, 240, 240), stroke_width=1, stroke_fill=(0, 0, 0))
    return im


def shapes_of(cell):
    import numpy as np
    run, m = TU.digit_run(cell)
    if m is None:
        return []
    band = (m * 255).astype(np.uint8)
    out = []
    for x, y, w, h in run:
        pic = np.zeros((h + 2, w + 2), np.uint8)
        pic[1:-1, 1:-1] = band[y:y + h, x:x + w]
        out.append(pic)
    return out


class StackNumber(unittest.TestCase):
    def setUp(self):
        try:
            serif_cell("1")
        except OSError:
            self.skipTest("no serif font here")

    def test_a_learned_1_inside_a_4_is_not_sure(self):
        one = {"1": shapes_of(serif_cell("1"))}
        self.assertEqual(TU.read_count(serif_cell("1"), one), (1, True))
        self.assertEqual(TU.read_count(serif_cell("4"), one), (None, False))
        self.assertEqual(TU.read_count(serif_cell("41"), one), (None, False))

    def test_ocr_reads_the_4_and_teaches_it(self):
        from soe2.config import P
        self.addCleanup(lambda: os.path.exists(P(TU.LEARN_FILE)) and os.remove(P(TU.LEARN_FILE)))
        TU.keep_digits(serif_cell("1"), 1)
        got = TU.scan(NR.grid_of(serif_cell("4")), ocr=lambda c: 4)
        self.assertEqual([(g["count"], g["sure"]) for g in got], [(4, True)])
        self.assertEqual(TU.read_count(serif_cell("4")), (4, True), "learned: read without OCR")

    def test_every_learned_digit_still_reads(self):
        import string
        tpls = {}
        for ch in string.digits:
            got = shapes_of(serif_cell(ch))
            if len(got) == 1:
                tpls[ch] = got
        for n in ("1", "4", "7", "10", "14", "41", "38", "99", "100"):
            self.assertEqual(TU.read_count(serif_cell(n), tpls), (int(n), True), n)


if __name__ == "__main__":
    unittest.main()
