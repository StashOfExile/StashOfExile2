"""soe2/core/datafiles.py: one place finds, reads and caches the game data files, and says which version a PC has."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core import datafiles as DF  # noqa: E402


class Loader(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp(prefix="soe2-df-data-")
        self.app = tempfile.mkdtemp(prefix="soe2-df-app-")
        self.addCleanup(shutil.rmtree, self.data, True)
        self.addCleanup(shutil.rmtree, self.app, True)
        p = mock.patch.multiple("soe2.config", P=lambda n: os.path.join(self.data, n), APP_DIR=self.app,
                                RESOURCE_DIR=self.app)
        p.start()
        self.addCleanup(p.stop)
        DF.forget()
        self.addCleanup(DF.forget)

    def _put(self, folder, name, text):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            f.write(text)

    def test_the_data_folder_copy_counts_first(self):
        self._put(self.app, "mapdata.json", json.dumps({"areas": {"a": 1}}))
        self._put(self.data, "mapdata.json", json.dumps({"areas": {"b": 2}}))
        self.assertEqual(DF.load("mapdata.json"), {"areas": {"b": 2}})
        self.assertEqual(DF.where("mapdata.json"), os.path.join(self.data, "mapdata.json"))

    def test_a_damaged_copy_falls_back_to_the_app_copy(self):
        self._put(self.data, "mapdata.json", "{not json")
        self._put(self.app, "mapdata.json", json.dumps({"areas": {}}))
        self.assertEqual(DF.load("mapdata.json"), {"areas": {}})

    def test_ok_picks_the_first_copy_that_has_the_right_shape(self):
        self._put(self.data, "bossdata.json", json.dumps({"other": 1}))
        self._put(self.app, "bossdata.json", json.dumps({"maps": {}}))
        self.assertEqual(DF.load("bossdata.json", ok=lambda d: isinstance(d.get("maps"), dict)), {"maps": {}})

    def test_kept_until_forget(self):
        self._put(self.data, "cxnames.json", json.dumps({"a": "A"}))
        first = DF.load("cxnames.json")
        self._put(self.data, "cxnames.json", json.dumps({"a": "B"}))
        self.assertIs(DF.load("cxnames.json"), first)
        DF.forget("cxnames.json")
        self.assertEqual(DF.load("cxnames.json"), {"a": "B"})

    def test_missing_gives_the_default(self):
        self.assertEqual(DF.load("uniquedata.json", default={}), {})
        self.assertIsNone(DF.path("uniquedata.json"))

    def test_stamp_names_every_file_with_its_versions(self):
        self._put(self.data, "searchdata.json", "{}")
        with mock.patch("soe2.config.load_json", lambda n, d=None: {"searchdata.json": 3}):
            rows = {r[0]: r for r in DF.stamp()}
        self.assertEqual(rows["searchdata.json"][2:], (3, "data folder"))
        self.assertEqual(rows["mapdata.json"][3], "none")


class Check(unittest.TestCase):
    def test_check_passes(self):
        import check_datafiles as C
        self.assertEqual(C.main(), 0)

    def test_a_new_loader_is_caught(self):
        import check_datafiles as C
        src = 'import json\nFILE = "mapdata.json"\ndef f():\n    return json.load(open(FILE))\n'
        self.assertTrue(C.opens_data(src, C.game_files()))
        self.assertFalse(C.opens_data('"""reads mapdata.json"""\nimport json\njson.load(open("x"))\n',
                                      C.game_files()), "a docstring naming a file isn't a read of it")


if __name__ == "__main__":
    unittest.main()
