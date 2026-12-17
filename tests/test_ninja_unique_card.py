"""A86: a unique's price check shows its poe.ninja price first, BETA, with its age; nothing when the list is old,
for another league, or the community server is off. No request leaves the PC in these tests."""
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-ninjauniq-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402 - the app starts offline
offline.on()


class Prices:
    def __init__(self, age=600, ours=True):
        self.uniques = {"headhunter": [("leather belt", 120.0, 40, False, "poe.ninja UniqueAccessories")]}
        self._age, self._ours = age, ours

    def age(self):
        return self._age

    def for_league(self):
        return self._ours

    def ensure(self, league):
        return None


class UniqueCard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.app.mm_sync = True
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass

    def paint(self, prices, state="pricing", rarity="Unique"):
        from soe2 import wealth
        box = tk.Frame(self.root)
        ns = self.app.price_card_build(box)
        rec = {"state": state, "item": {"rarity": rarity, "name": "Headhunter", "base": "Leather Belt",
                                        "corrupted": False}}
        self.app._pc_ninja_at = 0
        with mock.patch.object(wealth, "WPRICES", prices):
            self.app.price_card_paint(ns, rec)
        text = ns.why.cget("text")
        box.destroy()
        return text

    def test_ninja_first_while_the_trade_site_searches(self):
        text = self.paint(Prices())
        self.assertTrue(text.startswith("BETA · poe.ninja: "), text)
        self.assertIn("40 listings", text)
        self.assertIn("updated 10 min ago", text)

    def test_old_list_shows_no_price(self):
        self.assertNotIn("poe.ninja", self.paint(Prices(age=7 * 3600)))

    def test_other_league_shows_no_price(self):
        self.assertNotIn("poe.ninja", self.paint(Prices(ours=False)))

    def test_rares_get_no_ninja_line(self):
        self.assertNotIn("poe.ninja", self.paint(Prices(), rarity="Rare"))

    def test_server_off_sends_nothing_to_poe_ninja(self):
        from soe2 import ninja, wealth, board
        ninja.forget()
        sent = []
        with mock.patch.dict(os.environ, {"SOE2_NINJA": ""}), \
                mock.patch.object(board, "configured", return_value=False), \
                mock.patch.object(ninja.requests, "get", side_effect=lambda u, **k: sent.append(u)):
            p = wealth.WealthPrices()
            p.parts, p.ts = {}, 0
            p.ensure("Standard", force=True)
        self.assertEqual(sent, [])
        self.assertIsNone(p.age())

    # A86: a ★ unique in the Ritual favours window gets its poe.ninja price; none when the list is old.
    def rows(self, prices):
        from soe2 import wealth
        got = []
        row = {"name": "Headhunter", "score": 0.9, "box": (0, 0, 40, 40), "belt": True}
        with mock.patch.object(wealth, "WPRICES", prices), \
                mock.patch.object(self.app, "favours_show", lambda g, rows, best=None: got.append((rows, best))):
            self.app.ev_favours((0, 0, 100, 100), [row])
        return got[0]

    def test_star_unique_priced(self):
        prices = Prices()
        prices.named = lambda n: None
        rows, best = self.rows(prices)
        self.assertEqual(rows[0]["each"], 120.0)
        self.assertIs(best, rows[0])

    def test_old_list_star_has_no_price(self):
        prices = Prices(age=7 * 3600)
        prices.named = lambda n: None
        rows, _best = self.rows(prices)
        self.assertIsNone(rows[0]["each"])

    def test_server_off_says_so_in_the_owners_words(self):
        from soe2 import ninja
        from soe2.rates import Rates
        r = Rates.__new__(Rates)
        r.error = str(ninja.NinjaDown("the community server is off"))
        self.assertEqual(r.problem(), "Unable to fetch prices: server offline.")
        self.assertTrue(ninja.offline("HTTPSConnectionPool: Max retries exceeded"))
        self.assertFalse(ninja.offline("poe.ninja sent no currency prices"))


if __name__ == "__main__":
    unittest.main()
