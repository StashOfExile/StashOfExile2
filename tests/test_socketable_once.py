"""Each rune, soul core, idol, abyssal eye and congealed mist shows once in Game Search: gamedb.json holds its row,
and searchdata.json leaves it out, so 3.4.12 and older, which add gamedb.json's rows to searchdata.json's with no
merge, show it once too. tools/build_searchdata.py and the daily job drop the moved rows; the daily job never puts
them back as gone.

    python3.12 -m unittest tests.test_socketable_once          needs a display, e.g. Xvfb :88"""
import collections
import copy
import json
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-sockonce-test-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import gamedb_socketables as GS                            # noqa: E402
import update_game_data as U                               # noqa: E402
from soe2 import gamesearch                                # noqa: E402
from soe2.core.socketables import GROUP                    # noqa: E402


def shipped(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def db_socketables():
    return [r for r in shipped("gamedb.json")["rows"] if r.get("group") == GROUP]


class ShippedFiles(unittest.TestCase):
    def test_no_socketable_name_in_both_files(self):
        db = {r["name"] for r in db_socketables()}
        self.assertGreater(len(db), 300)
        both = sorted(r[0] for r in shipped("searchdata.json")["rows"] if r[1] == GROUP and r[0] in db)
        self.assertEqual(both, [])

    def test_no_mark_left_for_a_moved_row(self):
        sd, db = shipped("searchdata.json"), {f"{r['name']}|{GROUP}" for r in db_socketables()}
        for part in ("ids", "gone", "added"):
            self.assertFalse(db & set(sd.get(part) or {}), part)

    def test_an_old_style_load_gives_each_socketable_once(self):
        """3.4.12's gamesearch.load: searchdata.json's rows, then gamedb.json's rows added after them."""
        rows = [{"n": n, "g": g} for n, g, _c, _k, _t in shipped("searchdata.json")["rows"]]
        rows += [{"n": r["name"], "g": r["group"]} for r in shipped("gamedb.json")["rows"]]
        seen = collections.Counter(r["n"] for r in rows if r["g"] == GROUP)
        self.assertEqual(sorted(n for n, c in seen.items() if c > 1), [])


class DailySync(unittest.TestCase):
    def test_a_pc_with_the_old_files_takes_both(self):
        """gamedb.json 16 had no socketables and searchdata.json 4 had them: a PC holding those two takes both new
        copies, so the socketables never go missing in between."""
        from soe2 import datasync
        with open(os.path.join(ROOT, "data", "data_manifest.json"), encoding="utf-8") as f:
            manifest = json.load(f)
        files, _snaps = datasync.plan(manifest, {"gamedb.json": 16, "searchdata.json": 4}, set())
        self.assertTrue({"gamedb.json", "searchdata.json"} <= {n for n, _v, _s in files}, files)


class Builder(unittest.TestCase):
    def test_moved_keys_come_from_socketdata_and_gamedb(self):
        keys = GS.moved_keys(ROOT)
        self.assertIn(f"Kolr's Hunt|{GROUP}", keys)
        self.assertIn(f"Amanamu's Gaze|{GROUP}", keys)
        self.assertNotIn(f"Rune of Acrobatics|{GROUP}", keys)

    def test_drop_moved_leaves_other_rows(self):
        rows = [["Iron Rune", GROUP, "Rune", "", "Martial Weapon: x"], ["Iron Rune", "Other Items", "X", "", ""],
                ["Old Rune", GROUP, "Rune", "", "Gloves: y"]]
        kept, dropped = GS.drop_moved(rows, {f"Iron Rune|{GROUP}"})
        self.assertEqual([r[0] + "|" + r[1] for r in kept], ["Iron Rune|Other Items", f"Old Rune|{GROUP}"])
        self.assertEqual(len(dropped), 1)

    def test_daily_job_does_not_put_a_moved_row_back(self):
        old = {"rows": [["Iron Rune", GROUP, "Rune", "", "a"], ["Gone Belt", "Unique Items", "Belt", "", ""]]}
        new = {"rows": []}
        kept = U.keep_missing("searchdata.json", copy.deepcopy(old), new, "1.0.0", moved={f"Iron Rune|{GROUP}"})
        self.assertEqual(kept, ["Gone Belt|Unique Items"])
        self.assertEqual([r[0] for r in new["rows"]], ["Gone Belt"])
        self.assertEqual(new["gone"], {"Gone Belt|Unique Items": "1.0.0"})


class NewApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gamesearch.forget()
        cls.rows = [r for r in gamesearch.load()["rows"] if r.get("g") == GROUP]

    @classmethod
    def tearDownClass(cls):
        gamesearch.forget()

    def test_each_socketable_once(self):
        seen = collections.Counter(r["n"] for r in self.rows)
        self.assertEqual(sorted(n for n, c in seen.items() if c > 1), [])

    def test_all_its_fields(self):
        row = next(r for r in self.rows if r["n"] == "Kolr's Hunt")
        props = dict(tuple(p) for p in row["props"])
        self.assertEqual(props["Kind"], "Rune")
        self.assertIn("Bonded Gloves", props)
        self.assertTrue(row.get("db"))
        self.assertTrue(row.get("wiki"), "its wiki link, as searchdata.json's rows had")
        self.assertTrue(any(x.startswith("Prefix: ") for x in row.get("ul") or ()), "the mods the rune opens")
        self.assertFalse(row.get("also_t"), "no second, older text beside the fields")


if __name__ == "__main__":
    unittest.main()
