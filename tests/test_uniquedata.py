"""3.3.0 owner: Mod Lab lists every unique with its mods (uniquedata.json, from Path of Building's data)."""
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2 import gearbook as GB  # noqa: E402
from soe2 import uniquedata as UD  # noqa: E402
import build_uniquedata as BU  # noqa: E402


class Builder(unittest.TestCase):
    def test_current_version_only_and_every_choice(self):
        u = BU.parse_block("""
            The Anvil
            Bloodstone Amulet
            Variant: Pre 0.2.0
            Variant: Current
            League: Somewhere
            Implicits: 1
            {tags:life}+(30-40) to maximum Life
            {variant:1}20% increased Block chance
            {variant:2}25% increased Block chance
            Grants Skill: Level 20 Thing
        """)
        self.assertEqual(u["implicit"], ["+(30-40) to maximum Life"])
        self.assertEqual(u["explicit"], ["25% increased Block chance", "Grants Skill: Level 20 Thing"])
        m = BU.parse_block("""
            Mageblood
            Utility Belt
            Variant: Legacy of Ruby
            Variant: Legacy of Gold
            Selected Alt Variant: 2
            Has Alt Variant: true
            Implicits: 0
            {variant:1}Legacy of Ruby
            {variant:2}Legacy of Gold
        """)
        self.assertEqual(m["explicit"], ["Legacy of Ruby", "Legacy of Gold"], "a choice keeps every option")

    def test_a_file_we_do_not_know_stops_the_job(self):
        """24 Dec 2026: Path of Building split shield.lua in four, and 43 uniques lost their mods."""
        import tempfile
        pob = tempfile.mkdtemp()
        folder = os.path.join(pob, "src", "Data", "Uniques")
        os.makedirs(folder)
        block = "return {[[\nTest Shield\nTest Base\nImplicits: 0\n+10 to maximum Life\n]]}"
        for name, text in (("towershield", block), ("tincture", "return {}")):
            with open(os.path.join(folder, name + ".lua"), "w", encoding="utf-8") as f:
                f.write(text)
        self.assertEqual(BU.read(pob)["Test Shield"]["group"], "Shields")
        with open(os.path.join(folder, "newthing.lua"), "w", encoding="utf-8") as f:
            f.write(block)
        self.assertRaises(SystemExit, BU.read, pob)

    def test_the_shipped_file(self):
        with open(os.path.join(ROOT, "data", "uniquedata.json"), encoding="utf-8") as f:
            d = json.load(f)
        self.assertGreater(len(d["uniques"]), 400)
        for name, u in d["uniques"].items():
            for line in u["implicit"] + u["explicit"]:
                self.assertNotRegex(line, r"^(Variant|League|Source|Implicits|Selected|Has Alt|Version):", name)
                self.assertNotIn("{", line, name)
            self.assertIn(u["group"], UD.GROUP_ORDER, name)


class Corruption(unittest.TestCase):
    def test_a_base_gets_what_its_tags_allow_first_tag_decides(self):
        self.assertTrue(BU.rolls_on([{"tag": "amulet", "weight": 1}, {"tag": "default", "weight": 0}], {"amulet", "default"}))
        self.assertFalse(BU.rolls_on([{"tag": "ring", "weight": 1}, {"tag": "default", "weight": 0}], {"amulet", "default"}))
        self.assertFalse(BU.rolls_on([{"tag": "default", "weight": 0}, {"tag": "amulet", "weight": 1}], {"amulet", "default"}))
        self.assertEqual(BU.plain("(20-10)% reduced [Attribute|Attribute] Requirements"), "(10-20)% reduced Attribute Requirements")
        self.assertEqual(BU.plain("Leech 3% of [Physical] [Attack] Damage"), "Leech 3% of Physical Attack Damage")

    def test_the_shipped_file_has_them(self):
        with open(os.path.join(ROOT, "data", "uniquedata.json"), encoding="utf-8") as f:
            d = json.load(f)["uniques"]
        self.assertGreater(sum(1 for u in d.values() if u.get("corruption")), 300)
        for name, u in d.items():
            for line in u.get("corruption") or []:
                self.assertNotIn("[", line, name)


class Rows(unittest.TestCase):
    def setUp(self):
        UD.reset({"Astramentis": {"base": "Stellar Amulet", "kind": "jewelry", "group": "Amulets",
                                  "implicit": ["+(5-7) to all Attributes"],
                                  "explicit": ["+(50-100) to all Attributes", "-4 Physical Damage taken from Attack Hits"],
                                  "corruption": ["+1 to Level of all Skills"]}})
        self.addCleanup(UD.reset)

    def test_every_line_and_the_price_checked_ones_are_one_rule(self):
        seen = {"Astramentis": {"lines": {GB.unique_key("Astramentis", "+73 to all Attributes"):
                                          {"text": "+73 to all Attributes", "kind": "Explicit"},
                                          GB.unique_key("Astramentis", "10% increased Spirit"):
                                          {"text": "10% increased Spirit", "kind": "Explicit"}}}}
        with mock.patch.object(GB, "store", lambda: seen):
            rows = GB.unique_rows("Astramentis")
            # the implicit and the explicit all Attributes share one wording, so they are one rule and one row
            self.assertEqual([r["text"] for r in rows], ["+(5-7) to all Attributes",
                                                          "-4 Physical Damage taken from Attack Hits",
                                                          "10% increased Spirit",
                                                          "Corrupted: +1 to Level of all Skills"])
            self.assertEqual(rows[-1]["key"], GB.unique_key("Astramentis", "+1 to Level of all Skills"),
                             "the same rule as the line copied off a corrupted item")
            self.assertEqual(rows[0]["kind"], "Implicit")
            self.assertEqual(GB.all_uniques(), ["Astramentis"])

    def test_a_price_checked_unique_the_data_lacks_still_shows(self):
        with mock.patch.object(GB, "store", lambda: {"New Thing": {"lines": {}}}):
            self.assertEqual(GB.all_uniques(), ["Astramentis", "New Thing"])

    def test_ranges_key_the_same_as_a_rolled_line(self):
        self.assertEqual(UD.as_rolled("Adds (3-5) to (10-15) Fire Damage"), "Adds 3 to 10 Fire Damage")
        self.assertEqual(GB.unique_key("x", UD.as_rolled("(25-50)% increased Armour")),
                         GB.unique_key("x", "31% increased Armour"))
        self.assertEqual(UD.group_of("Astramentis"), "Amulets")
        self.assertEqual(UD.group_of("Unknown"), UD.OTHER)



class RepoeFallback(unittest.TestCase):
    """Owner, 12 Dec 2026: a unique RePoE lists that Path of Building lacks gets a name-only row, marked repoe."""

    def test_fill_from_repoe(self):
        import importlib
        BU = importlib.import_module("build_uniquedata")
        got = {"Astramentis": {"base": "Stellar Amulet", "kind": "jewelry", "group": "Amulets", "implicit": [],
                               "explicit": ["x"], "corruption": [], "src": "pob"}}
        listed = {"Astramentis": "Amulet", "Bonemeld": "Amulet", "Odd Thing": "Mystery"}
        self.assertEqual(BU.fill_from_repoe(got, listed), ["Bonemeld", "Odd Thing"])
        self.assertEqual(got["Bonemeld"], {"base": "", "kind": "jewelry", "group": "Amulets", "implicit": [],
                                           "explicit": [], "corruption": [], "src": "repoe"})
        self.assertEqual(got["Odd Thing"]["group"], UD.OTHER)
        self.assertEqual(got["Astramentis"]["explicit"], ["x"], "a Path of Building row stays as it was")

    def test_repoe_uniques_skips_alternate_art(self):
        import importlib
        import json
        import tempfile
        BU = importlib.import_module("build_uniquedata")
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "uniques.json"), "w") as f:
                json.dump({"1": {"name": "A", "item_class": "Ring"},
                           "2": {"name": "A", "item_class": "Ring", "is_alternate_art": True},
                           "3": {"name": "B", "item_class": "Belt", "is_alternate_art": True}}, f)
            self.assertEqual(BU.repoe_uniques(d), {"A": "Ring"})

    def test_a_typo_takes_the_game_spelling(self):
        got = {"Horns of Bynden": {"base": "x", "kind": "armour", "group": "Helmets", "implicit": [], "explicit": ["a"],
                                   "corruption": [], "src": "pob"}}
        listed = {"Horns of Brynden": "Helmet"}
        self.assertEqual(BU.respell(got, listed), [("Horns of Bynden", "Horns of Brynden")])
        self.assertEqual(BU.fill_from_repoe(got, listed), [], "no second, empty row")
        self.assertEqual(got["Horns of Brynden"]["explicit"], ["a"])

    def test_odd_names_stay_out(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "uniques.json"), "w") as f:
                json.dump({"1": {"name": "Good Name", "item_class": "Ring"},
                           "2": {"name": "Bad\u202eName", "item_class": "Ring"},
                           "3": {"name": "<b>Tag</b>", "item_class": "Ring"}}, f)
            self.assertEqual(BU.repoe_uniques(d), {"Good Name": "Ring"})


class PobVersions(unittest.TestCase):
    """r212 owner: new uniques showed no mods in Game Search. Path of Building now marks game versions with
    Version: lines and {version:N}; only the current version's base and lines are kept."""

    def test_fellflight_current_lines_and_implicits(self):
        u = BU.parse_block("""
Fellflight
Stellar Amulet
League: Conquerors of Wraeclast
Requires Level 42
Implicits: 2
Grants Skill: Level (1-20) Rend
{tags:attribute}+(5-7) to all Attributes
Adds (5-8) to (11-15) Fire damage to Attacks
Feral
""")
        self.assertEqual(u["base"], "Stellar Amulet")
        self.assertEqual(u["implicit"], ["Grants Skill: Level (1-20) Rend", "+(5-7) to all Attributes"])
        self.assertEqual(u["explicit"], ["Adds (5-8) to (11-15) Fire damage to Attacks", "Feral"])

    def test_version_tags_keep_only_the_current_version(self):
        u = BU.parse_block("""
Beetlebite
{version:1}Velour Shoes
{version:2}Threaded Shoes
Version: Pre 1.0.0
Version: Current
Implicits: 1
{version:2}Grants Skill: Level (1-20) Beetle Swarm
{version:1}(20-30)% increased Movement Speed
{version:2}{tags:speed}(15-20)% increased Movement Speed
{version:1}{tags:damage}100% increased Thorns damage
""")
        self.assertEqual(u["base"], "Threaded Shoes")
        self.assertEqual(u["implicit"], ["Grants Skill: Level (1-20) Beetle Swarm"])
        self.assertEqual(u["explicit"], ["(15-20)% increased Movement Speed"])

    def test_a_variant_base_line_lower_down_is_the_base(self):
        with mock.patch.object(BU, "BASE_NAMES", {"Furtive Wraps", "Spiral Wraps"}):
            u = BU.parse_block("""
Hand of Wisdom and Action
Variant: Pre 0.2.0
Variant: Current
{variant:1}Furtive Wraps
{variant:2}Spiral Wraps
+(15-25) to Dexterity
""")
        self.assertEqual(u["base"], "Spiral Wraps")
        self.assertEqual(u["explicit"], ["+(15-25) to Dexterity"])

    def test_a_mod_on_two_lines_is_one_line(self):
        u = BU.parse_block("""
Powertread
Sandsworn Sandals
20% chance when you spawn a Remnant for it to
be a Power Charge Remnant instead
""")
        self.assertEqual(u["explicit"], ["20% chance when you spawn a Remnant for it to be a Power Charge Remnant instead"])

    def test_bundled_new_uniques_have_lines(self):
        U = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                        "uniquedata.json"), encoding="utf-8"))["uniques"]
        for n in ("Fellflight", "Dreadroar", "Hinekora's Will", "Nighthowl", "Bonemeld"):
            self.assertTrue(U[n]["explicit"], n)


if __name__ == "__main__":
    unittest.main()
