"""6 Dec: boss data first - tools/build_bossdata.py and what soe2/bosses.py reads from it."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_bossdata as BB  # noqa: E402

AUDIO = {
    "Ignagduk_FightStart_Random": {"npcs": [{"id": "Metadata/Monsters/IgnagdukBogWitch",
                                             "name": "Ignagduk, the Bog Witch"}], "text": "Ackhh-tack, pok ta!"},
    "SirenBoss_Death_01": {"npcs": [{"id": "Metadata/Monsters/SirenMonster/SirenBoss", "name": "Siren"}],
                           "text": "We could have been... <italic>{so much more.}"},
    "SirenBoss_KillsPlayer_1": {"npcs": [{"id": "Metadata/Monsters/SirenMonster/SirenBoss", "name": "Siren"}],
                                "text": "Rest now."},
    "VoranaToTheDeathRandom": {"npcs": [{"id": "Metadata/Monsters/Reaper", "name": "Vorana, Last to Fall"}],
                               "text": "To the death!"},
    "Zana_1": {"npcs": None, "text": "No speaker."},
    "Broken": "a row of another shape",
}
SRC = {"game": "0.5", "maps": {
    "Sump": {"bosses": ["Brakka, the Withered Crone"], "kind": "Map", "ids": ["MapSump"]},
    "Siren map": {"bosses": ["Diamora, Song of Death"], "kind": "Map", "ids": []},
    "Reaper map": {"bosses": ["Vorana, Last to Fall"], "kind": "Map", "ids": []},
    "Quiet map": {"bosses": ["Zekoa, the Headcrusher"], "kind": "Map", "ids": []}},
    "info": {"Brakka, the Withered Crone": {"resist": {"Fire": 90}, "source": "poe2db.tw"}},
    "speakers": {"Brakka, the Withered Crone": {"ids": ["Metadata/Monsters/IgnagdukBogWitch"]},
                 "Diamora, Song of Death": {"ids": ["Metadata/Monsters/SirenMonster/SirenBoss"]}}}


class Build(unittest.TestCase):
    def setUp(self):
        self.d = BB.build(SRC, AUDIO)

    def test_lines_go_to_the_boss_that_speaks_them(self):
        self.assertEqual(self.d["voice"]["Brakka, the Withered Crone"]["fight"], ["Ackhh-tack, pok ta!"])

    def test_death_line_found_and_markup_cleaned(self):
        v = self.d["voice"]["Diamora, Song of Death"]
        self.assertEqual(v["death"], ["We could have been... so much more."])
        self.assertIn("Rest now.", v["fight"])                 # a player-dies taunt is no death line

    def test_a_boss_named_in_the_game_files_needs_no_log(self):
        v = self.d["voice"]["Vorana, Last to Fall"]
        self.assertEqual((v["fight"], v["death"]), (["To the death!"], []))    # "ToTheDeath" is a fight line

    def test_silent_boss_has_no_voice(self):
        self.assertNotIn("Zekoa, the Headcrusher", self.d["voice"])

    def test_source_stays_in_the_tools_file(self):
        self.assertEqual(self.d["info"]["Brakka, the Withered Crone"], {"resist": {"Fire": 90}})

    def test_speakers_from_a_log(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("2026/12/01 10:00:00 1 a [INFO Client 9] Brakka, the Withered Crone: Ackhh-tack, pok ta!\n" * 3)
            f.write("2026/12/01 10:00:01 1 a [INFO Client 9] SomePlayer: Ackhh-tack, pok ta!\n")
        try:
            _i, _n, by_text = BB.lines_by_speaker(AUDIO)
            got = BB.speakers_from_log(f.name, {"Brakka, the Withered Crone"}, by_text)
        finally:
            os.unlink(f.name)
        self.assertEqual(got, {"Brakka, the Withered Crone": ["Metadata/Monsters/IgnagdukBogWitch"]})


class ShippedData(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "data", "bossdata.json"), encoding="utf-8") as f:
            self.d = json.load(f)

    def test_every_voiced_boss_is_on_the_list(self):
        bosses = {b for e in self.d["maps"].values() for b in e["bosses"]}
        self.assertTrue(set(self.d["voice"]) <= bosses)
        self.assertGreaterEqual(len(self.d["voice"]), 50)

    def test_built_not_hand_edited(self):
        src = BB.read(BB.SRC)
        self.assertEqual(self.d["maps"], src["maps"])


class NewPatch(unittest.TestCase):
    """The 1.0 pass: nothing removed, new marked, new areas listed for a person."""
    def test_keep_and_mark(self):
        import update_game_data as U
        old = {"maps": {"Sump": {"bosses": ["Brakka"], "ids": ["MapSump"]}},
               "voice": {"Brakka": {"fight": ["a"], "death": []}}}
        new = {"maps": {"Sump": {"bosses": ["Brakka"], "ids": ["MapSump"]}, "New": {"bosses": ["X"], "ids": []}},
               "voice": {}}
        self.assertEqual(U.keep_missing("bossdata.json", old, new, "1.0"), 1)
        self.assertEqual(new["voice"]["Brakka"]["gone"], "1.0")
        self.assertEqual(U.mark_new("bossdata.json", old, new, "1.0"), 1)
        self.assertEqual(new["maps"]["New"]["added"], "1.0")

    def test_new_areas(self):
        src = {"maps": {"Sump": {"bosses": ["Brakka"], "ids": ["MapSump"]}}}
        areas = {"MapSump": {"name": "Sump", "bosses": ["M/A"]},
                 "MapNew": {"name": "New Place", "bosses": ["Metadata/Monsters/New/Boss"]},
                 "MapShop": {"name": "Campsite", "bosses": ["Metadata/Monsters/NPC/DogTrader_"]},
                 "Town": {"name": "Town", "bosses": ["M/B"]}}
        self.assertEqual(BB.new_areas(src, areas), [("MapNew", "New Place", ["Metadata/Monsters/New/Boss"])])


class Says(unittest.TestCase):
    def test_log_lines(self):
        from soe2 import bosses as B
        B._D.clear()
        B._D.update({"maps": {}, "info": {}, "voice": {
            "Xesht, We That Are One": {"fight": ["We are one!"], "death": ["Ugh...! We That Failed..."]}}})
        try:
            pre = "2026/12/01 10:00:00 1 a [INFO Client 9] "
            self.assertEqual(B.says(pre + "Xesht, We That Are One: Ugh...!  We That Failed..."),
                             ("Xesht, We That Are One", "death"))
            self.assertEqual(B.says(pre + "Xesht, We That Are One: We are one!"), ("Xesht, We That Are One", "fight"))
            self.assertIsNone(B.says(pre + "SomePlayer: Ugh...! We That Failed..."))
            self.assertEqual(B.kind("Xesht, We That Are One"), "death")
            self.assertEqual(B.kind("Zekoa, the Headcrusher"), "silent")
        finally:
            B._D.clear()


if __name__ == "__main__":
    unittest.main()
