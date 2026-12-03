"""3.4.1 owner (Finish Line 6): "Nothing found here." on open books whose rows were read and priced - the reader's
"lx" / "Ix" for "1x" wasn't counted. Unique rows say "varies"; tags go on the next key or click after 2 s.

    python3.12 -m unittest tests.test_remnant_book_341"""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import remnant as RM, remnant_page as RP  # noqa: E402

HOST = next(v for v in vars(RP).values() if isinstance(v, type) and hasattr(v, "remnant_on_input"))


def rows(*texts):
    return [{"text": t, "total": None, "unknown": True} for t in texts]


class Book(unittest.TestCase):
    def test_reader_amounts_count(self):
        warding = rows("lx Warding Rune of Hollowing", "Ix Warding Rune of Bodyguards", "1X Warding Rune of Equinox")
        self.assertGreaterEqual(RM.reward_rows(warding), RM.UNTITLED_ROWS)
        self.assertGreaterEqual(RM.reward_rows(rows("lx Ward Rune", "lx Mind Rune")), RM.UNTITLED_ROWS)

    def test_priced_rows_count(self):
        priced = [{"text": "Greater Chaos Orb", "total": 0.2}, {"text": "Greater Regal Orb", "total": 0.1}]
        self.assertEqual(RM.reward_rows(priced), 2)

    def test_other_parchment_is_not_a_book(self):
        self.assertLess(RM.reward_rows(rows("Ruweshape Cobbimüou", "Some page text")), RM.UNTITLED_ROWS)


class Clearing(unittest.TestCase):
    def host(self, age):
        h = HOST.__new__(HOST)
        h.rm_win, h.rm_shown_at, h.hidden = ["tag"], time.time() - age, []
        h.on_ui = lambda fn: h.hidden.append(fn)
        return h

    def test_a_key_or_click_after_2_s(self):
        h = self.host(2.5)
        self.assertTrue(h.remnant_on_input(0x41))
        self.assertTrue(h.hidden)

    def test_not_in_the_first_2_s(self):
        h = self.host(0.5)
        self.assertFalse(h.remnant_on_input(0x01))
        self.assertFalse(h.hidden)

    def test_unique_rows_say_varies(self):
        src = open(RP.__file__, encoding="utf-8").read()
        self.assertIn('txt, fg = "varies", MUT', src)


if __name__ == "__main__":
    unittest.main()
