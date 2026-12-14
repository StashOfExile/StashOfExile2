"""Owner, 14 Dec 2026: no reassurance or lines on how setup or settings work in UI text. check_ui_text fails on
"change it later", "you can always", "get started" and "don't worry", and still passes a plain line."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_ui_text as C   # noqa: E402


def flagged(text):
    return bool(C.FILLER.search(C.FILLER_OK.sub("", text)))


class Reassurance(unittest.TestCase):
    def test_banned_phrases_fail(self):
        for text in ("Change it later: Settings › Privacy & community.", "Change them later in Settings.",
                     "Every answer can be changed later in Settings.", "You can always turn it off.",
                     "Get started", "Don't worry, nothing is sent.", "Dont worry"):
            self.assertTrue(flagged(text), text)

    def test_plain_lines_pass(self):
        for text in ("Which league do you play?", "11 questions, about two minutes.", "Start",
                     "A card over the game, next to the item."):
            self.assertFalse(flagged(text), text)


if __name__ == "__main__":
    unittest.main()
