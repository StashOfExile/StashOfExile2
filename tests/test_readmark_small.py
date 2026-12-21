"""Owner, 19 Dec 2026: the read mark is "supposed to be a tiny transparent box". Alone on the alert card, the Read
Key's row is drawn small on Linux; any other alert keeps its size, and a read mark that joins other alerts is a normal
row. Owner, r211: on Windows the small box was too small, so Windows draws it at the normal alert size."""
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

    def test_read_mark_is_small_on_linux(self):
        from unittest import mock
        with mock.patch.object(sys, "platform", "linux"):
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

    def test_windows_keeps_the_normal_alert_size(self):
        """Owner, r211: the small box was too small on Windows; there it is the size every other alert is."""
        from unittest import mock
        with mock.patch.object(sys, "platform", "win32"):
            win = self.size("Reading the item", "Read Key")
            normal = self.size("Reading the item", "Map Profit")
        with mock.patch.object(sys, "platform", "linux"):
            small = self.size("Reading the item", "Read Key")
        self.assertEqual(win, normal)
        self.assertLess(small[0] * small[1], win[0] * win[1])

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
