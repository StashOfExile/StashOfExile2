"""3.4.1 owner (r110): the ⠿ grip never overlaps a title, on every overlay window and every style - one rule
(overlaywin.grip_clear): whatever starts under the grip moves GRIP_PAD past it.

    python3.12 -m unittest tests.test_grip_gap_341"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import overlaywin as OW, ovskins  # noqa: E402


def styles():
    base = OW.theme_palette()
    out = {"theme": base, "theme caps": dict(base, caps=True), "theme centered": dict(base, align="center"),
           "theme plate": dict(base, plate=True)}
    for name in ovskins.ORNATE:
        out[name] = ovskins.palette(name)
    return out


class Gap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def check(self, w, what):
        self.root.update()
        c = w.bar
        gb = c.bbox("ov_grip")
        self.assertIsNotNone(gb, what)
        for it in c.find_overlapping(gb[0], gb[1], gb[2] + OW.GRIP_PAD, gb[3]):
            if "ov_grip" in c.gettags(it) or c.type(it) not in ("text", "image", "polygon", "bitmap"):
                continue
            b = c.bbox(it)
            self.assertGreaterEqual(b[0], gb[2] + OW.GRIP_PAD, f"{what}: {c.type(it)} {c.itemcget(it, 'text') if c.type(it) == 'text' else ''}")

    def test_every_style_and_title(self):
        for name, P in styles().items():
            for title in ("Price check", "Notes", "Regex", "Calc"):
                with self.subTest(style=name, title=title):
                    w = OW.OverlayWindow(self.root, title, "⚖", (100, 100, 260, 200), opacity=255, locked=False,
                                         palette=P, lockable=False)
                    self.check(w, f"{name} / {title}")
                    w.configure(width=300)
                    w.geometry("340x200")
                    self.check(w, f"{name} / {title} after a resize")
                    w.destroy()

    def test_plain_title_bar(self):
        w = OW.OverlayWindow(self.root, "Notes", "✎", (100, 100, 260, 200), opacity=255, locked=False,
                             app_colours=True, lockable=False)
        self.check(w, "app colours")
        w.destroy()

    def test_rule_moves_an_item_under_the_grip(self):
        cv = tk.Canvas(self.root, width=200, height=30)
        cv.create_text(3, 15, text=OW.OverlayWindow.GRIP, anchor="w", tags=("ov_grip",))
        t = cv.create_text(4, 15, text="NOTES", anchor="w")
        self.assertEqual(OW.grip_clear(cv), 1)
        self.assertGreaterEqual(cv.bbox(t)[0], cv.bbox("ov_grip")[2] + OW.GRIP_PAD)
        self.assertEqual(OW.grip_clear(cv), 0, "a second run moves nothing")
        cv.destroy()


if __name__ == "__main__":
    unittest.main()
