"""Worm, 22 Dec 2026: "Make sure what you removed was actually removed, check all of ggg's patch notes and their hotfixes
for stale data." Game Search against what the patch notes say, and the tools that keep it so."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import build_searchdata  # noqa: E402
import gem_off  # noqa: E402
import mod_off  # noqa: E402
import searchdata_repoe as SR  # noqa: E402

from soe2 import gamesearch as GS  # noqa: E402
from soe2 import gamesnap  # noqa: E402
from soe2 import moneymakers as MM  # noqa: E402
from soe2.core import removed as RM  # noqa: E402


class Shipped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [r for r in GS.load()["rows"] if not r.get("chg") and not r["g"].startswith("Removed in")]
        cls.at = {}
        for r in cls.rows:
            cls.at.setdefault((r["n"], r["g"]), []).append(r)

    def patch(self, name, group):
        return {r.get("gone") for r in self.at[(name, group)]}

    def test_every_name_the_notes_take_away_is_marked_or_not_listed(self):
        for patch, groups in RM.NO_LONGER.items():
            for g, names in groups.items():
                for n in names:
                    if (n, g) in self.at:
                        got = {gamesnap.short(v) if v else v for v in self.patch(n, g)}      # (the data says the build)
                        self.assertEqual(got, {gamesnap.short(patch)}, n)

    def test_what_the_notes_bring_back_is_current(self):
        for n, g in (("Thunderstep", "Unique Items"), ("The Fallen Formation", "Unique Items"),
                     ("Molten Tenet", "Unique Items"), ("Break Posture", "Support Gems"),
                     ("Alignment I", "Support Gems"), ("Alignment II", "Support Gems"),
                     ("Break Endurance", "Support Gems")):
            self.assertEqual(self.patch(n, g), {None}, n)

    def test_items_the_game_still_has_are_not_removed(self):
        self.assertEqual(self.patch("Breachstone", "Endgame Items"), {None})
        self.assertEqual(self.patch("Vaal Siphoner", "Currency & Omens"), {None})

    def test_shock_siphon_was_had_until_0_2(self):
        self.assertEqual(self.patch("Shock Siphon", "Support Gems"), {"0.2.0"})

    def test_the_kalguuran_supports_are_there(self):
        """0.5.0: "Added 7 Kalguuran Supports that can be crafted from remnants". Level 0, so A133 had hidden them."""
        for n in ("Concussive Runes", "Fist Of Kalguur", "Healing Runes", "Runeforged Blades", "Runic Extraction",
                  "Runic Infusion", "Scouring Flame"):
            self.assertEqual(self.patch(n, "Support Gems"), {None}, n)

    def test_an_anoint_for_a_notable_off_the_tree_is_removed(self):
        self.assertEqual(self.patch("Heartstopping", GS.ANOINTS), {"1.0.0"})
        live = {r["n"] for r in self.rows if r["g"] == "Notable Passives"}
        self.assertIn("Crippling Toxins", live)
        self.assertEqual(self.patch("Crippling Toxins", GS.ANOINTS), {None})

    def test_the_caster_modifiers_1_0_replaced(self):
        rows = self.at[("Apprentice's", "Modifiers")]
        old = [r for r in rows if "(25-34)% increased Spell Damage" in r["t"]]
        new = [r for r in rows if "(20-23)% more Spell Damage" in r["t"]]
        self.assertEqual([r.get("gone") for r in old], ["1.0.0"])
        self.assertEqual([r.get("gone") for r in new], [None])

    def test_the_ones_that_still_roll_come_first(self):
        got = [bool(r.get("gone")) for r in GS.search("apprentice's")]
        self.assertEqual(got, sorted(got))
        self.assertIn(True, got)

    def test_each_tier_draws_its_own_card(self):
        from soe2.cardlist import CardList
        rows = GS.search("apprentice's")
        self.assertEqual(len({CardList._key(None, r) for r in rows}), len(rows))

    def test_no_modifier_that_rolls_is_removed(self):
        with open(os.path.join(build_searchdata.ROOT, "data", "searchdata.json"), encoding="utf-8") as f:
            data = json.load(f)
        live, dead = mod_off.rolling(data["rows"])
        self.assertEqual([k for k in data["mods_off"] if k in live], [])
        self.assertEqual([k for k in data["mods_off"] if k not in dead], [])

    def test_the_atlas_masters_follow_the_1_0_notes(self):
        self.assertEqual({r.get("gone") for r in self.at[("Secrets of the Azmeri", "Atlas Masters")]}, {None})
        self.assertTrue(all(r.get("gone") for r in self.at.get(("Eastern Knowledge", "Atlas Masters"), [])))
        self.assertIn("Secrets of the Azmeri", MM.MASTERS["Jado's Spycraft"])

    def test_a_saved_strat_keeps_its_pick_and_the_board_takes_both(self):
        old = {"name": "x", "masters": {"Jado's Spycraft": ["Eastern Knowledge", "Long Days"]}}
        self.assertEqual(MM.migrate(old)["masters"], {"Jado's Spycraft": ["Secrets of the Azmeri", "Long Days"]})
        with open(os.path.join(build_searchdata.ROOT, "board", "src", "schema.json"), encoding="utf-8") as f:
            schema = json.load(f)
        self.assertIn("Secrets of the Azmeri", schema["masters"]["Jado's Spycraft"])
        self.assertEqual(schema["masters_old"], {"Jado's Spycraft": ["Eastern Knowledge"]})


def mod(name, text, on=""):
    return [name, "Modifiers", "Prefix", "", text + (f" | {RM.ROLLS}{on}" if on else "")]


class HotfixSnapshot(unittest.TestCase):
    def test_the_patch_is_compared_with_the_one_before_it(self):
        from soe2 import gamesnap
        self.assertEqual(gamesnap.pick_pair(["0.5.5.10", "1.0.0.2.4", "1.0.0.5.3"]), ("0.5.5.10", "1.0.0.5.3"))
        self.assertEqual(gamesnap.pick_pair(["1.0.0.2.4", "1.0.0.5.3"]), ("1.0.0.2.4", "1.0.0.5.3"), "nothing older")

    def test_a_point_patch_keeps_the_big_patchs_lists(self):
        """Owner, 25 Dec 2026: "keep both lists"."""
        vs = ["0.5.5.10", "1.0.0.2.4", "1.0.0.5.3", "1.0.1.2.2"]
        both = [("1.0.0.5.3", "1.0.1.2.2"), ("0.5.5.10", "1.0.0.5.3")]
        self.assertEqual(gamesnap.pairs(vs), both)
        self.assertEqual(gamesnap.pairs(vs, ["9.9", "1.0.1.2.2"]), both, "a version not there is no pick")
        self.assertEqual(gamesnap.pairs(vs, ["1.0.0.2.4", "1.0.1.2.2"]), [("1.0.0.2.4", "1.0.1.2.2")], "a pick stays alone")
        self.assertEqual(gamesnap.pairs(vs[:3]), [("0.5.5.10", "1.0.0.5.3")])
        self.assertEqual(gamesnap.pairs(vs + ["1.1.0.1"]), [("1.0.1.2.2", "1.1.0.1")], "the next big patch starts over")
        self.assertEqual(gamesnap.pairs(vs[2:]), [("1.0.0.5.3", "1.0.1.2.2")], "nothing older")
        self.assertEqual(gamesnap.pairs(["1.0"]), [])

    def test_game_search_has_both_and_a_row_can_be_in_each(self):
        from soe2.core import gs_tree as GT
        two = gamesnap.pairs(gamesnap.versions())
        if len(two) < 2:
            self.skipTest("the newest data is a big patch's")
        d = GS.load()
        new, big = (gamesnap.short(p[1]) for p in two)
        n = GT.counts(d["rows"])
        for g in (f"Changed in {new}", f"Changed in {big}", f"Removed in {big}"):
            self.assertIn(g, d["order"])
            self.assertGreater(n.get(g, 0), 0, g)
        self.assertGreater(n[f"Changed in {big}"], n[f"Changed in {new}"])
        self.assertLess(d["order"].index(f"Changed in {new}"), d["order"].index(f"Changed in {big}"), "the newest first")
        self.assertEqual({r["vs"] for r in d["changes"] if r.get("vs")}, set(two))

    def test_removed_in_1_0_still_has_its_rows(self):
        self.assertGreater(sum(r["g"] == "Removed in 1.0" for r in GS.load()["rows"]), 100)


class DailyRun(unittest.TestCase):
    OLD = {"rows": [mod("Hot", "+1 Fire | ilvl 1", "wand"), mod("Cold", "+1 Cold | ilvl 1", "wand"), mod("Odd", "essence")]}

    def test_one_that_stops_rolling_is_marked_with_the_version(self):
        now = [mod("Hot", "+1 Fire | ilvl 1"), mod("Cold", "+1 Cold | ilvl 1", "staff"), mod("Odd", "essence")]
        self.assertEqual(mod_off.carry(now, self.OLD, {}, "1.1.0"), {"Hot|+1 Fire | ilvl 1": "1.1.0"},
                         "an essence's modifier never rolled, so it is not called removed")

    def test_the_first_patch_stays_and_one_that_rolls_again_leaves(self):
        k = "Hot|+1 Fire | ilvl 1"
        old = dict(self.OLD, mods_off={k: "1.0.0"})
        self.assertEqual(mod_off.carry([mod("Hot", "+1 Fire | ilvl 1")], old, {}, "1.1.0"), {k: "1.0.0"})
        self.assertEqual(mod_off.carry([mod("Hot", "+1 Fire | ilvl 1", "wand")], old, {}, "1.1.0"), {})

    def test_the_builder_keeps_poe2_breachstones_only(self):
        rows = [[n, SR.CLASS_GROUP[c], c, "", ""] for n, c in
                (("Breachstone", "Breachstone"), ("Xoph's Breachstone", "Breachstone"),
                 ("Vaal Siphoner", "IncubatorStackable"), ("Fine Incubator", "IncubatorStackable"))]
        kept, _d = build_searchdata.drop_poe1(rows, {"bases": {}, "currency": {}, "uniques": {}})
        self.assertEqual([r[0] for r in kept], ["Breachstone", "Vaal Siphoner"])

    def test_the_seed_knows_shock_siphon(self):
        self.assertEqual(gem_off.seed()["off"]["Shock Siphon"], "0.2.0")


if __name__ == "__main__":
    unittest.main()
