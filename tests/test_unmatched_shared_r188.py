"""r188 owner: Unmatched mods says which mods were shared, so the list is safe to clear.

    python3.12 -m unittest tests.test_unmatched_shared_r188"""
import os
import sys
import tempfile
import unittest
from unittest import mock

H = tempfile.mkdtemp(prefix="soe2-unm-")
os.environ["HOME"] = os.environ["APPDATA"] = H
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import communitymods as CM  # noqa: E402
from soe2 import settings_page as SP  # noqa: E402

PAGE = next(c for c in vars(SP).values() if isinstance(c, type) and hasattr(c, "unmatched_shared_words"))


class Shared(unittest.TestCase):
    def test_words(self):
        sent = {"unmatched": [CM.unmatched_line("9% chance to Daze on Hit")["text"]]}
        with mock.patch.object(CM, "sent_state", lambda: sent), mock.patch.object(CM, "sharing", lambda: True):
            got = PAGE.unmatched_shared_words(["9% chance to Daze on Hit", "Grants Skill: Spear Throw x"])
        self.assertEqual(got["9% chance to Daze on Hit"], "✓ Shared")
        self.assertEqual(got["Grants Skill: Spear Throw x"], "Not shared yet")

    def test_sharing_off(self):
        with mock.patch.object(CM, "sent_state", lambda: {}), mock.patch.object(CM, "sharing", lambda: False):
            got = PAGE.unmatched_shared_words(["+5(4) to Level of all Projectile Skills"])
        self.assertEqual(got["+5(4) to Level of all Projectile Skills"], "Not shared")


if __name__ == "__main__":
    unittest.main()
