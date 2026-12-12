"""1.0.0 split Shields into Tower Shields, Crest Shields and Targes: all three read as shields."""
import importlib.util
import os
import unittest

from soe2 import gamedata, gear

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def copied(cls):
    return (f"Item Class: {cls}\nRarity: Rare\nGrim Ward\nUnheard Of Base\n--------\nBlock chance: 25%\n"
            "--------\nItem Level: 80\n--------\n+50 to maximum Life\n")


class ShieldClasses(unittest.TestCase):
    def test_new_class_texts_are_shields(self):
        for cls in ("Tower Shields", "Crest Shields", "Targes", "Shields"):
            self.assertEqual(gamedata.class_from_text(cls), "shield", cls)

    def test_a_base_the_data_does_not_know_still_reads_as_a_shield(self):
        for cls in ("Tower Shields", "Crest Shields", "Targes"):
            self.assertEqual(gamedata.read_item(copied(cls))["class"], "shield", cls)

    def test_bucklers_stay_bucklers(self):
        self.assertEqual(gamedata.class_from_text("Bucklers"), "buckler")

    def test_socket_rule_covers_shields(self):
        self.assertIn("shield", gear.ARMOUR_CLASSES)

    def test_builder_puts_the_three_in_one_class(self):
        bg = tool("build_gamedata")
        # EE2's categories: tower shields stay "Shield"; "TowerShield" is RePoE's class id, in case EE2 follows it.
        for cat in ("TowerShield", "CrestShield", "Targe"):
            self.assertEqual(bg.CLASSES[bg.SAME_CLASS.get(cat, cat)][0], "shield", cat)
        self.assertEqual(bg.CLASSES["Shield"][0], "shield")

    def test_game_search_keeps_the_three_in_off_hand(self):
        # RePoE 1.0.0.2.4 item_class ids: TowerShield, CrestShield, Targe.
        sd = tool("searchdata_repoe")
        for cls in ("TowerShield", "CrestShield", "Targe", "Shield"):
            self.assertEqual(sd.CLASS_GROUP.get(cls), "Off-hand", cls)

    def test_tierdata_keeps_the_three_as_shields(self):
        bt = tool("build_tierdata")
        for cls in ("TowerShield", "CrestShield", "Targe"):
            self.assertIn(cls, bt.CLASSES)
            self.assertEqual(bt.SAME_CLASS[cls], "Shield")

    def test_regexdata_knows_the_three_base_names(self):
        br = tool("build_regexdata")
        for cls in ("TowerShield", "CrestShield", "Targe", "Shield", "Buckler"):
            self.assertIn(cls, br.GEAR_CLASSES)


def tool(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "tools", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


if __name__ == "__main__":
    unittest.main()
