"""3.4.1 card lab: each layout draws, and a price change edits texts without making or destroying widgets."""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))


def count(w):
    return 1 + sum(count(c) for c in w.winfo_children())


class CardViewTest(unittest.TestCase):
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

    def setUp(self):
        import card_lab

        from soe2.pccard import CardView
        self.lab = card_lab
        self.host = tk.Frame(self.root)
        self.view = CardView(self.host, card_lab.palette())

    def tearDown(self):
        self.host.destroy()

    def draw(self, sample, layout):
        s = self.lab.SAMPLES[sample]
        item = self.lab.item_of(s)
        self.view.show(item, self.lab.listings_of(s, item), layout)
        self.root.update_idletasks()
        return s, item

    def test_every_layout_and_item_draws(self):
        from soe2.pccard import LAYOUTS
        for sample in self.lab.SAMPLES:
            for key, _name in LAYOUTS:
                self.draw(sample, key)
                self.assertEqual(len(self.host.winfo_children()), 1, (sample, key))   # (the old frame is gone)

    def test_price_change_edits_text_in_place(self):
        s, item = self.draw("Waystone", "stats")
        before = count(self.view.frame)
        frame = self.view.frame
        item["price"] = "≈ 9 chaos"
        item["mods"][3]["on"] = True
        self.view.show(item, self.lab.listings_of(s, item), "stats")
        self.assertIs(self.view.frame, frame)
        self.assertEqual(count(self.view.frame), before)
        self.assertEqual(self.view.refs["price"].cget("text"), "≈ 9 chaos")
        self.assertEqual(self.view.refs["searched"].cget("text"), "5 of 6 searched")

    def test_kinds_by_color_and_crafted_has_c(self):
        from soe2.pccard import first_size
        self.draw("Bow", "compact")
        texts = []

        def walk(w):
            for c in w.winfo_children():
                if c.winfo_class() == "Label":
                    texts.append(c.cget("text"))
                walk(c)
        walk(self.view.frame)
        self.assertIn("C", texts)                                   # (the crafted mod's tier slot)
        self.assertIn("412 Total DPS", texts)
        self.assertFalse([t for t in texts if "Fractured ·" in t or "Crafted ·" in t])
        fr, cr = self.view.refs["mods"][4][1], self.view.refs["mods"][5][1]
        self.assertEqual(fr.cget("text"), "+4 to Level of all Projectile Skills")
        self.assertEqual(cr.cget("text"), "+86 to Accuracy Rating")
        self.assertEqual(first_size(self.root)[1], max(260, int(self.root.winfo_screenheight() * 0.8)))

    def test_layout_change_rebuilds(self):
        self.draw("Boots", "stats")
        frame = self.view.frame
        self.draw("Boots", "game")
        self.assertIsNot(self.view.frame, frame)

    def test_resize_waits_until_it_stops(self):
        self.draw("Gloves", "compact")
        got = []
        for w in (360, 380, 420):
            self.view.resized(w, got.append)
        self.assertEqual(got, [])                       # (nothing reflows while the size keeps changing)
        self.view.settle()
        self.assertEqual(got, [420])
        self.view.resized(422, got.append)
        self.view.settle()
        self.assertEqual(got, [420])                    # (a 2 px change: no rewrap)

if __name__ == "__main__":
    unittest.main()


class ResizeCoalesceTest(unittest.TestCase):
    """3.4.1: a fast resize drag applies only the newest size, once Tk is idle."""

    def test_only_the_last_size_is_applied(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        root.withdraw()
        try:
            from soe2.overlaywin import OverlayWindow
            w = OverlayWindow(root, "Test", "⚖", (100, 100, 400, 300), min_size=(100, 100))
            w.show()
            root.update()
            w._size.update(x0=500, y0=400, g=(100, 100, 400, 300), sd="se")
            calls = []
            real = w.geometry
            w.geometry = lambda g=None: calls.append(g) if g else real()
            for dx in (10, 20, 30):
                w._resize(type("E", (), {"x_root": 500 + dx, "y_root": 400 + dx})())
            self.assertEqual(calls, [])
            root.update()
            self.assertEqual(calls, ["430x330+100+100"])
        finally:
            root.destroy()
