"""r191 owner: the Arbiter of Ash's Calamity Fragments left the map device in 0.5, so New strat's + Fragment list
leaves them out. The game data still lists them. r193 owner: the Crisis Fragments are in the game's list, so they are
back; tests/test_device_fragments_r193.py holds the full list.

    python3.12 -m unittest tests.test_fragments_gone_r191"""
import os
import sys
import tempfile
import unittest

os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp(prefix="soe2-test-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import gamedata  # noqa: E402
from soe2 import moneymakers as MM  # noqa: E402


class Fragments(unittest.TestCase):
    def test_arbiter_fragments_left_out(self):
        got = MM.fragments()
        for name in MM.GONE_FRAGMENTS:
            self.assertNotIn(name, got)
        self.assertFalse(any("Crisis" in n for n in MM.GONE_FRAGMENTS), "r193: Crisis Fragments are back")

    def test_game_data_still_has_them(self):
        cur = gamedata.load().get("currency") or {}
        self.assertTrue(all(n in cur for n in MM.GONE_FRAGMENTS), "a renamed one would slip back in unseen")

    def test_crisis_fragments_stay(self):
        got = MM.fragments()
        for name in ("Ancient Crisis Fragment", "Faded Crisis Fragment", "Weathered Crisis Fragment"):
            self.assertIn(name, got)


if __name__ == "__main__":
    unittest.main()
