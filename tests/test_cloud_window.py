"""Path of Exile 2 in GeForce Now: the game window is found by its exact title."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


class CloudWindow(unittest.TestCase):
    """Path of Exile 2 in GeForce Now: Detect and the overlay find its window by its exact title."""
    WINS = [("NVIDIA GeForce NOW", "CEFCLIENT"), ("Path of Exile 2 on GeForce NOW", "CEFCLIENT"), ("Notes", "Notepad")]

    def test_detect_finds_the_geforce_now_window(self):
        from soe2 import gamewin
        self.assertEqual(gamewin.detect(lambda: self.WINS), "Path of Exile 2 on GeForce NOW")
        self.assertEqual(gamewin.titles(lambda: self.WINS)[0], "Path of Exile 2 on GeForce NOW")

    def test_the_game_itself_comes_first(self):
        from soe2 import gamewin
        wins = self.WINS + [("Path of Exile 2", gamewin.GAME_CLASS)]
        self.assertEqual(gamewin.detect(lambda: wins), "Path of Exile 2")

    def test_only_the_exact_title_counts(self):
        from soe2 import gamewin, overlay
        self.assertFalse(gamewin.is_cloud("NVIDIA GeForce NOW"))
        self.assertTrue(overlay.title_is_game("Path of Exile 2 on GeForce NOW"))
        self.assertFalse(overlay.title_is_game("Path of Exile 2 on GeForce NOW - guide video"))
        self.assertFalse(overlay.title_is_game("Path of Exile 2 on GeForce NOW", "Some Other Title"),
                         "a title typed by hand is matched exactly")

if __name__ == "__main__":
    unittest.main()
