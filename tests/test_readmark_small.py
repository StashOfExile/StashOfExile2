"""Owner, 19 Dec 2026: the read mark is "supposed to be a tiny transparent box". Alone on the alert card, the Read
Key's row is drawn small; any other alert keeps its size, and a read mark that joins other alerts is a normal row."""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = (0, 0, 2560, 1440)


class ReadMarkSmall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def size(self, title, tag, sub=""):
        from soe2 import alertcard as A
        A.card(self.root).end()
        A.show(self.root, title, sub, mark="👁", secs=2, game=GAME, tag=tag)
        cd = A.card(self.root)
        cd.win.update_idletasks()
        w, h = cd.win.winfo_reqwidth(), cd.win.winfo_reqheight()
        cd.end()
        return w, h

    def test_read_mark_is_small(self):
        rw, rh = self.size("Reading the item", "Read Key")
        aw, ah = self.size("Reading the item", "Map Profit")
        self.assertLess(rw * rh, 0.6 * aw * ah, (rw, rh, aw, ah))
        self.assertLess(rh, 70, "one short line, not a big box")
        self.assertLess(rw, 250, "only as wide as its words")

    def test_read_mark_with_other_alerts_is_a_normal_row(self):
        from soe2 import alertcard as A
        A.card(self.root).end()
        A.show(self.root, "Hiveblood", "", game=GAME, tag="Expedition")
        A.show(self.root, "Reading the item", "", mark="👁", game=GAME, tag="Read Key")
        self.assertEqual(len(A.card(self.root).rows), 2)
        A.card(self.root).end()

    def test_same_small_box_on_windows_and_linux(self):
        from unittest import mock
        got = {}
        for plat in ("win32", "linux"):
            with mock.patch.object(sys, "platform", plat):
                got[plat] = self.size("Reading the item", "Read Key")
        self.assertEqual(got["win32"], got["linux"])

    def test_reading_the_item_stays_one_second(self):
        from unittest import mock
        from soe2 import readmark as RM
        seen = []

        class Page(RM.ReadMarkPage):
            root = self.root
            read_mark = mock.Mock(show=lambda text, rect, secs: seen.append((text, secs)))
        with mock.patch("soe2.alerts_page.game_rect", return_value=GAME), \
                mock.patch("soe2.overlay.game_open", return_value=True):
            Page().ev_read_mark("clipboard", "Ctrl+D", ["Price Checks"])
            Page().ev_read_mark("screen", "Ctrl+Shift+R", ["Ritual"])
        self.assertEqual(seen, [("Reading the item", 1.0), ("Reading the screen", 2.0)])


if __name__ == "__main__":
    unittest.main()
