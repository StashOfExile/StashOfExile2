"""Socketables in Game Search: tools/build_socketdata.py reads RePoE's augments.json and base_items.json into
data/socketdata.json, and tools/gamedb_socketables.py turns it into gamedb.json rows in the Soul Cores & Runes category,
where Game Search folds searchdata.json's row of the same name into each.

    python3.12 -m unittest tests.test_socketdata

The fixture, tests/fixtures/socketables_fixture.json, is 6 socketables cut from RePoE 1.0.0.5.3: a rune, a rune that
opens Marksman mods, two idols, an abyssal eye and a soul core, plus a developer-only test rune."""
import json
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-socketdata-test-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_socketdata as BS                              # noqa: E402
import gamedb_socketables as GS                            # noqa: E402
from soe2 import gamesearch                                # noqa: E402
from soe2.core import datafiles, rune_mods, socketables    # noqa: E402

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "socketables_fixture.json")


def fixture():
    with open(FIXTURE, encoding="utf-8") as f:
        d = json.load(f)
    return BS.build(d["augments"], d["base_items"], "1.0.0.5.3", source="fixture")


class Items(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = fixture()
        cls.by = {r["name"]: r for r in cls.d["items"]}

    def test_counts_match_the_source(self):
        self.assertEqual(self.d["counts"]["source"], 7)
        self.assertEqual(self.d["counts"]["kept"], 6)                # the developer-only rune is left out
        self.assertEqual(self.d["counts"]["kinds"], {"Abyssal Eye": 1, "Idol": 2, "Rune": 2, "Soul Core": 1})
        self.assertNotIn("[DNT] Test Rune", self.by)

    def test_slot_text_is_written_as_searchdata_writes_it(self):
        gaze = self.by["Amanamu's Gaze"]
        boots = next(s for s in gaze["slots"] if s["slot"] == "Boots")
        self.assertEqual(boots["text"], "1% increased Movement Speed per 15 Spirit, up to a maximum of 40% Other "
                                        "Modifiers to Movement Speed except for Sprinting do not apply")
        self.assertEqual((gaze["kind"], gaze["limit"], gaze["level"]), ("Abyssal Eye", "1 Ancient Augment", 60))

    def test_a_slot_with_only_a_bonded_line_keeps_it(self):
        silk = self.by["Idol of Silk"]
        buckler = next(s for s in silk["slots"] if s["slot"] == "Buckler")
        self.assertEqual((buckler["text"], buckler["bonded"]), ("", "30% increased Parry Range"))


class Rows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["name"]: r for r in GS.rows(fixture())}

    def test_sample_row(self):
        r = self.rows["Desert Rune"]
        self.assertEqual((r["id"], r["group"], r["class"]), ("socketable/desert-rune", socketables.GROUP, "Rune"))
        self.assertTrue(r["text"].startswith("Armour: +14% to Fire Resistance | Martial Weapon: Adds 7 to 11 Fire "
                                             "Damage | Wand or Staff: Gain 14% of Damage as Extra Fire Damage | "))
        p = dict(r["props"])
        self.assertEqual(p["Bonded Armour"], "+20 to maximum Life / +20 to maximum Mana")
        self.assertEqual((p["Kind"], p["Requires level"]), ("Rune", "15"))

    def test_the_forge_reads_the_same_lines(self):
        tab = socketables.table([{"n": r["name"], "g": r["group"], "t": r["text"]} for r in self.rows.values()])
        self.assertEqual(socketables.lines_for(tab, "Desert Rune", "sceptre", "weapon"), [])
        self.assertEqual(socketables.lines_for(tab, "Desert Rune", "helmet", "armour"), ["+14% to Fire Resistance"])
        self.assertEqual(socketables.lines_for(tab, "Bear Idol", "helmet", "armour"), ["10% increased Area of Effect"])

    def test_a_rune_that_opens_mods_is_still_found(self):
        rows = [{"n": r["name"], "g": r["group"], "t": r["text"]} for r in self.rows.values()]
        self.assertEqual(rune_mods.runes(rows), [{"name": "Kolr's Hunt", "slot": "Gloves", "tag": "marksman"}])


class Shipped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(datafiles.repo_file(ROOT, "socketdata.json"), encoding="utf-8") as f:
            cls.sd = json.load(f)
        with open(datafiles.repo_file(ROOT, "gamedb.json"), encoding="utf-8") as f:
            cls.db = [r for r in json.load(f)["rows"] if r["group"] == socketables.GROUP]

    def test_data_only_and_never_packed(self):
        self.assertIn("socketdata.json", datafiles.DATA_ONLY)
        self.assertNotIn("socketdata.json", datafiles.SHIPPED)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "socketdata.json")))

    def test_one_row_per_socketable(self):
        self.assertEqual(len([r for r in self.db if not r.get("gone")]), self.sd["counts"]["kept"])
        now = [{k: v for k, v in r.items() if k != "added"} for r in self.db if not r.get("gone")]     # (the daily job's mark)
        self.assertEqual(now, [{k: v for k, v in r.items() if k != "added"} for r in GS.rows(self.sd)])

    def test_game_search_shows_each_once_and_the_forge_keeps_its_lines(self):
        gamesearch.forget()
        try:
            rows = gamesearch.load()["rows"]
            same = [r for r in rows if r["n"] == "Desert Rune"]
            self.assertEqual(len(same), 1)
            self.assertTrue(same[0].get("db") and same[0]["g"] == socketables.GROUP)
            tab = socketables.table(rows)
            self.assertEqual(socketables.lines_for(tab, "Desert Rune", "helmet", "armour"),
                             ["+14% to Fire Resistance"])
            self.assertTrue(any(r["name"] == "Kolr's Hunt" for r in rune_mods.runes(rows)))
        finally:
            gamesearch.forget()


if __name__ == "__main__":
    unittest.main()
