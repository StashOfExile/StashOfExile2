"""A100, Worm, 20 Dec 2026: "League plan button appears twice in the startup cards, it needs to be disabled by
default, the general consensus is that people hate it and don't use it, same with the trade whisper watcher."
Setup asks League Plan once, on its pages step; League Plan and the Trade Whisper Watcher start off on a new install.
Owner, 21 Dec: "off by default, not turn off if people are using it. Do not force it off for people." """
import os
import sys
import tempfile
import unittest

os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp(prefix="soe2-a100-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import features_page as FP  # noqa: E402
from soe2 import config, focus, migrations, whispers  # noqa: E402
from unittest import mock  # noqa: E402
from soe2.alerts_page import AlertsPage  # noqa: E402


class SetupAsksOnce(unittest.TestCase):
    def test_no_league_plan_on_the_helpers_step(self):
        groups = FP.setup_helper_groups(AlertsPage.HELPER_GROUPS)
        keys = [k for _g, ks in groups for k in ks]
        self.assertNotIn("focus", keys)
        self.assertIn("whispers", keys, "the Trade Whisper Watcher stays, off")
        self.assertEqual(len(keys), sum(len(ks) for _g, ks in AlertsPage.HELPER_GROUPS) - 1)

    def test_overlay_helpers_keep_its_switch(self):
        self.assertIn("focus", [k for _g, ks in AlertsPage.HELPER_GROUPS for k in ks])


class OffByDefault(unittest.TestCase):
    def test_new_install_defaults(self):
        self.assertFalse(focus.DEFAULTS["on"])
        self.assertFalse(whispers.DEFAULTS["on"])

    def test_existing_install_keeps_what_it_had(self):
        S = {"focus": {"on": True, "goals": [{"id": 1}]}, "whispers": {"on": True, "sound": False},
             "pages_off": ["regex"], "migrations_done": []}
        with mock.patch.object(config, "SETTINGS_NEW", False):
            migrations._plan_whispers_off_a100(S)
        self.assertTrue(S["focus"]["on"])
        self.assertTrue(S["whispers"]["on"])
        self.assertEqual(S["pages_off"], ["regex"])

    def test_new_install_starts_off(self):
        S = {}
        with mock.patch.object(config, "SETTINGS_NEW", True):
            migrations._plan_whispers_off_a100(S)
        self.assertEqual(S, {"focus": {"on": False}, "whispers": {"on": False}, "pages_off": ["plan"]})

    def test_turned_back_on_stays(self):
        done = {"migrations_done": ["plan_whispers_off_a100"], "focus": {"on": True}}
        self.assertNotIn("plan_whispers_off_a100", [s[0] for s in migrations.pending(done)])


if __name__ == "__main__":
    unittest.main()
