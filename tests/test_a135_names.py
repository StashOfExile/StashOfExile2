"""A135, Worm, 22 Dec 2026: "Portable vs Installer exe's on github need named accordingly". The release has
Setup-StashOfExile2-<version>.exe, Portable-StashOfExile2-<version>.exe and, for the updater, StashOfExile2.exe.

  * the updater takes the updater's file in every order GitHub can list them, and never the installer
  * the updater of 3.0.0 to 3.0.5, which had no rule against an installer, stays right as well
  * the release notes open with one big link to Setup, then one line for Portable

    python3.12 -m unittest tests.test_a135_names"""
import itertools
import os
import subprocess
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import updates  # noqa: E402

V = "9.9.9"
NAMES = (f"Setup-StashOfExile2-{V}.exe", f"Portable-StashOfExile2-{V}.exe", "StashOfExile2.exe",
         f"StashOfExile2_build_kit_{V}.zip")


def rel(names):
    base = f"https://github.com/{updates.REPO}/releases/download/v{V}/"
    return {"assets": [{"name": n, "browser_download_url": base + n} for n in names]}


def pick_3_0(release):
    """soe2/updates.py pick_asset() of 3.0.0 to 3.0.5: every .exe, those named stashofexile2 first."""
    exe = [a for a in release["assets"] if a["name"].lower().endswith(".exe")]
    exe.sort(key=lambda a: not a["name"].lower().startswith("stashofexile2"))
    return exe[0]


class Names(unittest.TestCase):
    def test_every_updater_takes_its_own_file(self):
        with mock.patch.object(updates.sys, "platform", "win32"):
            for order in itertools.permutations(NAMES):
                self.assertEqual(updates.pick_asset(rel(order), frozen=True)["name"], "StashOfExile2.exe", order)
                self.assertEqual(pick_3_0(rel(order))["name"], "StashOfExile2.exe", order)

    def test_a_setup_that_starts_with_the_app_name_breaks_3_0(self):
        """Why the name starts with Setup."""
        bad = (f"StashOfExile2-Setup-{V}.exe", "StashOfExile2.exe")
        self.assertIn("Setup", pick_3_0(rel(bad))["name"])

    def test_the_notes_open_with_the_download(self):
        out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "release_notes.py"), V, "--sha", "a" * 64, "b" * 64,
                              "--setup", "c" * 64], capture_output=True, text=True, cwd=ROOT, encoding="utf-8").stdout
        lines = [x for x in out.splitlines() if x]
        self.assertTrue(lines[0].startswith("## [Download for Windows](https://github.com/"), lines[0])
        self.assertIn(NAMES[0], lines[0])
        self.assertIn(NAMES[1], lines[1])
        self.assertIn("isn't affiliated with or endorsed by Grinding Gear Games in any way.", out)


if __name__ == "__main__":
    unittest.main()
