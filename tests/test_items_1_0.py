"""Owner, 12 Dec 2026: items new in PoE2 1.0 get a price check. Their bases come from RePoE (tools/build_gamebases.py)
and Traps and Coins, whose trade category isn't known, are searched by their base name."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2 import gamedata, gear  # noqa: E402
import build_gamebases as GB  # noqa: E402


def fixture(name):
    with open(os.path.join(ROOT, "tests", "fixtures", "items_1_0.txt"), encoding="utf-8") as f:
        for block in f.read().split("=== ")[1:]:
            head, _, body = block.partition("\n")
            if head.strip() == name:
                return body
    raise KeyError(name)


class Priced(unittest.TestCase):
    def check(self, name, base, cls):
        it = gear.parse_gear(fixture(name))
        self.assertIsNotNone(it, f"{name} gets no price check")
        self.assertEqual((it["base"], it["gclass"]), (base, cls))
        for m in it["mods"]:
            self.assertTrue(m.get("sid"), f"{name}: no trade stat for {m.get('text')}")
        return it

    def test_real_prosperos_coin(self):
        it = self.check("prosperos_coin", "Prospero's Coin", "coin")
        self.assertEqual((it["search"]["category"], it["search"]["type"]), (None, "Prospero's Coin"))
        self.assertEqual(len(it["mods"]), 2)

    def test_rare_ritual_sword(self):
        it = self.check("rare_ritual_sword", "Ritual Sword", "two_hand_sword")
        self.assertEqual(len(it["mods"]), 3)

    def test_trap(self):
        it = self.check("normal_basket_trap", "Basket Trap", "trap")
        self.assertEqual((it["search"]["category"], it["search"]["type"]), (None, "Basket Trap"))

    def test_rare_signet_cuffs(self):
        it = self.check("rare_signet_cuffs", "Signet Cuffs", "gloves")
        self.assertEqual(it["search"]["category"], "armour.gloves")

    def test_magic_goliath_greathelm(self):
        self.check("magic_goliath_greathelm", "Goliath Greathelm", "helmet")

    def test_real_armour_copies(self):
        # Owner, 13 Dec 2026: 8 real copies from his clipboard history, the real_ blocks in the fixture file. Each reads its base and class, every mod has a trade stat
        for name, base, cls in [("real_magic_bronze_greaves_a", "Bronze Greaves", "boots"),
                                ("real_magic_bronze_greaves_b", "Bronze Greaves", "boots"),
                                ("real_rare_steelmail_gauntlets", "Steelmail Gauntlets", "gloves"),
                                ("real_rare_sombre_gloves", "Sombre Gloves", "gloves"),
                                ("real_magic_gauze_wraps", "Gauze Wraps", "gloves"),
                                ("real_rare_layered_gauntlets", "Layered Gauntlets", "gloves"),
                                ("real_rare_shabby_hood", "Shabby Hood", "helmet"),
                                ("real_rare_soldier_greathelm_fractured", "Soldier Greathelm", "helmet")]:
            with self.subTest(name):
                self.check(name, base, cls)

    def test_classes_know_the_game_words(self):
        self.assertEqual(gamedata.class_from_text("Traps"), "trap")
        self.assertEqual(gamedata.class_from_text("Coin"), "coin")


class RealCopies(unittest.TestCase):
    """Owner, 13 Dec 2026: 91 real 1.0 copies his clipboard watcher kept, in fixtures/items_1_0_real.txt. Each reads
    its base and class. The mod lines without a trade stat in the bundled data must be exactly the ones listed in
    items_1_0_real.json: most are found at run time on the trade site's own stat list, the rest are known gaps."""

    def test_every_copy(self):
        import json
        fx = os.path.join(ROOT, "tests", "fixtures")
        with open(os.path.join(fx, "items_1_0_real.json"), encoding="utf-8") as f:
            want = json.load(f)
        with open(os.path.join(fx, "items_1_0_real.txt"), encoding="utf-8") as f:
            blocks = f.read().split("=== ")[1:]
        self.assertEqual(len(blocks), len(want))
        for block in blocks:
            head, _, body = block.partition("\n")
            name = head.strip()
            with self.subTest(name):
                it = gear.parse_gear(body)
                self.assertIsNotNone(it, f"{name} gets no price check")
                w = want[name]
                self.assertEqual((it["base"], it["gclass"]), (w["base"], w["gclass"]))
                self.assertEqual(sorted({m["text"] for m in it["mods"] if not m.get("sid")}), w["no_stat"])


    # Owner, 13 Dec 2026: the advanced copies' { Prefix } and { Suffix } headers give each mod's tier and its
    # Fractured, Desecrated or Crafted mark, and Forgemark is the Conquerors of Wraeclast mark.
    HEAD = r'^\{ ((?:Fractured|Desecrated|Crafted) )?(Prefix|Suffix) Modifier "([^"]*)" \(Tier: (\d+)\)'

    def test_tiers_and_marks(self):
        import re
        head = re.compile(self.HEAD)
        with open(os.path.join(ROOT, "tests", "fixtures", "items_1_0_real.txt"), encoding="utf-8") as f:
            blocks = f.read().split("=== ")[1:]
        checked = 0
        for block in blocks:
            name, _, body = block.partition("\n")
            name = name.strip()
            lines = body.split("\n")
            if not any(head.match(x) for x in lines):
                continue
            mods = [m for m in gear.parse_gear(body)["mods"] if m["kind"] in ("Prefix", "Suffix")]
            merged = any("two mods add up" in (m.get("note") or "") for m in mods)
            j = 0
            while j < len(lines):
                h = head.match(lines[j])
                j += 1
                if not h:
                    continue
                mark, kind, tier = (h.group(1) or "").strip().lower(), h.group(2), h.group(4)
                while j < len(lines) and lines[j].strip() and not lines[j].startswith("{") and lines[j] != "--------":
                    line = lines[j].replace(" — Unscalable Value", "")
                    j += 1
                    hit = [m for m in mods if m["text"] == line]
                    with self.subTest(name, line=line):
                        if not hit:
                            self.assertTrue(merged, f"{name}: {line} not read")
                            continue
                        checked += 1
                        m = hit[0]
                        self.assertEqual(m["kind"], kind)
                        if "two mods add up" in (m.get("note") or ""):
                            # two affixes with one stat, one line: it keeps the better tier of the two, by design
                            self.assertLessEqual(int(m["tier"]), int(tier))
                        else:
                            self.assertEqual(str(m["tier"]), tier)
                        if mark:
                            self.assertIn(mark, m["flags"])
                        else:
                            self.assertFalse(m["flags"] & {"fractured", "desecrated", "crafted"})
        self.assertGreater(checked, 300)

    def test_trade_site_wordings(self):
        # Owner, 13 Dec 2026: with the trade site's own stat list loaded, as the app has it at run time, Forgemark
        # is found as "Forgemark (Weapons)" and a mod written on two lines is found as one line.
        from soe2 import trade
        from soe2.mods import norm
        fake = {norm("Forgemark (Weapons)"): "explicit.stat_forge",
                norm("Ignites you inflict spread to other Enemies that stay within 1.5 metres for 0.5 seconds"):
                    "explicit.stat_ignite"}
        old = dict(trade.TEXT2SID)
        trade.TEXT2SID.clear()
        trade.TEXT2SID.update(fake)
        try:
            with open(os.path.join(ROOT, "tests", "fixtures", "items_1_0_real.txt"), encoding="utf-8") as f:
                blocks = {b.partition("\n")[0].strip(): b.partition("\n")[2] for b in f.read().split("=== ")[1:]}
            dirk = {m["text"]: m["sid"] for m in gear.parse_gear(blocks["real_079"])["mods"]}
            self.assertEqual(dirk["Forgemark"], "explicit.stat_forge")
            trap = [m for m in gear.parse_gear(blocks["real_048"])["mods"] if m["kind"] == "Implicit"]
            self.assertEqual(len(trap), 1)
            # A144: gamedata.json knows this line now, as an implicit, and that comes before a wording match
            self.assertEqual(trap[0]["sid"], "implicit.stat_3314057862")
        finally:
            trade.TEXT2SID.clear()
            trade.TEXT2SID.update(old)

class Builder(unittest.TestCase):
    ITEMS = {
        "a": {"name": "Ritual Sword", "item_class": "Two Hand Sword", "release_state": "released",
              "tags": ["sword", "default"], "inventory_width": 2, "inventory_height": 4, "properties": {}},
        "b": {"name": "Signet Cuffs", "item_class": "Gloves", "release_state": "released", "tags": [],
              "inventory_width": 2, "inventory_height": 2,
              "properties": {"armour": {"min": 84, "max": 84}, "energy_shield": {"min": 24, "max": 24}}},
        "c": {"name": "Prospero's Coin", "item_class": "AssassinCoin", "release_state": "released", "tags": []},
        "d": {"name": "Old Thing", "item_class": "Dagger", "release_state": "unreleased", "tags": []},
        "e": {"name": "Mail Breaker", "item_class": "Dagger", "release_state": "released", "tags": ["x"]},
    }
    CLASSES = {"AssassinCoin": {"name": "Coin"}, "TrapTool": {"name": "Traps"}}

    def gd(self):
        return {"classes": {"two_hand_sword": {"name": "Two Hand Swords"}, "gloves": {"name": "Gloves"},
                            "dagger": {"name": "Daggers"}},
                "groups": {}, "bases": {"Mail Breaker": {"class": "dagger", "group": "dagger", "tags": []}}}

    def test_adds_only_what_is_missing(self):
        gd = self.gd()
        added = GB.add_bases(gd, self.ITEMS, self.CLASSES)
        self.assertEqual(added, ["Prospero's Coin", "Ritual Sword", "Signet Cuffs"])
        self.assertEqual(gd["bases"]["Mail Breaker"], {"class": "dagger", "group": "dagger", "tags": [], "src": "ee2"},
                         "a base already there stays as it was, marked with where it came from")
        self.assertEqual(gd["bases"]["Ritual Sword"]["src"], "repoe")
        self.assertNotIn("Old Thing", gd["bases"], "unreleased bases stay out")
        self.assertEqual(gd["bases"]["Signet Cuffs"]["group"], "gloves.ar_es")
        self.assertEqual(gd["bases"]["Signet Cuffs"]["armour"], {"ar": [84, 84], "es": [24, 24]})
        self.assertEqual(gd["classes"]["coin"]["name"], "Coin")
        self.assertIsNone(gd["classes"]["trap"]["trade"])
        self.assertEqual(GB.add_bases(gd, self.ITEMS, self.CLASSES), [], "a second run adds nothing")

    def test_path_of_building_fills_what_repoe_lacks(self):
        lua = ('itemBases["Metadata/X/Trap9"] = {\n\tname = "Spring Trap",\n\ttype = "Trap",\n'
               '\ttags = { default = true, trap = true, },\n}\n'
               'itemBases["Metadata/X/Staff9"] = {\n\tname = "Oak Pole",\n\ttype = "Staff",\n\tsubType = "Warstaff",\n}\n'
               'itemBases["Metadata/X/Gloves9"] = {\n\tname = "Iron Grips",\n\ttype = "Gloves",\n'
               '\tarmour = { Armour = 40, EnergyShield = 12, },\n}\n'
               'itemBases["Metadata/X/Sword9"] = {\n\tname = "Keyblade",\n\ttype = "One Hand Sword",\n\thidden = true,\n}\n')
        items = GB.pob_items(lua)
        self.assertEqual(sorted((v["name"], v["item_class"]) for v in items.values()),
                         [("Iron Grips", "Gloves"), ("Oak Pole", "Warstaff"), ("Spring Trap", "TrapTool")])
        gd = self.gd()
        gd["classes"]["quarterstaff"] = {"name": "Quarterstaves"}
        GB.add_bases(gd, {}, self.CLASSES)
        added = GB.add_bases(gd, items, self.CLASSES, "pob")
        self.assertEqual(added, ["Iron Grips", "Oak Pole", "Spring Trap"])
        self.assertEqual(gd["bases"]["Iron Grips"]["src"], "pob")
        self.assertEqual(gd["bases"]["Iron Grips"]["group"], "gloves.ar_es")
        self.assertEqual(gd["bases"]["Oak Pole"]["class"], "quarterstaff")


if __name__ == "__main__":
    unittest.main()
