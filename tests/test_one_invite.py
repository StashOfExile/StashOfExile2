"""A142: one Discord invite everywhere. The old one is in the version history, stashofexile2.py, and nowhere else."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import about_page as A  # noqa: E402
from soe2.core import notices as N  # noqa: E402

# .github/ is the owner's to change: its line goes in with the release pull request, then leaves this list.
HISTORY = {"stashofexile2.py", ".github/ISSUE_TEMPLATE/config.yml"}


class OneInvite(unittest.TestCase):
    def test_every_button_opens_it(self):
        self.assertEqual({A.DISCORD_URL, A.BUGS_INVITE, A.IDEAS_INVITE, *N.DISCORD_LINKS}, {N.DISCORD_INVITE})

    def test_the_old_one_is_gone(self):
        old = "8dwn9" + "kaGNr"
        out = subprocess.run(["git", "grep", "-l", old], cwd=ROOT, capture_output=True, text=True)
        if out.returncode > 1:
            self.skipTest("not a git checkout")
        self.assertEqual(set(out.stdout.split()) - HISTORY, set())


if __name__ == "__main__":
    unittest.main()
