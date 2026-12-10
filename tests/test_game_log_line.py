"""Setup and About say what the game's log is read for, in the same words as docs/PRIVACY.md."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import about_page, features_page  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class GameLogLine(unittest.TestCase):
    def test_same_line_in_setup_and_about(self):
        self.assertIs(about_page.GAME_LOG_LINE, features_page.GAME_LOG_LINE)

    def test_names_the_file_and_what_it_is_read_for(self):
        line = features_page.GAME_LOG_LINE
        for word in ("Client.txt", "zone changes", "whispers", "deaths", "run times", "never leaves your PC"):
            self.assertIn(word, line)

    def test_matches_privacy_doc(self):
        with open(os.path.join(ROOT, "docs", "PRIVACY.md"), encoding="utf-8") as f:
            doc = f.read()
        for word in ("Client.txt", "zone changes, whispers, deaths and run times", "never leaves your PC"):
            self.assertIn(word, doc)

    def test_setup_and_about_show_it(self):
        for mod in (features_page, about_page):
            with open(mod.__file__, encoding="utf-8") as f:
                self.assertIn("GAME_LOG_LINE", f.read().split("GAME_LOG_LINE", 1)[1])


if __name__ == "__main__":
    unittest.main()
