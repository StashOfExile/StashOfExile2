"""Log text keeps no other player's name; Game Search text cleaning."""
import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from unittest import mock                                 # noqa: E402

from soe2 import buglog, gamecards, privacy               # noqa: E402


class Names(unittest.TestCase):
    def test_chat_names_go(self):
        self.assertEqual(buglog.clean("@From <GUILD> Someone Else: hi"), "@From <player>: hi")
        self.assertEqual(buglog.clean("@To Someone: thanks"), "@To <player>: thanks")

    def test_other_text_stays(self):
        self.assertEqual(buglog.clean("ratio 3:1 at 10:00"), "ratio 3:1 at 10:00")


class ManyNames(unittest.TestCase):
    NAMES = {f"player{i:04d}x": "<character>" for i in range(2000)}

    def test_every_name_goes(self):
        names = {"Short": "<character>", "ShortLonger": "<character>"}
        with mock.patch.object(privacy, "known_names", return_value=names):
            self.assertEqual(privacy.scrub_names("ShortLonger met short, not Shorty."),
                             "<character> met <character>, not Shorty.")

    def test_every_one_of_2000_names_goes(self):
        text = " · ".join(self.NAMES)
        with mock.patch.object(privacy, "known_names", return_value=self.NAMES):
            out = privacy.scrub_names(text)
        self.assertEqual([n for n in self.NAMES if n in out], [])
        self.assertEqual(out.count("<character>"), len(self.NAMES))

    def test_names_with_special_characters(self):
        names = {n: "<character>" for n in ("Ex.ile", "c++", "a*b", "[x]", "Who?", "Dollar$", "back\\slash", "(paren)")}
        text = "Ex.ile, c++ and a*b met [x], Who? Dollar$ back\\slash (paren). Exxile ab"
        with mock.patch.object(privacy, "known_names", return_value=names):
            out = privacy.scrub_names(text)
        self.assertEqual([n for n in names if n in out], [])
        self.assertIn("Exxile ab", out, "a dot in a name matches only a dot")

    def test_a_name_seen_later_in_the_session(self):
        names = {"Alpha": "<character>"}
        with mock.patch.object(privacy, "known_names", side_effect=lambda: dict(names)):
            self.assertEqual(privacy.scrub_names("Alpha and Beta"), "<character> and Beta")
            names["Beta"] = "<character>"                 # seen after the first report
            self.assertEqual(privacy.scrub_names("Alpha and Beta"), "<character> and <character>")

    def test_report_with_many_names_is_quick(self):
        entry = "--- 2026-12-06 10:00:00 [caught] place.py:1\nValueError\n@From Somebody: hi player0007x"
        with mock.patch.object(privacy, "known_names", return_value=self.NAMES):
            t = time.time()
            for _ in range(200):
                out = buglog.clean(entry)
            self.assertLess(time.time() - t, 1.0)
        self.assertNotIn("player0007x", out)


class Speed(unittest.TestCase):
    def test_text_speed(self):
        t = time.time()
        gamecards.parse_text("A" * 200000)
        self.assertLess(time.time() - t, 1.0)


if __name__ == "__main__":
    unittest.main()
