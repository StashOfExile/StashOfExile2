"""n20261206q owner: a runeforged Runeseeker's Call is always searched by its implicit, with its value.

    python3.12 -m unittest tests.test_unique_rules"""
import unittest

from soe2.core.unique_rules import implicit_always

IMP = {"kind": "Implicit", "sid": "implicit.stat_789117908"}


class ImplicitAlways(unittest.TestCase):
    def test_runemastered_runeseekers_call(self):
        it = {"rarity": "Unique", "name": "Runeseeker's Call", "base": "Runemastered Runic Fork"}
        self.assertTrue(implicit_always(it, IMP))

    def test_only_its_implicit(self):
        it = {"rarity": "Unique", "name": "Runeseeker's Call", "base": "Runemastered Runic Fork"}
        self.assertFalse(implicit_always(it, {"kind": "Rune", "sid": "rune.stat_1"}))
        self.assertFalse(implicit_always(it, {"kind": "Implicit", "sid": None}))

    def test_other_items_unchanged(self):
        self.assertFalse(implicit_always({"rarity": "Unique", "name": "Runeseeker's Call", "base": "Runic Fork"}, IMP))
        self.assertFalse(implicit_always({"rarity": "Unique", "name": "Mageblood", "base": "Runemastered Belt"}, IMP))
        self.assertFalse(implicit_always({"rarity": "Rare", "name": "Runeseeker's Call",
                                          "base": "Runemastered Runic Fork"}, IMP))


if __name__ == "__main__":
    unittest.main()
