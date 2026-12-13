"""Owner, 6 Dec: "over the game" never comes back in text a player reads; tools/check_words.py stops it."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_words as W  # noqa: E402  tools/ is not a package


class OverTheGame(unittest.TestCase):
    def test_a_player_string_fails(self):
        src = 'TIP = "Opens a small calculator over the game"\n'
        self.assertEqual(len(W.over_game_in_code(src, "soe2/x.py")), 1)

    def test_adjacent_literals_count_as_one_string(self):
        src = 'TIP = ("Shows a card over "\n       "the game")\n'
        self.assertEqual(len(W.over_game_in_code(src, "soe2/x.py")), 1)

    def test_docstrings_comments_and_the_game_bar_pass(self):
        src = ('"""The card over the game."""\n'
               'def f():\n    """Drawn over the game."""\n    return 1  # over the game\n'
               'NOTE = "a small bar now, over the Game bar"\n')
        self.assertEqual(W.over_game_in_code(src, "soe2/x.py"), [])

    def test_the_app_has_none_today(self):
        self.assertEqual(W.over_game(ROOT, W.tracked(ROOT)), [])


if __name__ == "__main__":
    unittest.main()
