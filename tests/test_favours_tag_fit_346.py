"""3.4.6 owner, 6 Dec: a Ritual Favours tag stays inside its cell, so it never covers the next cell's tag."""
import unittest

from soe2.favours_page import tag_fit


class Fit(unittest.TestCase):
    def run_fit(self, text, short, room, px=12):
        size = [px]
        got = tag_fit(text, short, room, px, lambda t: len(t) * size[0] * 0.55, lambda n: size.__setitem__(0, n))
        return got, len(got[0]) * got[1] * 0.55

    def test_a_tag_that_fits_is_left_alone(self):
        (text, px), _w = self.run_fit("8.1d", None, 60)
        self.assertEqual((text, px), ("8.1d", 12))

    def test_smaller_type_first(self):
        (text, px), w = self.run_fit("no price", None, 46)
        self.assertEqual(text, "no price")
        self.assertLess(px, 12)
        self.assertLessEqual(w, 46)

    def test_then_the_short_form(self):
        (text, px), w = self.run_fit("? check · up to 8.1d", "? 8.1d", 50)
        self.assertEqual(text, "? 8.1d")
        self.assertLessEqual(w, 50)

    def test_never_below_the_smallest_size(self):
        (text, px), _w = self.run_fit("no price at all here", None, 10)
        self.assertEqual(px, 9)


if __name__ == "__main__":
    unittest.main()
