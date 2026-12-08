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
        spec = importlib.util.spec_from_file_location("bg", os.path.join(ROOT, "tools", "build_gamedata.py"))
        bg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bg)
        for cat in ("Tower Shield", "Crest Shield", "Targe"):
            self.assertEqual(bg.CLASSES[bg.SAME_CLASS[cat]][0], "shield", cat)


if __name__ == "__main__":
    unittest.main()
