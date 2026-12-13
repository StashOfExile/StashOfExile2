import unittest

from soe2.core import rune_mods as R

MODS = {
    "#% increased projectile damage": [
        {"k": "p", "l": 65, "r": [[21.0, 30.0]], "s": [["marksman", 1], ["default", 0]]},
        {"k": "p", "l": 45, "r": [[11.0, 20.0]], "s": [["marksman", 1], ["default", 0]]}],
    "#% chance to pierce an enemy": [{"k": "s", "l": 45, "r": [[25.0, 50.0]], "s": [["marksman", 1]]}],
    "# to maximum life": [{"k": "p", "l": 1, "r": [[10.0, 20.0]], "s": [["gloves", 1], ["marksman", 0]]}],
}
CLASSES = [("gloves", "armour"), ("helmet", "armour"), ("body_armour", "armour"), ("bow", "weapon"),
           ("wand", "weapon"), ("ring", "jewelry")]


class RuneMods(unittest.TestCase):
    def test_tags_from_the_item_lines(self):
        self.assertEqual(R.tags_in(["+20 to Strength", "Can roll Marksman modifiers"]), {"marksman"})
        self.assertEqual(R.tags_in([None, "", "Adds 1 to 2 Fire Damage"]), set())

    def test_runes_from_game_search_rows(self):
        rows = [{"n": "Kolr's Hunt", "g": "Soul Cores & Runes", "t": "Gloves: Can roll Marksman modifiers Limit: 1"},
                {"n": "Thrud's Might", "g": "Soul Cores & Runes",
                 "t": "Martial Or Caster Weapon: Can roll Destruction modifiers Limit: 1"},
                {"n": "Iron Rune", "g": "Soul Cores & Runes", "t": "Martial Weapon: 20% increased Physical Damage"},
                {"n": "Grasping Mail", "g": "Armour", "t": "Can roll Ring Modifiers"}]
        self.assertEqual(R.runes(rows), [{"name": "Kolr's Hunt", "slot": "Gloves", "tag": "marksman"},
                                         {"name": "Thrud's Might", "slot": "Martial Or Caster Weapon",
                                          "tag": "destruction"}])

    def test_slot_classes(self):
        self.assertEqual(R.slot_classes("Gloves", CLASSES), ["gloves"])
        self.assertEqual(R.slot_classes("Body Armour", CLASSES), ["body_armour"])
        self.assertEqual(R.slot_classes("Martial Or Caster Weapon", CLASSES), ["bow", "wand"])
        self.assertEqual(R.slot_classes("Belt", CLASSES), [])

    def test_family_prefixes_first_tiers_low_first(self):
        fam = R.family(MODS, "marksman")
        self.assertEqual([(t, s) for t, s, _r in fam], [("#% increased projectile damage", "Prefix"),
                                                         ("#% chance to pierce an enemy", "Suffix")])
        self.assertEqual(fam[0][2], [[[11.0, 20.0]], [[21.0, 30.0]]])
        self.assertEqual(R.family(MODS, "decay"), [])

    def test_span(self):
        self.assertEqual(R.span([[[11.0, 20.0]], [[21.0, 30.0]]]), [[11.0, 30.0]])
        self.assertEqual(R.span([]), [])



GLOVES = """Item Class: Gloves
Rarity: Rare
Grim Grip
Stocky Mitts
--------
Item Level: 70
--------
{rune}
--------
+20% to Cold Resistance
"""


class InTheApp(unittest.TestCase):
    """n20261208d14: Kolr's Hunt's Marksman prefixes and suffixes in Add mod, Make an Item, Mod Lab and Game Search."""

    def test_runes_known_with_their_class(self):
        from soe2 import gearbook as G
        names = G.rune_names()
        self.assertEqual(names.get("marksman"), "Kolr's Hunt")
        self.assertEqual(names.get("decay"), "Katla's Gloom")
        self.assertTrue({"marksman", "decay"} <= G.rune_tags_for("gloves"))
        self.assertNotIn("marksman", G.rune_tags_for("ring"))

    def test_class_mods_mark_rune_lines(self):
        from soe2 import gearbook as G
        plain = G.class_mods("gloves")
        more = G.class_mods("gloves", None, {"marksman"})
        self.assertFalse(any(r.get("rune") for r in plain))
        runes = [r for r in more if r.get("rune")]
        self.assertTrue(runes)
        self.assertEqual({r["rune"] for r in runes}, {"Kolr's Hunt"})
        self.assertEqual({r["kind"] for r in runes}, {"Prefix", "Suffix"})
        self.assertEqual(len(more), len(plain) + len(runes), "the class's own lines stay as they were")

    def test_add_mod_only_with_the_rune_line(self):
        from soe2 import addmod, gear as G
        with_rune = addmod.candidates({"item": G.parse_gear(GLOVES.format(rune="Can roll Marksman modifiers (rune)"))})
        without = addmod.candidates({"item": G.parse_gear(GLOVES.format(rune="+10% to Fire Resistance (rune)"))})
        self.assertTrue(any(r.get("rune") == "Kolr's Hunt" for r in with_rune))
        self.assertFalse(any(r.get("rune") for r in without))
        self.assertFalse(any(r.get("rune") and r.get("crafted") for r in with_rune))

    def test_make_an_item_lists_them_out_of_the_pool(self):
        from soe2 import makeitem as MI
        opts = MI.options("Stocky Mitts", 82)
        runes = [o for o in opts if o.get("rune")]
        self.assertTrue(runes)
        self.assertTrue(all(o["weight"] is None and MI.chance(o, 1000) is None for o in runes))
        self.assertEqual(MI.total_weight(opts), MI.total_weight([o for o in opts if not o.get("rune")]))
        self.assertEqual(len({o["key"] for o in opts}), len(opts), "every option has its own key")
        self.assertFalse([o for o in MI.options("Stocky Mitts", 1) if o.get("rune")], "item level still counts")

    def test_mod_lab_gloves_set_has_them(self):
        from soe2 import gearbook as G
        from soe2 import ratemods as RM
        texts = {r["text"] for r in G.class_mods("gloves", None, G.rune_tags_for("gloves"))}
        self.assertIn("#% increased projectile damage", {t.lower() for t in texts})
        self.assertEqual(RM.mod_kind("gear:gloves", ["gear:gloves:#% increased projectile damage"]), "Prefix")

    def test_game_search_card_lists_prefixes_and_suffixes(self):
        from soe2 import gamecards as GC, gamesearch as GS
        row = next(r for r in GS.load()["rows"] if r["n"] == "Kolr's Hunt")
        lines = GC.card(row)["lines"]
        self.assertIn("Prefix: (11–40)% increased Projectile Damage", lines)
        self.assertTrue(any(x.startswith("Suffix: ") for x in lines))
        self.assertTrue(any(r["n"] == "Kolr's Hunt" for r in GS.search("forking")), "its mods are searched")


class AugmentWord(unittest.TestCase):
    """r191 step 24, owner: "Gear item sockets are called Augment sockets." The group and the card say Augment; a
    rune item keeps its own name."""
    def test_the_group_and_the_cards_say_augment(self):
        import inspect
        from soe2 import addmod, app, listingcard, makeitem_page, pccard, ratemods
        self.assertEqual(addmod.AUGMENT_HEAD, "AUGMENT")
        self.assertIn("(AUGMENT_HEAD, lambda o: o.get(\"rune\"))", inspect.getsource(makeitem_page))
        self.assertEqual(listingcard.KIND_WORDS["rune"], "Augment")
        self.assertEqual(listingcard.kind_text("Bonded: +20 to maximum Life", "rune"),
                         "Augment · Bonded: +20 to maximum Life")
        self.assertEqual(pccard.KIND_WORD["rune"], "Augment")
        self.assertEqual(app.KIND_WORD["Rune"], "Augment")
        self.assertEqual(ratemods.KIND_WORDS["rune"], "Augment")

    def test_a_rune_item_keeps_its_name(self):
        from soe2 import makeitem as MI
        opts = [o for o in MI.options("Stocky Mitts", 82) if o.get("rune")]
        self.assertIn("Kolr's Hunt", {o["rune"] for o in opts}, "the rune's own name, as the game writes it")


if __name__ == "__main__":
    unittest.main()
