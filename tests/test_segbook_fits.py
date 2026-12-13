"""Settings' tab row fits a narrow page: in the Drawer the last tabs, Advanced and About, were cut off the right
edge. SegBook narrows the space around each tab name to fit, keeps the same buttons, and gives the space back when
the page is wide again.

    python3.12 -m unittest tests.test_segbook_fits          or tests/runall.sh"""
import os
import sys
import tempfile
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-segfit-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import style as S                                # noqa: E402

TITLES = ("General", "Features", "Appearance", "Keybinds", "Price checking", "Privacy & community", "Advanced", "About")


class SegBookFits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2 import themes as TH
        S.apply_look(TH.DEFAULT, cls.root)
        S.setup_style(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def _book(self, width):
        win = tk.Toplevel(self.root)
        win.geometry(f"{width}x200+0+0")
        book = S.SegBook(win)
        book.pack(fill="both", expand=True)
        for t in TITLES:
            book.add(tk.Frame(book), text=t)
        win.update()
        return win, book

    def test_narrow_page_shows_every_tab(self):
        win, book = self._book(760)
        try:
            self.assertLessEqual(book.bar.winfo_reqwidth(), book.top.winfo_width())
            for t in TITLES:
                lab = book.bar.btns[t][0]
                self.assertTrue(lab.winfo_ismapped(), t)
                self.assertGreaterEqual(lab.winfo_width(), lab.winfo_reqwidth(), t)
        finally:
            win.destroy()

    def test_a_wider_font_steps_the_names_down_a_size(self):
        """r205 CI: DejaVu on Linux overflowed at the narrowest space; a narrower page shows the same overflow here."""
        import tkinter.font as tkfont
        win, book = self._book(640)
        try:
            size = abs(tkfont.Font(font=book.bar.btns[TITLES[0]][0].cget("font")).actual("size"))
            self.assertLess(size, book.bar.size)
            self.assertGreaterEqual(size, book.FIT_MIN_SIZE)
            if size > book.FIT_MIN_SIZE:                # (at the smallest size a font can still be too wide)
                self.assertLessEqual(book.bar.winfo_reqwidth(), book.top.winfo_width())
            win.geometry("1400x200")
            win.update()
            size = abs(tkfont.Font(font=book.bar.btns[TITLES[0]][0].cget("font")).actual("size"))
            self.assertEqual(size, book.bar.size, "a wide page gives the size back")
        finally:
            win.destroy()

    def test_wide_page_keeps_the_full_space_and_the_same_buttons(self):
        win, book = self._book(760)
        try:
            labs = [lab for lab, _l in book.bar.btns.values()]
            narrow = int(labs[0].cget("padx"))
            win.geometry("1400x200")
            win.update()
            self.assertEqual(labs, [lab for lab, _l in book.bar.btns.values()], "the same buttons, not rebuilt")
            self.assertTrue(all(w.winfo_exists() for w in labs))
            self.assertEqual(int(labs[0].cget("padx")), 16)
            self.assertLess(narrow, 16)
        finally:
            win.destroy()


if __name__ == "__main__":
    unittest.main()
