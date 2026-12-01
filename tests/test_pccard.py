"""3.4.1 card lab: each layout draws, and a refill changes texts without making or destroying widgets."""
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

    def test_refill_changes_text_in_place(self):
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

    def test_layout_change_rebuilds(self):
        self.draw("Boots", "stats")
        frame = self.view.frame
        self.draw("Boots", "game")
        self.assertIsNot(self.view.frame, frame)

    def test_small_resizes_are_ignored(self):
        self.draw("Gloves", "compact")
        self.view.resized(400)
        self.view._rewrap()
        self.view.resized(404)
        self.assertIsNone(self.view._wrap_job)


if __name__ == "__main__":
    unittest.main()
