"""3.4.1 owner (r106): a learned Favours title that no longer matches is replaced from the same picture, and
favours_log says why no window was found.

    python3.12 -m unittest tests.test_favours_relearn_341          (or tests/runall.sh)"""
import os
import sys
import tempfile
import unittest

H = tempfile.mkdtemp(prefix="soe2-fvre-")
os.environ["HOME"] = os.environ["APPDATA"] = H
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from soe2 import favours as FV  # noqa: E402
from soe2 import gameart as GA  # noqa: E402


class Relearn(unittest.TestCase):
    def setUp(self):
        self.gray = (np.random.RandomState(7).rand(1080, 1920) * 255).astype(np.uint8)
        GA.keep_screen_look(FV.TITLE_KEY, (np.random.RandomState(1).rand(30, 160) * 255).astype(np.uint8), 1080,
                            {"gdx": 1, "gdy": 1})
        FV.SEEN[0], FV.SEEN[1] = False, 0.0
        self.words, self._fw = [], GA.find_word
        GA.find_word = lambda img, words: (self.words.append(1), self.box)[1]
        self._pg = FV.place_grid
        FV.place_grid = lambda gray, x, y, s, reach=None: (x, y)

    def tearDown(self):
        GA.find_word, FV.place_grid = self._fw, self._pg

    def test_a_stale_title_is_learned_again(self):
        self.box = (300, 60, 460, 90)
        win = FV.find_window(self.gray, FV.title_template())
        self.assertIsNotNone(win)
        self.assertEqual(len(self.words), 1)
        self.assertEqual(FV.find_window(self.gray, FV.title_template())[3] > 0.99, True)   # (the new title matches)
        self.assertEqual(len(self.words), 1)

    def test_the_grid_finds_the_window_without_a_text_reader(self):
        self.box = None
        FV.place_grid = self._pg                                    # (the real one: it places the grid)
        g = np.full((1440, 2560), 20, np.uint8)
        for c in range(FV.COLS + 1):                                # (a grid of cell borders at the window's place)
            x = FV.GRID_AT[0] + c * FV.CELL
            g[FV.GRID_AT[1]:FV.GRID_AT[1] + FV.ROWS * FV.CELL + 1, x - 1:x + 1] = 140
        for r in range(FV.ROWS + 1):
            y = FV.GRID_AT[1] + r * FV.CELL
            g[y - 1:y + 1, FV.GRID_AT[0]:FV.GRID_AT[0] + FV.COLS * FV.CELL + 1] = 140
        win = FV.find_window(g, "ocr")
        self.assertIsNotNone(win)
        gx, gy, cell = FV.grid_box(win)
        self.assertLessEqual(abs(gx - FV.GRID_AT[0]) + abs(gy - FV.GRID_AT[1]), 2)
        self.assertEqual(self.words, [])                            # (the text reader was never asked)

    def test_no_window_says_why_and_reads_once_a_minute(self):
        self.box = None
        self.assertIsNone(FV.find_window(self.gray, FV.title_template()))
        self.assertIn("the learned title matched", FV.WHY[0])
        self.assertIn("the text reader found no Favours title", FV.WHY[0])
        self.assertIsNone(FV.find_window(self.gray, FV.title_template()))
        self.assertEqual(len(self.words), 1)                       # (not again within the minute)


if __name__ == "__main__":
    unittest.main()
