"""Game Search's patch picker and Compare: which patches there are, a unique's lines at a patch, and two patches' lines
placed in line with a word per changed line."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core import patchdiff as PD  # noqa: E402

ASTRA = {"implicit": ["+(5-7) to all Attributes"],
         "explicit": ["+(50-100) to all Attributes", "-4 Physical Damage taken from Attack Hits"],
         "versions": {"Current": ["+(5-7) to all Attributes", "+(50-100) to all Attributes",
                                  "-4 Physical Damage taken from Attack Hits"],
                      "Pre 0.2.0": ["+(5-7) to all Attributes", "+(80-100) to all Attributes",
                                    "-4 Physical Damage taken from Attack Hits"]}}


class Patches(unittest.TestCase):
    def test_key(self):
        self.assertEqual(PD.pre_patch("Pre 0.2.0"), "0.2.0")
        self.assertEqual(PD.pre_patch("Pre 0.4.0."), "0.4.0")
        self.assertEqual(PD.pre_patch("Pre 0.2.0F"), "0.2.0f", "r223: a hotfix is its own patch")
        self.assertIsNone(PD.pre_patch("Current"))
        self.assertIsNone(PD.pre_patch("Life (Pre 0.2.0)"))

    def test_list_newest_first(self):
        snap = {"uniques": {"Astramentis": ASTRA, "X": {"versions": {"Current": [], "Pre 0.1.1": []}}}}
        got = PD.patches(["0.5.5.10"], snap, ["0.1.0", "0.2.0", "0.5.5"])
        self.assertEqual(got, ["0.5.5.10", "0.2.0", "0.1.1", "0.1.0"], "0.5.5 is covered by its 0.5.5.10 build")

    def test_newer_than_the_data_is_left_out(self):
        self.assertEqual(PD.patches(["0.4.0.1"], {}, ["0.1.0", "0.5.0"]), ["0.4.0.1", "0.1.0"])


class LinesAt(unittest.TestCase):
    def test_astramentis(self):
        self.assertEqual(PD.unique_lines_at(ASTRA, "0.1.1", "0.5.5.10")[1], "+(80-100) to all Attributes")
        self.assertEqual(PD.unique_lines_at(ASTRA, "0.2.0", "0.5.5.10")[1], "+(50-100) to all Attributes")
        self.assertEqual(PD.unique_lines_at(ASTRA, "0.5.5.10", "0.5.5.10")[1], "+(50-100) to all Attributes")

    def test_the_next_pre_counts(self):
        u = {"versions": {"Current": ["c"], "Pre 0.2.0": ["a"], "Pre 0.4.0": ["b"]}}
        self.assertEqual(PD.unique_lines_at(u, "0.1.0", "0.5.0"), ["a"])
        self.assertEqual(PD.unique_lines_at(u, "0.2.0", "0.5.0"), ["b"])
        self.assertEqual(PD.unique_lines_at(u, "0.3.0", "0.5.0"), ["b"])
        self.assertEqual(PD.unique_lines_at(u, "0.4.0", "0.5.0"), ["c"])

    def test_no_history_is_no_data(self):
        self.assertIsNone(PD.unique_lines_at({"explicit": ["a"]}, "0.1.0", "0.5.0"))
        self.assertIsNone(PD.unique_lines_at(None, "0.1.0", "0.5.0"))


class Align(unittest.TestCase):
    def test_astramentis_one_changed_line(self):
        old = PD.unique_lines_at(ASTRA, "0.1.0", "0.5.5.10")
        new = PD.unique_lines_at(ASTRA, "0.5.5.10", "0.5.5.10")
        self.assertEqual(PD.align(old, new), [
            ("same", "+(5-7) to all Attributes", "+(5-7) to all Attributes"),
            ("changed", "+(80-100) to all Attributes", "+(50-100) to all Attributes"),
            ("same", "-4 Physical Damage taken from Attack Hits", "-4 Physical Damage taken from Attack Hits")])

    def test_added_and_removed_in_place(self):
        got = PD.align(["a", "10 b", "c"], ["a", "x", "20 b", "c", "d"])
        self.assertEqual(got, [("same", "a", "a"), ("added", "", "x"), ("changed", "10 b", "20 b"),
                               ("same", "c", "c"), ("added", "", "d")])
        self.assertEqual(PD.align(["a", "gone", "c"], ["a", "c"]),
                         [("same", "a", "a"), ("removed", "gone", ""), ("same", "c", "c")])

    def test_order_of_the_two(self):
        """The patch shown first may be the newer one: the word follows the patches, not the columns."""
        self.assertEqual(PD.view_rows(["x"], [], a_newer=False), [("removed", "x", "")])
        self.assertEqual(PD.view_rows(["x"], [], a_newer=True), [("added", "x", "")])
        self.assertEqual(PD.view_rows(["10 b"], ["20 b"], a_newer=True), [("changed", "10 b", "20 b")])


class NumbersThatMoved(unittest.TestCase):
    """A95, Worm, 19 Dec: on a changed line the numbers that moved are marked, old and new."""
    def test_radiant_grief_fire_resistance(self):
        self.assertEqual(PD.moved_numbers("+(15-25)% to Fire Resistance", "+(25-35)% to Fire Resistance"), ({0}, {0}))

    def test_only_the_number_that_moved(self):
        self.assertEqual(PD.moved_numbers("Adds 5 to 10 Fire Damage", "Adds 5 to 12 Fire Damage"), ({1}, {1}))
        self.assertEqual(PD.moved_numbers("same 10", "same 10"), (set(), set()))

    def test_count_differs_marks_the_extra(self):
        self.assertEqual(PD.moved_numbers("10 a", "10 a 5"), (set(), {1}))


if __name__ == "__main__":
    unittest.main()
