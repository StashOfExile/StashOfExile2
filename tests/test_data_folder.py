"""A118, owner's OK 21 Dec 2026: the shipped data files live in data/, with the same copies in the top folder for two
releases. Every file loads from data/; a 3.4.12 install still gets the daily data from the top folder copies; every
packed file is in the build lists."""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2 import datasync as DS  # noqa: E402 - after the path setup above
from soe2.core import datafiles as DF  # noqa: E402 - after the path setup above

OLD = "v3.4.12"


class Response:
    def __init__(self, code, content=b""):
        self.status_code, self.content = code, content


def serve(asked):
    """A stand-in for main on GitHub, served from this checkout. asked gets each path."""
    def get(url, headers=None, timeout=None):
        assert url.startswith(DS.RAW), url
        rel = url[len(DS.RAW):]
        asked.append(rel)
        p = os.path.join(ROOT, *rel.split("/"))
        if ".." in rel.split("/") or not os.path.isfile(p):
            return Response(404)
        with open(p, "rb") as f:
            return Response(200, f.read())
    return get


def same(a, b):
    with open(a, "rb") as fa, open(b, "rb") as fb:
        return fa.read() == fb.read()


class EveryFileLoadsFromData(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="soe2-a118-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home, self.app = os.path.join(self.tmp, "home"), os.path.join(self.tmp, "app")
        os.makedirs(self.home)
        os.makedirs(os.path.join(self.app, DF.FOLDER))
        for name in DF.SHIPPED:                        # an app with data/ only: no top folder copies
            src = DF.repo_file(ROOT, name)
            self.assertTrue(os.path.isfile(src), f"{name}: not found in data/")
            shutil.copyfile(src, os.path.join(self.app, DF.FOLDER, name))
        p = mock.patch.multiple("soe2.config", P=lambda n: os.path.join(self.home, n), APP_DIR=self.app,
                                RESOURCE_DIR=self.app)
        p.start()
        self.addCleanup(p.stop)
        DF.forget()
        self.addCleanup(DF.forget)

    def test_every_shipped_file_loads_from_data(self):
        for name in DF.SHIPPED:
            with self.subTest(name=name):
                self.assertIsNotNone(DF.load(name), f"{name}: not found or not JSON")
                self.assertEqual(DF.where(name), os.path.join(self.app, DF.FOLDER, name))
                self.assertEqual(DF.packed_file(name), os.path.join(self.app, DF.FOLDER, name))

    def test_data_folder_counts_before_the_top_folder(self):
        with open(os.path.join(self.app, "mapdata.json"), "w", encoding="utf-8") as f:
            f.write('{"areas": {"old": 1}}')
        self.assertEqual(DF.packed("mapdata.json")[0], os.path.join(self.app, DF.FOLDER, "mapdata.json"))
        self.assertNotIn("old", DF.load("mapdata.json")["areas"])

    def test_a_new_install_takes_its_shipped_copies_from_data(self):
        from soe2 import config
        seen = {}
        with mock.patch.object(config, "load_json", lambda n, d=None: None), \
                mock.patch.object(config, "save_json", lambda n, d: seen.update(d)):
            config.refresh_bundled_data()
        for name in config.BUNDLED_DATA:
            with self.subTest(name=name):
                self.assertTrue(same(os.path.join(self.home, name), DF.repo_file(ROOT, name)))

    def test_the_pages_readers_find_data(self):
        from soe2 import campaign, crafthelper, gamedata, moneymakers, mods
        self.assertTrue(campaign.pack().get("acts"))
        self.assertTrue(crafthelper.pack())
        self.assertTrue(moneymakers.shared().get("board_url"))
        self.assertEqual(gamedata._find_file(), os.path.join(self.app, DF.FOLDER, "gamedata.json"))
        self.assertTrue(mods._load_default_rules())
        with open(DF.repo_file(ROOT, "atlasmasters.json"), encoding="utf-8") as f:
            master, choices = next(iter(json.load(f)["masters"].items()))
        self.assertTrue(moneymakers.master_text(master, next(iter(choices))))


class OldInstallStillGetsData(unittest.TestCase):
    """3.4.12's own datasync and pack addresses, read from git, against this checkout as main."""

    def old(self, path):
        r = subprocess.run(["git", "show", f"{OLD}:{path}"], cwd=ROOT, capture_output=True)
        if r.returncode:
            self.skipTest(f"{OLD} is not in this checkout: git fetch --tags")
        return r.stdout.decode("utf-8")

    def old_bundled(self):
        tree = ast.parse(self.old("soe2/config.py"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "BUNDLED_DATA" for t in node.targets):
                return ast.literal_eval(node.value)
        self.fail("BUNDLED_DATA not found in 3.4.12")

    def test_3_4_11_datasync_takes_every_file_from_the_top_folder(self):
        mod = types.ModuleType("soe2._datasync_3411")
        mod.__package__ = "soe2"
        exec(compile(self.old("soe2/datasync.py"), f"{OLD}/soe2/datasync.py", "exec"), mod.__dict__)
        tmp = tempfile.mkdtemp(prefix="soe2-a118-old-")
        self.addCleanup(shutil.rmtree, tmp, True)
        saved, asked = {}, []
        mod.BUNDLED_DATA = self.old_bundled()
        mod.P = lambda n: os.path.join(tmp, n)
        mod.load_json = lambda n, d=None: {}
        mod.save_json = lambda n, d: saved.update({n: d})
        mod.take_notices = lambda: None                        # 3.4.12 has no notice key, so it never asks for them
        with mock.patch("requests.get", serve(asked)):
            mod.run_once()
        self.assertEqual(asked[0], "data_manifest.json")
        self.assertFalse([a for a in asked if a.startswith("data/")], "3.4.12 reads the top folder only")
        taken = saved["data_versions.json"]
        for name in mod.BUNDLED_DATA:
            with self.subTest(name=name):
                self.assertIn(name, taken, f"{name}: 3.4.12 got no daily copy")
                self.assertTrue(same(os.path.join(tmp, name), DF.repo_file(ROOT, name)))

    def test_3_4_11_pack_addresses_still_answer(self):
        for module in ("campaign", "moneymakers", "crafthelper"):
            src = self.old(f"soe2/{module}.py")
            name = re.search(r'^FILE = "([^"]+)"', src, re.M).group(1)
            self.assertIn("/main/{FILE}", src)
            with self.subTest(name=name):
                self.assertTrue(same(os.path.join(ROOT, name), DF.repo_file(ROOT, name)))

    def test_this_version_reads_data(self):
        tmp = tempfile.mkdtemp(prefix="soe2-a118-new-")
        self.addCleanup(shutil.rmtree, tmp, True)
        saved, asked = {}, []
        with mock.patch("requests.get", serve(asked)), mock.patch.object(DS, "take_notices", lambda: None), \
                mock.patch.object(DS, "P", lambda n: os.path.join(tmp, n)), \
                mock.patch.object(DS, "load_json", lambda n, d=None: {}), \
                mock.patch.object(DS, "save_json", lambda n, d: saved.update({n: d})):
            DS.run_once()
        self.assertEqual(asked[0], "data/data_manifest.json")
        files = [a for a in asked if not a.startswith("snapshots/")][1:]
        self.assertTrue(files)
        self.assertTrue(all(a.startswith("data/") for a in files), files)
        self.assertEqual(set(saved["data_versions.json"]), set(DS.BUNDLED_DATA))

    def test_a_manifest_path_can_only_name_its_own_file(self):
        self.assertEqual(DS.where("gamedb.json", {"path": "data/gamedb.json"}), "data/gamedb.json")
        self.assertEqual(DS.where("gamedb.json", {"path": "gamedb.json"}), "gamedb.json")
        self.assertEqual(DS.where("gamedb.json", {"path": "soe2/app.py"}), "data/gamedb.json")
        self.assertEqual(DS.where("gamedb.json", {}), "data/gamedb.json")

    def test_the_manifest_gives_each_file_its_data_path(self):
        with open(DF.repo_file(ROOT, "data_manifest.json"), encoding="utf-8") as f:
            m = json.load(f)
        for name, e in m["files"].items():
            self.assertEqual(e.get("path"), DF.repo_path(name), name)


def add_data(path):
    """Each source and destination pair of every --add-data in a build list."""
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        text = f.read()
    return [tuple(re.split(r"[;:]", m, maxsplit=1)) for m in re.findall(r'--add-data "([^"]+)"', text)]


def norm(p):
    return p.replace("\\", "/")


class BuildLists(unittest.TestCase):
    LISTS = ("build_exe.bat", "build_linux.sh", ".github/workflows/release.yml")

    def test_every_source_exists(self):
        for path in self.LISTS:
            for src, _dst in add_data(path):
                with self.subTest(list=path, src=src):
                    self.assertTrue(os.path.exists(os.path.join(ROOT, *norm(src).split("/"))))

    def test_the_build_scripts_pack_each_file_from_data(self):
        for path in self.LISTS[:2]:
            got = {(norm(s), norm(d)) for s, d in add_data(path)}
            for name in DF.PACKED:
                with self.subTest(list=path, name=name):
                    self.assertIn((DF.repo_path(name), DF.FOLDER), got)
                    self.assertNotIn((name, "."), got, "packed twice")

    def test_release_yml_packs_each_file(self):
        """release.yml is the owner's to change: data/ or, while the top folder copies last, the top folder."""
        got = {(norm(s), norm(d)) for s, d in add_data(self.LISTS[2])}
        for name in DF.PACKED:
            with self.subTest(name=name):
                self.assertTrue((DF.repo_path(name), DF.FOLDER) in got or (name, ".") in got)


class RootCopies(unittest.TestCase):
    def test_check_passes(self):
        import check_root_copies as C
        self.assertEqual(C.problems(), [])

    def test_a_changed_copy_is_caught_and_fixed(self):
        import check_root_copies as C
        tmp = tempfile.mkdtemp(prefix="soe2-a118-copies-")
        self.addCleanup(shutil.rmtree, tmp, True)
        os.makedirs(os.path.join(tmp, DF.FOLDER))
        for name in DF.SHIPPED:
            for p in (DF.repo_file(tmp, name), os.path.join(tmp, name)):
                with open(p, "w", encoding="utf-8") as f:
                    f.write("{}")
        self.assertEqual(C.problems(tmp), [])
        with open(DF.repo_file(tmp, "gamedb.json"), "w", encoding="utf-8") as f:
            f.write('{"rows": []}')
        os.remove(os.path.join(tmp, "mapdata.json"))
        bad = C.problems(tmp)
        self.assertEqual(len(bad), 2, bad)
        self.assertEqual(sorted(C.fix(tmp)), ["gamedb.json", "mapdata.json"])
        self.assertEqual(C.problems(tmp), [])


if __name__ == "__main__":
    unittest.main()
