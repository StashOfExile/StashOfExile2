"""+ Add mod on a price check: only mods the item's class rolls, never one it has, found by every word."""
import unittest

from soe2 import addmod


class AddMod(unittest.TestCase):
    def test_matches_every_word_and_kind(self):
        rows = [{"text": "+# to maximum Life", "kind": "Prefix"}, {"text": "#% increased Rarity of Items found",
                "kind": "Suffix"}, {"text": "+#% to Fire Resistance", "kind": "Either"}]
        self.assertEqual([r["text"] for r in addmod.matches(rows, "max life")], ["+# to maximum Life"])
        self.assertEqual(len(addmod.matches(rows, "", "Suffix")), 2)

    def test_not_gear_has_none(self):
        self.assertEqual(addmod.candidates({"item": {"gear": False}}), [])

    def test_leaves_out_what_it_has(self):
        from unittest import mock
        rows = [{"key": "a", "text": "+# to maximum Life", "kind": "Prefix", "tiers": 1},
                {"key": "b", "text": "+#% to Cold Resistance", "kind": "Suffix", "tiers": 1}]
        rec = {"item": {"gear": True, "gclass": "Gloves", "mods": [{"text": "+20(16-20)% to Cold Resistance"}]}}
        with mock.patch("soe2.gearbook.class_mods", return_value=rows):
            self.assertEqual([r["text"] for r in addmod.candidates(rec)], ["+# to maximum Life"])


if __name__ == "__main__":
    unittest.main()
