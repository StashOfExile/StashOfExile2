"""A49: searchdata.json built straight from RePoE's export, so Game Search follows each patch with no hand step."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import searchdata_repoe as R  # noqa: E402

FILES = {
    "skill_gems.json": {
        "Metadata/Items/Gem/SkillGemA": {"base_item": {"display_name": "Bolt"}, "gem_type": "active",
                                         "grants_skills": ["Bolt"], "tags": ["grants_active_skill", "spell"]},
        "Metadata/Items/Gems/SupportGemB": {"base_item": {"display_name": "Pierce"}, "gem_type": "support",
                                            "support_text": "Supports [Projectile|Projectile] Skills.", "tags": ["support"]},
        "Metadata/Items/Gems/SpiritC": {"base_item": {"display_name": "Cast on Freeze"}, "gem_type": "spirit", "tags": ["meta"]},
    },
    "skills.json": {"Bolt": {"active_skill": {"description": "Fires a [Lightning|lightning] bolt.\r\n"}}},
    "uniques.json": {"1": {"id": "Headhunter", "name": "Headhunter", "item_class": "Belt", "is_alternate_art": False},
                     "2": {"id": "HeadhunterAlt", "name": "Headhunter", "item_class": "Belt", "is_alternate_art": True}},
    "base_items.json": {
        "Metadata/Items/Belts/Rope": {"name": "Rope Belt", "item_class": "Belt", "tags": ["belt"],
                                      "requirements": {"level": 5}, "properties": {}},
        "Metadata/Items/Runes/Iron": {"name": "Iron Rune", "item_class": "SoulCore", "properties": {}},
        "Metadata/Items/Hidden/X": {"name": "Debug Box", "item_class": "Hidden", "properties": {}},
    },
    "augments.json": {"Metadata/Items/Runes/Iron": {"categories": {"Weapon": {"stat_text": ["+1 to [Strength|Strength]"]}}}},
    "mods.json": {
        "Strength1": {"name": "of the Brute", "domain": "item", "generation_type": "suffix", "groups": ["Strength"],
                      "required_level": 1, "text": "+(5-8) to [Strength|Strength]",
                      "spawn_weights": [{"tag": "belt", "weight": 1}, {"tag": "default", "weight": 0}]},
        "Strength1Ring": {"name": "of the Brute", "domain": "item", "generation_type": "suffix", "groups": ["Strength"],
                          "required_level": 1, "text": "+(5-8) to [Strength|Strength]",
                          "spawn_weights": [{"tag": "ring", "weight": 1}]},
        "Desecrated1": {"name": "Abyssal", "domain": "desecrated", "generation_type": "prefix", "groups": ["G"],
                        "text": "Area contains Abysses", "spawn_weights": []},
        "Monster1": {"name": "Brutal", "domain": "monster", "generation_type": "prefix", "text": "Hits hard"},
    },
    "keywords.json": {"Pin": {"term": "Pin", "definition": "Pinned enemies can't move."},
                      "T": {"term": "Test custom content", "definition": "x"}},
}


class Build(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="repoe-")
        for name, data in FILES.items():
            with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
                json.dump(data, f)
        self.rows, self.ids, self.order = R.rows(self.dir)
        self.by = {(r[0], r[1]): r for r in self.rows}

    def test_every_row_has_the_five_columns_old_apps_read(self):
        self.assertTrue(all(len(r) == 5 for r in self.rows))

    def test_gems_go_to_their_groups_with_their_text(self):
        self.assertEqual(self.by[("Bolt", "Skill Gems")][4], "Fires a lightning bolt.")
        self.assertEqual(self.by[("Bolt", "Skill Gems")][3], "spell")
        self.assertEqual(self.by[("Pierce", "Support Gems")][4], "Supports Projectile Skills.")
        self.assertIn(("Cast on Freeze", "Spirit Gems"), self.by)

    def test_one_unique_row_and_no_alternate_art(self):
        self.assertEqual([r for r in self.rows if r[1] == "Unique Items"], [["Headhunter", "Unique Items", "Belt", "", "Unique Belt"]])

    def test_bases_augments_and_classes_left_out(self):
        self.assertEqual(self.by[("Rope Belt", "Jewellery & Belts")][4], "Requires level 5")
        self.assertIn(("Iron Rune", "Soul Cores & Runes"), self.by)
        self.assertNotIn("Debug Box", {r[0] for r in self.rows})

    def test_each_mod_is_its_own_row_and_monster_mods_stay_out(self):
        mods = [r for r in self.rows if r[1] == "Modifiers"]
        self.assertEqual(len([r for r in mods if r[0] == "of the Brute"]), 2, "same name, two item kinds")
        self.assertEqual(mods[0][4], "+(5-8) to Strength | ilvl 1 | can roll on: belt")
        self.assertIn("Prefix (desecrated)", {r[2] for r in mods})
        self.assertNotIn("Brutal", {r[0] for r in mods})

    def test_ids_keep_the_game_id_and_test_keywords_are_dropped(self):
        self.assertEqual(self.ids["Bolt|Skill Gems"], "Metadata/Items/Gem/SkillGemA")
        self.assertNotIn("Test custom content", {r[0] for r in self.rows})
        self.assertEqual(self.order[0], "Skill Gems")


if __name__ == "__main__":
    unittest.main()
