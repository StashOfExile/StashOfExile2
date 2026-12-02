"""3.4.1 owner: the TEST badge shows on nighttest builds (build_soe2.bat, StashOfExile2-Test.exe) and can never
appear in a release build.

    python3.12 -m unittest tests.test_test_badge_341"""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import buildtag as B  # noqa: E402

RELEASE_BUILDERS = [".github/workflows/release.yml", "build_exe.bat", "build_linux.sh", "build_installer.bat",
                    "installer/StashOfExile2.iss"]


class Badge(unittest.TestCase):
    def tagged(self, exe, frozen=True):
        d = tempfile.mkdtemp(prefix="soe2-badge-")
        with open(os.path.join(d, B.FILE), "w", encoding="utf-8") as f:
            f.write("r110 Dec 2 4:00 PM")
        with mock.patch.object(B, "RESOURCE_DIR", d), mock.patch.object(sys, "executable", exe), \
                mock.patch.object(sys, "frozen", frozen, create=True):
            return B.tag()

    def test_test_build_shows_it(self):
        self.assertEqual(self.tagged(r"C:\Builds\nighttest\dist\StashOfExile2-Test.exe"), "r110 Dec 2 4:00 PM")

    def test_release_exe_never_shows_it(self):
        self.assertEqual(self.tagged(r"C:\Program Files\StashOfExile2\StashOfExile2.exe"), "")
        self.assertEqual(self.tagged("/opt/stashofexile2/StashOfExile2"), "")

    def test_no_release_builder_bundles_the_tag(self):
        for rel in RELEASE_BUILDERS:
            p = os.path.join(ROOT, rel)
            if os.path.exists(p):
                with open(p, encoding="utf-8", errors="replace") as f:
                    self.assertNotIn("build_tag", f.read(), rel)

    def test_the_tag_file_is_never_in_git(self):
        with open(os.path.join(ROOT, ".gitignore"), encoding="utf-8") as f:
            self.assertIn("build_tag.txt", f.read().split())
        try:
            files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("no git here")
        self.assertNotIn("build_tag.txt", files.split())


if __name__ == "__main__":
    unittest.main()
