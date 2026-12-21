"""r193 owner, step 8, 10 Dec: "Fragments get no trade site link. They're currency exchange items. Missing:
Simulacrum, Raven's Reflection, Breachstone, Kulemak's Invitation, An Audience with the King, Head of the King, Medved's Saga, Vorana's
Saga, Uhtred's Saga, Olroth's Saga, The Triskelion Reforged,"

The 11 are in + Fragment under their league mechanic, spelled as the game spells them. A fragment row in an opened
strat has no Trade site or Regex button, and its price is poe.ninja's Currency Exchange price when the app holds one.

    python3.12 -m unittest tests.test_fragments_exchange_r194"""
import json
import os
import sys
import tempfile
import unittest

os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp(prefix="soe2-test-")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import moneymakers as MM  # noqa: E402

OWNER = ("Simulacrum", "Raven's Reflection", "Breachstone", "Kulemak's Invitation", "An Audience with the King",
         "Head of the King", "Medved's Saga", "Vorana's Saga", "Uhtred's Saga", "Olroth's Saga",
         "The Triskelion Reforged")
# the folder each one's game file sits in, from cxnames.json's game paths
MECHANIC = {"Simulacrum": "Delirium", "Raven's Reflection": "Delirium", "Breachstone": "Breach",
            "Kulemak's Invitation": "Abyss", "An Audience with the King": "Ritual", "Head of the King": "Ritual",
            "Medved's Saga": "Expedition", "Vorana's Saga": "Expedition", "Uhtred's Saga": "Expedition",
            "Olroth's Saga": "Expedition", "The Triskelion Reforged": "Expedition"}


def cx_paths():
    with open(os.path.join(ROOT, "data", "cxnames.json"), encoding="utf-8") as f:
        cx = json.load(f)
    out = {}
    for path, name in cx.items():
        out.setdefault(name, []).append(path)
    return out


class List(unittest.TestCase):
    def test_all_eleven_are_offered(self):
        got = MM.fragments()
        self.assertEqual([n for n in OWNER if n not in got], [])

    def test_each_sits_under_its_mechanic(self):
        group = {n: title for title, names in MM.fragment_groups() for n in names}
        self.assertEqual({n: group.get(n) for n in OWNER}, MECHANIC)

    def test_spelling_is_the_games(self):
        paths = cx_paths()
        for n in OWNER:
            self.assertIn(n, paths, f"{n} is not a game name")

    def test_the_group_matches_the_game_file(self):
        paths = cx_paths()
        hint = {"Delirium": ("Affliction", "Delirium"), "Breach": ("Breach",), "Abyss": ("Abyss",),
                "Ritual": ("Ritual",), "Expedition": ("Expedition",)}
        for n, mech in MECHANIC.items():
            self.assertTrue(any(h in p for p in paths[n] for h in hint[mech]), f"{n}: {paths[n]}")

    def test_no_name_twice(self):
        got = MM.fragments()
        self.assertEqual(len(got), len(set(got)))


class NoTradeLink(unittest.TestCase):
    def test_fragment_links_has_no_trade_site_url(self):
        for n in MM.fragments():
            _rx, url = MM.fragment_links(n, "Standard")
            self.assertIsNone(url, n)


class Price(unittest.TestCase):
    FRAG = {"kind": "fragment", "base": "Breachstone", "count": 2, "est": {"amount": 1.0, "unit": "div"}}
    TAB = {"kind": "tablet", "base": "Breach Tablet", "est": {"amount": 0.3, "unit": "div"}, "lasts": 10}

    def test_a_fragment_takes_poe_ninjas_price(self):
        self.assertEqual(MM.item_price(self.FRAG, lambda n: 0.5 if n == "Breachstone" else None), (0.5, True))

    def test_no_poe_ninja_price_keeps_the_authors(self):
        self.assertEqual(MM.item_price(self.FRAG, lambda n: None), (1.0, False))
        self.assertEqual(MM.item_price(self.FRAG), (1.0, False))

    def test_a_tablet_keeps_the_authors_price(self):
        self.assertEqual(MM.item_price(self.TAB, lambda n: 9.0), (0.3, False))

    def test_a_broken_lookup_keeps_the_authors_price(self):
        def boom(_n):
            raise KeyError("x")
        self.assertEqual(MM.item_price(self.FRAG, boom), (1.0, False))

    def test_cost_per_map_counts_poe_ninjas_fragment_price(self):
        s = {"items": [self.FRAG, self.TAB]}
        got = MM.run_cost(s, exchange=lambda n: 0.5 if n == "Breachstone" else None)
        self.assertAlmostEqual(got["value"], 2 * 0.5 + 0.03)
        self.assertTrue(got["how"].endswith("fragments at poe.ninja's price."), got["how"])
        plain = MM.run_cost(s)
        self.assertAlmostEqual(plain["value"], 2 * 1.0 + 0.03)
        self.assertTrue(plain["how"].endswith(", the author's prices."))


class FakeCv:
    """What _mm_price_rows draws on: records the buttons and tips."""
    def __init__(self):
        self.buttons, self.tips, self.texts = [], {}, []

    def c(self, _role):
        return "#000000"

    def text(self, x, y, t, *a, **k):
        self.texts.append(t)
        return len(self.texts)

    def bbox(self, _i):
        return (100, 0, 140, 20)

    def icon(self, *a, **k):
        return None

    def fit(self, t, *_a):
        return t

    def button(self, x, y, label, tag, cmd, **k):
        self.buttons.append((label, tag))
        return x - 80, y


class StratViewRows(unittest.TestCase):
    def test_a_fragment_row_has_no_trade_site_or_regex_button(self):
        from soe2 import stratview
        page = stratview.StratViews
        s = {"items": [{"kind": "fragment", "base": "Simulacrum", "count": 1, "est": {"amount": 2, "unit": "div"}},
                       {"kind": "tablet", "base": "Delirium Tablet", "est": {"amount": 0.1, "unit": "div"}}]}
        cv = FakeCv()
        old = MM.exchange_price
        MM.exchange_price = lambda n: 0.25 if n == "Simulacrum" else None
        try:
            page._mm_price_rows(object.__new__(page), cv, s, 0, 800, 0)
        finally:
            MM.exchange_price = old
        tags = [t for _l, t in cv.buttons]
        self.assertNotIn("pr0_t", tags, "no trade site link on a fragment")
        self.assertNotIn("pr0_r", tags)
        self.assertIn("pr1_t", tags, "a tablet keeps its trade site link")
        self.assertIn("0.25 div", cv.texts, "the fragment shows poe.ninja's price")
        self.assertEqual(cv.tips.get("pr0_p"), "poe.ninja's Currency Exchange price.")


if __name__ == "__main__":
    unittest.main()
