"""i0516: Settings backup. One copy a day, the last 7 kept, one-click restore. A backup never holds a token, an
install id or your characters; a restore keeps this PC's own values for those."""
import json
import os
import shutil
import tempfile
import unittest

from soe2.core import setbackup as SB


class Backup(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="soe2-setbak-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def files(self):
        return sorted(os.listdir(os.path.join(self.dir, SB.FOLDER)))

    def test_clean_drops_tokens_ids_and_characters(self):
        s = {"league": "Standard", "contrib_key": "abc", "contrib_id": "id1", "usage_id": "u", "share_id": "s",
             "identity": {"mine": {"Hero": {}}}, "board_token": "t", "poesessid": "x", "my_password": "p",
             "pc_key": "Ctrl+D", "theme": "dark"}
        self.assertEqual(SB.clean(s), {"league": "Standard", "pc_key": "Ctrl+D", "theme": "dark"})
        self.assertIn("contrib_key", s, "the settings in use are never changed")

    def test_clean_drops_characters_and_the_log_path_inside_other_settings(self):
        s = {"tracker": {"character": "Hero", "character_guess": "Alt", "log_path": "C:/Games/Client.txt", "lines": 1},
             "focus": {"state": {"last_char": "Hero", "levels": {"Hero": 90}, "classes": {"Hero": "Monk"}, "x": 1}},
             "campaign": {"chars": {"Hero": {}}, "last_char": "Hero", "char_levels": {"Hero": 3}, "route": "full"},
             "notes": ["buy for Hero", "keep this"], "by_name": {"Hero": 1, "Other": 2}, "theme": "dark"}
        got = SB.clean(s, names=["Hero"])
        self.assertEqual(got, {"tracker": {"lines": 1}, "focus": {"state": {"x": 1}}, "campaign": {"route": "full"},
                               "notes": ["keep this"], "by_name": {"Other": 2}, "theme": "dark"})
        self.assertNotIn("Hero", json.dumps(got))
        self.assertEqual(s["tracker"]["character"], "Hero", "the settings in use are never changed")

    def test_restore_keeps_this_pcs_characters_and_log_path(self):
        SB.daily(self.dir, {"tracker": {"character": "Old", "lines": 2}, "theme": "light"}, today="2026-12-01")
        now = {"tracker": {"character": "Hero", "log_path": "C:/x/Client.txt", "lines": 1},
               "focus": {"state": {"levels": {"Hero": 90}}}}
        got = SB.restored(self.dir, "2026-12-01", now)
        self.assertEqual(got["tracker"], {"lines": 2, "character": "Hero", "log_path": "C:/x/Client.txt"})
        self.assertEqual(got["focus"], {"state": {"levels": {"Hero": 90}}})
        self.assertEqual(got["theme"], "light")

    def test_one_a_day(self):
        self.assertTrue(SB.daily(self.dir, {"league": "A"}, today="2026-12-09"))
        self.assertFalse(SB.daily(self.dir, {"league": "B"}, today="2026-12-09"), "once a day")
        self.assertEqual(self.files(), ["settings-2026-12-09.json"])
        with open(os.path.join(self.dir, SB.FOLDER, "settings-2026-12-09.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"league": "A"})

    def test_last_seven_kept(self):
        for d in range(1, 11):
            SB.daily(self.dir, {"n": d}, today=f"2026-12-{d:02d}")
        self.assertEqual(self.files(), [f"settings-2026-12-{d:02d}.json" for d in range(4, 11)])

    def test_other_files_in_the_folder_are_left_alone(self):
        os.makedirs(os.path.join(self.dir, SB.FOLDER))
        open(os.path.join(self.dir, SB.FOLDER, "notes.txt"), "w").close()
        for d in range(1, 10):
            SB.daily(self.dir, {}, today=f"2026-12-{d:02d}")
        self.assertIn("notes.txt", self.files())

    def test_list_newest_first_with_words(self):
        for d in (3, 5, 4):
            SB.daily(self.dir, {}, today=f"2026-12-{d:02d}")
        got = SB.listed(self.dir)
        self.assertEqual([day for day, _w in got], ["2026-12-05", "2026-12-04", "2026-12-03"])
        self.assertEqual(got[0][1], "Sat, December 5, 2026")

    def test_restore_keeps_this_pcs_private_values(self):
        SB.daily(self.dir, {"league": "Old", "theme": "light", "contrib_key": "never"}, today="2026-12-01")
        now = {"league": "New", "contrib_key": "mine", "usage_id": "u1", "identity": {"current": "Hero"},
               "added_later": 1}
        merged = SB.restored(self.dir, "2026-12-01", now)
        self.assertEqual(merged, {"league": "Old", "theme": "light", "contrib_key": "mine", "usage_id": "u1",
                                  "identity": {"current": "Hero"}})

    def test_restore_of_a_missing_or_broken_copy_is_none(self):
        self.assertIsNone(SB.restored(self.dir, "2026-12-01", {}))
        os.makedirs(os.path.join(self.dir, SB.FOLDER), exist_ok=True)
        with open(os.path.join(self.dir, SB.FOLDER, "settings-2026-12-02.json"), "w") as f:
            f.write("{broken")
        self.assertIsNone(SB.restored(self.dir, "2026-12-02", {}))
        self.assertIsNone(SB.restored(self.dir, "../settings", {}), "only a day picks a file")

    def test_a_folder_that_cannot_be_written_fails_soft(self):
        path = os.path.join(self.dir, "file")
        open(path, "w").close()
        self.assertFalse(SB.daily(path, {"a": 1}, today="2026-12-09"))


if __name__ == "__main__":
    unittest.main()


class Box(unittest.TestCase):
    """Settings › Advanced › Settings backup: the dropdown lists the days, Restore is grey with none, and a pick
    keeps the same widgets."""
    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        import tkinter as tk
        from unittest import mock
        from soe2.pages import settings_backup as UI
        self.UI = UI
        self.dir = tempfile.mkdtemp(prefix="soe2-setbak-ui-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch.object(UI, "DATA_DIR", self.dir)
        p.start()
        self.addCleanup(p.stop)
        self.row = tk.Frame(self.root)
        self.row.pack()
        self.addCleanup(self.row.destroy)

    def test_empty_then_days_then_restore(self):
        from unittest import mock
        parts = self.UI.build(None, self.row, "#000000")
        self.assertTrue(parts["restore"].instate(["disabled"]))
        self.assertEqual(parts["msg"].cget("text"), self.UI.NONE_YET)
        SB.daily(self.dir, {"league": "Old"}, today="2026-12-05")
        SB.daily(self.dir, {"league": "Older"}, today="2026-12-04")
        kids = self.row.winfo_children()
        parts["fill"]()
        self.assertEqual(self.row.winfo_children(), kids, "the same widgets, updated in place")
        self.assertEqual(parts["var"].get(), "Sat, December 5, 2026")
        self.assertFalse(parts["restore"].instate(["disabled"]))
        restarted, settings = [], {"league": "Now", "contrib_key": "mine"}
        app = type("A", (), {"restart_app": lambda s: restarted.append(1)})()
        with mock.patch.object(self.UI, "SETTINGS", settings), mock.patch.object(self.UI, "save_json"), \
                mock.patch.object(self.UI, "DEFAULTS", {"theme": "dark"}):
            self.assertTrue(self.UI.restore_day(app, "2026-12-04", parts["msg"]))
            self.assertEqual(settings, {"theme": "dark", "league": "Older", "contrib_key": "mine"})
            self.assertEqual(app.restore_settings, settings, "written again after the app's own last save")
            self.assertEqual(restarted, [1])
            self.assertFalse(self.UI.restore_day(app, "2026-11-01", parts["msg"]))
            self.assertIn("can't be read", parts["msg"].cget("text"))

    def test_tick_once_a_day(self):
        from unittest import mock
        app = type("A", (), {})()
        with mock.patch.object(self.UI, "SETTINGS", {"a": 1}), \
                mock.patch("soe2.privacy.known_names", lambda: {"Hero": "<character>"}):
            self.assertTrue(self.UI.tick(app))
            self.assertFalse(self.UI.tick(app))
        self.assertEqual(len(SB.listed(self.dir)), 1)


class RestoreWins(unittest.TestCase):
    def test_on_close_writes_the_restored_settings_after_its_own_save(self):
        import inspect
        from soe2 import app as A
        src = inspect.getsource(A.App.on_close)
        self.assertLess(src.index('save_json("settings.json", SETTINGS)'), src.index('save_json("settings.json", kept)'))
