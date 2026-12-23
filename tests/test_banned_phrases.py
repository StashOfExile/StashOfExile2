"""docs/banned_phrases.txt is the plain list a checker in any language can read. It holds what the Python checks look
for, and each line's example is caught by its own pattern and by one of those checks."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_tooltips  # noqa: E402  tools/ is not a package
import check_ui_text  # noqa: E402  same reason
import check_words  # noqa: E402  same reason

LIST = os.path.join(ROOT, "docs", "banned_phrases.txt")
NARRATION = re.compile(r"\bonce [a-z ]{1,20} has\b", re.I)          # .vale/styles/SoE2/Narration.yml has this one
CHECKS = [check_ui_text.FILLER, check_ui_text.VAGUE_TIME, check_ui_text.CLICK_TO, check_tooltips.FILLER,
          check_words.OVER_GAME, NARRATION] + [rx for rx, _fix in check_words.BANNED]

LEFT_OUT = {r"at\sonce": "at" + " once",
            r"like [\w-]+\.(re|com|net|io|gg|tw|org|ninja|app|dev)": "prices like " + "example.com"}


def rows():
    with open(LIST, encoding="utf-8") as f:
        return [ln.rstrip("\n").split("\t") for ln in f if ln.strip() and not ln.startswith("#")]


def rx(pattern):
    return re.compile(rf"\b(?:{pattern})\b", re.I)


class BannedPhrases(unittest.TestCase):
    def test_each_line_finds_its_example_and_so_does_a_check(self):
        for pattern, example, instead in rows():
            with self.subTest(pattern=pattern):
                text = LEFT_OUT[pattern] if example == "-" else example
                self.assertTrue(rx(pattern).search(text))
                self.assertTrue(any(c.search(text) for c in CHECKS))
                self.assertTrue(instead)

    def test_no_phrase_of_the_checks_is_missing(self):
        pats = [rx(r[0]) for r in rows()]
        for text in ("seamlessly", "robust", "powerful", "simply", "just", "easily", "really", "please note",
                     "it is important to note", "will appear", "appears here", "shows up here", "get started",
                     "at" + " once", "change them later", "can be changed later", "you can always", "dont worry",
                     "right away", "soon", "click to", "one click", "over the game"):
            with self.subTest(text=text):
                self.assertTrue(any(c.search(text) for c in CHECKS), "no check looks for this any more")
                self.assertTrue(any(p.search(text) for p in pats), "add it to docs/banned_phrases.txt")
        words = re.findall(r"[a-z]{4,}", check_ui_text.FILLER.pattern.replace("\\b", " "))
        listed = " ".join(r[0] for r in rows())
        self.assertEqual([w for w in words if w not in listed and w != "once"], [])


if __name__ == "__main__":
    unittest.main()
