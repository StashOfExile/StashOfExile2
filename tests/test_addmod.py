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
            self.assertEqual([r["text"] for r in addmod.candidates(rec) if not r.get("crafted")], ["+# to maximum Life"])


if __name__ == "__main__":
    unittest.main()


class BaseOnly(unittest.TestCase):
    def test_int_helmet_has_no_evasion(self):
        from soe2 import gearbook as G, gamedata
        cls = [c for c, v in gamedata.load()["classes"].items() if v.get("ee2") == "Helmet"][0]
        own = [r["text"] for r in G.class_mods(cls, "Ancestral Tiara")]
        self.assertTrue(own)
        self.assertFalse([t for t in own if "vasion" in t or "to Armour" in t], "an int helmet rolls no evasion")
        self.assertTrue(any("vasion" in r["text"] for r in G.class_mods(cls)), "the class as a whole does")

    def test_popup_uses_the_apps_monitor(self):
        import inspect
        from soe2.app import App
        src = inspect.getsource(App.card_add_mod_open)
        self.assertIn("place_near", src)
        self.assertIn("win.withdraw()", src)
        self.assertIn("<FocusOut>", src)
        self.assertNotIn("winfo_screenwidth", src)
