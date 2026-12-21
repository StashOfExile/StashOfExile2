"""A103, Worm: "taking mod lab off the sidebar and having an opt-in setup on the setup cards". Mod Lab starts off
the sidebar; Setup's first step and Settings › Features tick it on, under Codex; a player who rated mods keeps it.

    DISPLAY=:88 python3.12 -m unittest tests.test_mod_lab_opt_in_a103"""
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-a103-modlab-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()

from soe2 import features as FEAT, migrations, sidebar  # noqa: E402
from soe2.config import SETTINGS                        # noqa: E402


class Migration(unittest.TestCase):
    def run_it(self, S, tiers=None, roll_by=None):
        files = {"mod_tiers.json": tiers or {}, "roll_groups.json": roll_by or {}}
        with mock.patch("soe2.config.load_json", lambda name, default: files.get(name, default)):
            migrations._mod_lab_opt_in_a103(S)
        return S

    def test_new_install_hides_it(self):
        self.assertEqual(self.run_it({}), {"pages_off": ["ratemods"]})

    def test_fresh_settings_start_with_it_off(self):
        self.assertIn("mod_lab_opt_in_a103", SETTINGS.get("migrations_done") or [])
        self.assertFalse(FEAT.page_on("ratemods"))

    def test_a_player_with_ratings_keeps_it(self):
        for S, tiers, roll in (({"rated_n": 4}, None, None), ({}, {"gear:ring:# to maximum life": "S"}, None),
                               ({"rm_not_price": ["x"]}, None, None), ({}, None, {"k": {"by": ["S", "A", "B"]}})):
            S = dict(S, pages_off=["regex"])
            self.run_it(S, tiers, roll)
            self.assertEqual(S["pages_off"], ["regex"], S)

    def test_a_player_without_ratings_loses_it_once(self):
        S = self.run_it({"pages_off": ["regex"], "rated_n": 0, "rm_not_price": []})
        self.assertEqual(S["pages_off"], ["regex", "ratemods"])
        self.run_it(S)
        self.assertEqual(S["pages_off"], ["regex", "ratemods"], "never twice in the list")
        self.assertNotIn("mod_lab_opt_in_a103", [s[0] for s in migrations.pending(
            {"migrations_done": ["mod_lab_opt_in_a103"]})], "turned back on, it stays on")

    def test_still_under_codex(self):
        self.assertIn("ratemods", dict(FEAT.PAGE_ROWS)["CODEX"][1])
        self.assertIn("ratemods", [k for _g, ks in sidebar.GROUPS for k in ks])


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class TickItOn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass
        from soe2 import lineicons
        lineicons._CACHE.clear()

    def setUp(self):
        FEAT.set_page("ratemods", False)
        self.app.features_apply()
        self.app.league_list = ["Standard"]
        self.app.league_var.set("Standard")
        self.w = None

    def tearDown(self):
        try:
            if self.w is not None and self.w.winfo_exists():
                self.w.destroy()
        except tk.TclError:
            pass
        self.app.feat_win = None

    def in_sidebar(self):
        return self.app.shell.visible(self.app.shell.modules["ratemods"])

    def setup(self):
        with mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            self.w = self.app.features_picker()
        self.root.update()
        self.w.setup_state["shape"].set("full")
        return self.w

    def test_off_hides_it_from_the_sidebar(self):
        self.assertFalse(self.in_sidebar())

    def test_setup_opt_in_shows_it(self):
        w = self.setup()
        w.setup_go(0)
        self.assertFalse(w.setup_state["feats"]["ratemods"].get(), "Setup shows it unticked")
        w.setup_state["feats"]["ratemods"].set(True)
        with mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            for _ in range(6):
                if str(w.setup_next.cget("text")) == "Done":
                    break
                w.setup_next.invoke()
                self.root.update()
            w.setup_next.invoke()
        self.root.update()
        self.assertTrue(FEAT.page_on("ratemods"))
        self.assertTrue(self.in_sidebar())

    def test_setup_skip_leaves_it_off(self):
        w = self.setup()
        w.setup_skip()
        self.root.update()
        self.assertFalse(FEAT.page_on("ratemods"))
        self.assertTrue(FEAT.page_on("pricecheck"), "Skip still turns the other pages on")

    def test_settings_features_switch(self):
        self.app.features_page_set("ratemods", True)
        self.root.update()
        self.assertTrue(self.in_sidebar())
        self.app.features_page_set("ratemods", False)
        self.root.update()
        self.assertFalse(self.in_sidebar())


if __name__ == "__main__":
    unittest.main()
