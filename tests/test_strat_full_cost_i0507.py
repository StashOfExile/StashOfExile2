"""i0507, owner: "Farming Strategies: next to Cost per map, the full cost of the waystone and tablets for their 10 uses."

The full cost buys every item for as many maps as the longest-lasting item: a tablet with 10 uses and one waystone a
map make 10 maps, so 10 waystones and 1 tablet. Logic only, no tkinter.

    python3.12 -m unittest tests.test_strat_full_cost_i0507"""
import os
import sys
import tempfile
import unittest

os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp(prefix="soe2-fullcost-")
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from soe2.core import stratcost as SC  # noqa: E402


def price(it):
    """MM.item_price's shape: (divines or None, True when poe.ninja's)."""
    return (it.get("est") or {}).get("amount"), False


WAY = {"kind": "waystone", "base": "Waystone (Tier 15)", "est": {"amount": 0.2, "unit": "div"}}
TAB = {"kind": "tablet", "base": "Breach Tablet", "lasts": 10, "est": {"amount": 3, "unit": "div"}}


class FullCost(unittest.TestCase):
    def test_ten_waystones_one_tablet(self):
        c = SC.full_cost([WAY, TAB], price)
        self.assertEqual(c["uses"], 10)
        self.assertAlmostEqual(c["value"], 0.2 * 10 + 3)
        self.assertEqual(c["how"], "10 uses: 10 waystones 0.2 + Breach tablet 3.0, the author's prices.")

    def test_counts_per_map(self):
        c = SC.full_cost([WAY, dict(TAB, count=4)], price)
        self.assertAlmostEqual(c["value"], 2 + 12)
        self.assertIn("4 Breach tablets 3.0", c["how"])

    def test_shorter_tablet_is_bought_again(self):
        short = dict(TAB, base="Ritual Tablet", lasts=4, est={"amount": 1, "unit": "div"})
        c = SC.full_cost([WAY, TAB, short], price)
        self.assertAlmostEqual(c["value"], 2 + 3 + 3 * 1, msg="4 uses for 10 maps: 3 tablets")
        self.assertIn("3 Ritual tablets 1.0", c["how"])

    def test_fragment_each_map(self):
        frag = {"kind": "fragment", "base": "Breachstone", "est": {"amount": 0.5, "unit": "div"}}
        c = SC.full_cost([TAB, frag], price)
        self.assertAlmostEqual(c["value"], 3 + 5)
        self.assertIn("10 Breachstone 0.5", c["how"])

    def test_nothing_lasts_more_than_one_map(self):
        self.assertIsNone(SC.full_cost([WAY], price), "Cost per map already says it all")

    def test_no_prices(self):
        self.assertIsNone(SC.full_cost([dict(TAB, est=None), dict(WAY, est=None)], price))
        self.assertIsNone(SC.full_cost([], price))
        self.assertIsNone(SC.full_cost(None, price))

    def test_unpriced_item_is_left_out(self):
        c = SC.full_cost([dict(WAY, est=None), TAB], price)
        self.assertAlmostEqual(c["value"], 3)

    def test_fragment_at_ninja_price(self):
        frag = {"kind": "fragment", "base": "Breachstone", "est": {"amount": 0.5, "unit": "div"}}
        c = SC.full_cost([TAB, frag], lambda it: (0.4, True) if it["kind"] == "fragment" else price(it))
        self.assertAlmostEqual(c["value"], 3 + 4)
        self.assertTrue(c["how"].endswith("the author's prices; fragments at poe.ninja's price."), c["how"])

    def test_bad_numbers_fail_soft(self):
        odd = dict(TAB, lasts="x", count=None)
        self.assertIsNone(SC.full_cost([odd, WAY], price), "an unreadable uses count means one map")
        self.assertIsNone(SC.full_cost([WAY, TAB], lambda it: (-1, False)))

    def test_no_tkinter(self):
        with open(os.path.join(ROOT, "soe2", "core", "stratcost.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("tkinter", src)


class Tile(unittest.TestCase):
    """The opened strat's Cost per map tile shows the full cost beside its number, with the sum on hover."""

    @classmethod
    def setUpClass(cls):
        import test_strats_find as TF
        cls.TF = TF
        TF.Page.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def open(self, items):
        import tkinter as tk
        from soe2 import moneymakers as MM
        from soe2.config import save_json
        TF = self.TF
        s = dict(TF.strat("full", "Full cost strat", patch="0.5.5"), id="full", items=items)
        save_json(MM.FILE, {"schema": MM.SCHEMA, "revision": 999, "strats": TF.STRATS, "oneliners": []})
        save_json(MM.MINE, [s])
        for w in self.root.winfo_children():
            w.destroy()
        self.app = TF.make_app(self.root)
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        self.app.build_money_window(body)
        self.app.mm_league_set(MM.ALL_LEAGUES)
        self.app.mm_view_set("Mine")
        self.app.mm_open("full|mine")
        for _ in range(6):
            self.root.update()
        cv = self.app.mm_detail_cv
        cv.redraw()
        self.root.update()
        return cv

    def test_beside_cost_per_map(self):
        cv = self.open([WAY, TAB])
        got = [cv.itemcget(i, "text") for i in cv.find_withtag("tile_cost_full")]
        self.assertEqual(got, ["5.0 div for 10 uses"])
        self.assertEqual(cv.tips["tile_cost_full"], "10 uses: 10 waystones 0.2 + Breach tablet 3.0, the author's prices.")
        x0, y0, x1, y1 = cv.tile_boxes["cost"]
        bx = cv.bbox("tile_cost_full")
        self.assertTrue(x0 <= bx[0] and bx[2] <= x1 and y0 <= bx[1] and bx[3] <= y1, "inside the tile")

    def test_price_each_keeps_per_map_and_uses_apart(self):
        cv = self.open([WAY, dict(TAB, count=2)])
        words = [cv.itemcget(i, "text") for i in cv.find_all() if cv.type(i) == "text"]
        self.assertIn("2 per map · 10 uses", words)
        self.assertNotIn("2 per map10 uses", words)

    def test_one_map_items_show_nothing_more(self):
        cv = self.open([WAY])
        self.assertEqual(cv.find_withtag("tile_cost_full"), ())
        self.assertIn("cost", cv.tile_boxes)


if __name__ == "__main__":
    unittest.main()
