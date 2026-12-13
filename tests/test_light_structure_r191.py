"""r191 owner: "Issues with Frost Pane theme and lacking hierarchy/visual contrast/structure, may be same on other light
themes, check them and fix all." Light themes draw their boxes like the dark ones: a square or round box with the
theme's section strip as its title, and the strip's words readable on it.

    python3.12 -m unittest tests.test_light_structure_r191"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import themes as TH  # noqa: E402

LIGHT = [t for t in TH.ordered() if t.light]


def lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class LightStructure(unittest.TestCase):
    def test_there_are_light_themes(self):
        self.assertGreaterEqual(len(LIGHT), 3, [t.id for t in LIGHT])

    def test_every_box_has_a_section_strip(self):
        for t in LIGHT:
            with self.subTest(theme=t.id):
                k = TH.box_look(t)
                self.assertEqual(k["head"], "strip")
                self.assertIn(k["shape"], ("square", "round"))

    def test_the_strip_stands_apart_from_the_box(self):
        """The strip is darker than the box under it, the way a dark theme's strip is lighter than its box."""
        for t in LIGHT:
            with self.subTest(theme=t.id):
                spec = t.part("bars", "section")
                mid = TH.grad_at(t.grad(spec["fill"]), .5)
                self.assertGreater(lum(t.c("surface_raised")) - lum(mid), .04, mid)

    def test_strip_words_are_readable(self):
        for t in LIGHT:
            with self.subTest(theme=t.id):
                spec = t.part("bars", "section")
                ink = t.c(spec.get("text", "text_strong"))
                for _p, col in t.grad(spec["fill"]):
                    self.assertGreaterEqual(ratio(ink, col), 4.5, (ink, col))


if __name__ == "__main__":
    unittest.main()
