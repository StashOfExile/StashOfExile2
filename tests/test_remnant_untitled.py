"""3.3.0 (owner: the Expedition helper said "nothing here" on an open Runeshape Combinations book): the title's script
font can defeat OCR, so reward lines with an amount stand in for the title."""
import unittest

from soe2 import remnant as RM


class UntitledBook(unittest.TestCase):
    def test_reward_lines_count(self):
        lines = ["1x Swift Alloy", "2x Chaos Orb", "3x Orb of Alchemy", "1x Warding Rune of Hollowing"]
        self.assertEqual(sum(1 for t in lines if RM.QTY.search(t)), 4)
        self.assertGreaterEqual(4, RM.UNTITLED_ROWS)

    def test_map_ground_is_not_a_book(self):
        lines = ["Checkpoint", "Stone Targe", "596 Gold"]
        self.assertLess(sum(1 for t in lines if RM.QTY.search(t)), RM.UNTITLED_ROWS)

    def test_title_words_include_parts(self):
        import inspect
        src = inspect.getsource(RM.title_score)
        for w in ("runeshape", "combinations", "runeshap", "combinat"):
            self.assertIn(f'"{w}"', src)


if __name__ == "__main__":
    unittest.main()
