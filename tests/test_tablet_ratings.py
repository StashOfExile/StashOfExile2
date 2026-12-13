"""Tablet per-type ratings: soe2/core/tablet_ratings.py and its builder, tools/build_tablet_ratings.py.

Each tablet type has its own list of the mods that roll on it, each with a rating and the sources behind it. Only
the shipped rules, the owner's own rating or enough market listings set a rating; an outside sheet never does, it
only makes a proposal for the owner.

    python3.12 -m unittest tests.test_tablet_ratings          (or tests/runall.sh test_tablet_ratings)"""
import json
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-tabr-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2.core import tablet_ratings as TR      # noqa: E402

GAME = {"Abyss Tablet": {"Prefix": ["(5—7)% increased Pack Size in Map"],
                         "Suffix": ["Map has (1—2) additional random Modifiers",
                                    "Abyss Pits in Map are twice as likely to have Rewards"]},
        "Temple Tablet": {"Prefix": ["(5—7)% increased Pack Size in Map"],
                          "Suffix": ["(8—12)% chance to add a Vaal Beacon Unique Monster to the Map"]}}
SHIPPED = {"map has # additional random modifiers": "high", "abyss pits in map are twice as likely to have rewards": "high"}


def _json(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return json.load(f)


def shipped(key):
    return SHIPPED.get(key, "normal")


class Keys(unittest.TestCase):
    def test_ranges_and_numbers_become_one_mark(self):
        self.assertEqual(TR.line_key("Map has (1—2) additional random Modifiers"), "map has # additional random modifiers")
        self.assertEqual(TR.line_key("Map has 2 additional random Modifiers"), "map has # additional random modifiers")
        self.assertEqual(TR.line_key("(30—20)% reduced Tribute"), "#% reduced tribute")

    def test_type_name(self):
        self.assertEqual(TR.type_name("Abyss Tablet"), "Abyss")

    def test_key_matches_the_mod_book_key_on_every_game_line(self):
        from soe2 import mods
        game = _json("modlists.json")["tablets"]
        for base, sides in game.items():
            for line in sides.get("Prefix", []) + sides.get("Suffix", []):
                want = mods.norm(TR.collapse_ranges(line))
                self.assertEqual(TR.line_key(line), want, line)


class Build(unittest.TestCase):
    def test_each_type_lists_its_own_mods_with_the_shipped_rating(self):
        t = TR.build(GAME, shipped)
        self.assertEqual(sorted(t), ["Abyss", "Temple"])
        e = t["Abyss"]["map has # additional random modifiers"]
        self.assertEqual(e["rating"], "high")
        self.assertEqual(e["affix"], "Suffix")
        self.assertEqual(e["sources"], [{"source": "shipped", "said": "high", "points": 1, "note": TR.SHIPPED_NOTE}])
        self.assertNotIn("map has # additional random modifiers", t["Temple"])

    def test_owner_top_tier_keeps_or_sets_high_and_is_recorded(self):
        own = [{"types": ["Abyss"], "text": "Map has # additional random Modifiers", "tier": "S", "note": "n"}]
        e = TR.build(GAME, shipped, owner=own)["Abyss"]["map has # additional random modifiers"]
        self.assertEqual(e["rating"], "high")
        self.assertEqual([s["source"] for s in e["sources"]], ["shipped", "owner"])
        self.assertEqual(TR.points(e), 2)

    def test_owner_middle_or_low_tier_never_moves_the_shipped_rating(self):
        own = [{"types": ["Temple"], "text": "#% chance to add a Vaal Beacon Unique Monster to the Map", "tier": "D",
                "note": "n"}]
        e = TR.build(GAME, shipped, owner=own)["Temple"]["#% chance to add a vaal beacon unique monster to the map"]
        self.assertEqual(e["rating"], "normal")
        self.assertEqual(e["sources"][-1]["said"], "D")

    def test_owner_all_types(self):
        own = [{"types": ["All"], "text": "#% increased Pack Size in Map", "tier": "A", "note": "n"}]
        t = TR.build(GAME, shipped, owner=own)
        self.assertEqual(t["Abyss"]["#% increased pack size in map"]["rating"], "high")
        self.assertEqual(t["Temple"]["#% increased pack size in map"]["rating"], "high")

    def test_owner_line_that_rolls_nowhere_fails_the_build(self):
        own = [{"types": ["Temple"], "text": "Map has # additional random Modifiers", "tier": "S", "note": "n"}]
        with self.assertRaises(ValueError):
            TR.build(GAME, shipped, owner=own)

    def test_market_sets_a_rating_only_with_enough_listings(self):
        few = [{"types": ["Abyss"], "text": "#% increased Pack Size in Map", "said": "high", "points": 3, "note": "n"}]
        many = [dict(few[0], points=TR.MARKET_MIN)]
        self.assertEqual(TR.build(GAME, shipped, market=few)["Abyss"]["#% increased pack size in map"]["rating"], "normal")
        self.assertEqual(TR.build(GAME, shipped, market=many)["Abyss"]["#% increased pack size in map"]["rating"], "high")


class Sheet(unittest.TestCase):
    def test_sheet_never_changes_a_rating_and_makes_proposals(self):
        t = TR.build(GAME, shipped)
        before = json.dumps(t, sort_keys=True)
        sheet = [{"type": "Abyss", "text": "#% increased Pack Size in Map", "score": 4},
                 {"type": "Abyss", "text": "Abyss Pits in Map are twice as likely to have Rewards", "score": 2},
                 {"type": "Abyss", "text": "Map has # additional random Modifiers", "score": 5},
                 {"type": "Temple", "text": "Not a game line", "score": 5}]
        props, unmatched = TR.proposals(t, sheet)
        self.assertEqual(json.dumps(t, sort_keys=True), before)
        got = {(p["type"], p["key"]): p["propose"] for p in props}
        self.assertEqual(got, {("Abyss", "#% increased pack size in map"): "high",
                               ("Abyss", "abyss pits in map are twice as likely to have rewards"): "normal"})
        self.assertEqual(unmatched, [sheet[3]])

    def test_a_proposal_against_the_owners_rating_carries_his_tier(self):
        own = [{"types": ["Temple"], "text": "#% chance to add a Vaal Beacon Unique Monster to the Map", "tier": "D",
                "note": "n"}]
        t = TR.build(GAME, shipped, owner=own)
        props, _ = TR.proposals(t, [{"type": "Temple", "text": own[0]["text"], "score": 4},
                                    {"type": "Abyss", "text": "#% increased Pack Size in Map", "score": 4}])
        self.assertEqual([p["owner"] for p in props], ["D", None])
        self.assertEqual(props[0]["now"], "normal")

    def test_sheet_three_lifts_ignore_to_normal_only(self):
        t = {"Abyss": {"k": {"text": "K", "affix": "Suffix", "rating": "ignore", "sources": []}}}
        props, _ = TR.proposals(t, [{"type": "Abyss", "text": "K", "score": 3}])
        self.assertEqual(props[0]["propose"], "normal")


class Shipped(unittest.TestCase):
    """The generated file in the repo: made by the builder, and no rating differs from what ships today."""

    def setUp(self):
        self.data = _json("data", "tablet_ratings.json")

    def test_file_is_the_builders_output(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import build_tablet_ratings as B
        self.assertEqual(B.make(), self.data)

    def test_every_tablet_type_in_game_data_is_listed(self):
        game = _json("modlists.json")["tablets"]
        self.assertEqual(sorted(self.data["types"]), sorted(TR.type_name(b) for b in game))

    def test_no_rating_differs_from_the_shipped_rules(self):
        from soe2 import mods
        for ttype, rows in self.data["types"].items():
            for key, e in rows.items():
                self.assertEqual(e["rating"], mods.default_impact(mods.rule_key("tablet", key)), (ttype, key))

    def test_no_sheet_source_ships(self):
        for rows in self.data["types"].values():
            for e in rows.values():
                self.assertTrue(all(s["source"] in ("shipped", "owner", "market") for s in e["sources"]))


if __name__ == "__main__":
    unittest.main()
