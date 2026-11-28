"""r74: the number pad types into the Calculator, even when the key carries no character."""
import tkinter as tk
import unittest

from soe2.calc import CalcOverlay


class Fake(CalcOverlay):
    def __init__(self, root):
        self.calc_entry = tk.Entry(root)
        self.calc_win = None

    def calc_keyboard(self):
        pass


class E:
    def __init__(self, keysym, widget):
        self.keysym, self.widget = keysym, widget


class Keypad(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")

    def tearDown(self):
        self.root.destroy()

    def test_keys(self):
        f = Fake(self.root)
        for k in ("KP_1", "KP_2", "KP_Add", "KP_End", "KP_Decimal", "KP_5"):
            self.assertEqual(f.calc_keypad(E(k, f.calc_entry)), "break")
        self.assertEqual(f.calc_entry.get(), "12+1.5")

    def test_other_keys_pass(self):
        f = Fake(self.root)
        self.assertIsNone(f.calc_keypad(E("a", f.calc_entry)))


if __name__ == "__main__":
    unittest.main()


class AlertClear(unittest.TestCase):
    def test_below(self):
        from soe2.alertcard import below
        self.assertEqual(below((100, 50, 400, 80), 150, 60, 420), 138)      # overlaps: under it
        self.assertEqual(below((100, 50, 400, 80), 900, 60, 420), 60)       # beside it: stays
        self.assertEqual(below(None, 150, 60, 420), 60)


class BossColors(unittest.TestCase):
    def test_spans(self):
        from soe2.alertcard import spans, ELEMENT_COL
        got = spans("Fire 40% · cold 20%")
        self.assertEqual([t for t, _c in got], ["Fire", " 40% · ", "cold", " 20%"])
        self.assertEqual(got[0][1], ELEMENT_COL["Fire"])
        self.assertIsNone(got[1][1])


class SellerGroups(unittest.TestCase):
    def test_groups(self):
        from soe2.listingcard import seller_groups, SELLER_COLS
        g = seller_groups([{"seller": "a"}, {"seller": "b"}, {"seller": "a"}, {"seller": "c"}, {"seller": "c"}, {}])
        self.assertEqual(g, {"a": SELLER_COLS[0], "c": SELLER_COLS[1]})


class BuildTag(unittest.TestCase):
    def test_tag(self):
        import os, tempfile
        from unittest import mock
        from soe2 import buildtag
        d = tempfile.mkdtemp()
        with mock.patch.object(buildtag, "RESOURCE_DIR", d):
            self.assertEqual(buildtag.tag(), "")                       # releases and source: nothing shows
            with open(os.path.join(d, buildtag.FILE), "w") as f:
                f.write("r75 \n Nov 28 01:12\r\n")
            self.assertEqual(buildtag.tag(), "r75 Nov 28 01:12")
            self.assertEqual(buildtag.round_of(buildtag.tag()), "r75")
