"""A95, Worm, 19 Dec 2026: Compare marks every line the newer patch added, removed or changed, for every item.
pm-1215-121: one legend on top says + added, − removed, ~ changed; each line keeps its symbol and color.
Added: the new line green with + added. Removed: the old line red and struck with - removed. Changed: the old
numbers that moved struck, the new ones on a filled box, with ~ changed. Radiant Grief, 0.5.5.10 vs 1.0, is the
owner's example; the general test runs every line kind on an item made up for it."""
import os
import sys
import tkinter as tk
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.cardlist import CardList  # noqa: E402
from soe2.core import patchdiff  # noqa: E402

OLD = ["(80-100)% increased Evasion Rating", "+(15-25)% to Fire Resistance", "30% increased Light Radius",
       "Enemies in your Presence are Ignited as though dealt 200 Base Fire Damage"]
NEW = ["Grants Skill: Level 5 Radiance", "(80-100)% increased Evasion Rating", "+(30-50) to maximum Life",
       "+(25-35)% to Fire Resistance", "30% increased Light Radius",
       "Increases and Reductions to Light Radius also apply to Ignite Magnitude"]


def texts(ops):
    return [op for op in ops if op[0] == "text"]


class Marks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()
        cls.cl = CardList(cls.root, bg="#000000")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def draw(self, old, new, width):
        ops = []
        pv = {"heads": ("A", "B"), "rows": patchdiff.view_rows(old, new, a_newer=False)}
        self.cl._compare(ops, pv, 0, width, 0)
        return ops

    def check(self, ops, changed=1):
        words = [op[3] for op in texts(ops)]
        self.assertEqual(words[:3], ["+ added", "− removed", "~ changed"], "the legend comes first")
        self.assertEqual(words.count("+ added") + words.count("− removed") + words.count("~ changed"), 3, "once")
        self.assertEqual(words.count("+"), 3, "a symbol beside each added line")
        self.assertEqual(words.count("−"), 1)
        self.assertEqual(words.count("~"), changed, "narrow: on both of its lines")
        green = " ".join(op[3] for op in texts(ops) if op[5] == "green" and op[3] not in ("+ added", "+"))
        for line in ("Grants Skill: Level 5 Radiance", "+(30-50) to maximum Life", "Ignite Magnitude"):
            for w in line.split():
                self.assertIn(w, green, f"{line}: shown green")
        struck = [op for op in texts(ops) if op[4].actual("overstrike")]
        self.assertTrue({"Enemies", "200", "Damage"} <= {op[3] for op in struck}, "the removed line is struck")
        self.assertTrue(all(op[5] == "red" for op in struck if op[3] in ("Enemies", "200")))
        self.assertIn("+(15-25)%", [op[3] for op in struck], "the old number that moved is struck")
        boxes = [op for op in ops if op[0] == "box" and op[5] == "accent"]
        self.assertEqual(len(boxes), 1, "one moved number: one box")
        on_box = [op for op in texts(ops) if op[5] == "bg"]
        self.assertEqual([op[3] for op in on_box], ["+(25-35)%"])
        same = [op for op in texts(ops) if op[3] == "Evasion"]
        self.assertTrue(same and all(op[5] == "text" and not op[4].actual("overstrike") for op in same),
                        "a line that stayed has no mark")

    def test_radiant_grief_side_by_side(self):
        self.check(self.draw(OLD, NEW, 1000))

    def test_radiant_grief_narrow(self):
        self.check(self.draw(OLD, NEW, 420), changed=2)

    def test_panels_strips_and_bands(self):
        """A97, Worm: "Option A for sure, way better": each patch in its own panel with a name strip, rows lined up,
        a band behind each added, removed or changed line, the symbol between the panels."""
        ops = self.draw(OLD, NEW, 1000)
        self.assertNotIn(None, ops)
        frames = [op for op in ops if op[0] == "frame"]
        self.assertEqual(len(frames), 2, "two panels")
        self.assertEqual(frames[0][2], frames[1][2], "side by side, same top")
        self.assertEqual(frames[0][4], frames[1][4], "same bottom: rows lined up")
        self.assertLess(frames[0][3], frames[1][1], "a gap between them")
        strips = [op for op in ops if op[0] == "box" and op[5] == "strip"]
        self.assertEqual(len(strips), 2)
        bands = {op[5] for op in ops if op[0] == "box"}
        self.assertTrue({"green_band", "red_band", "accent_band"} <= bands)
        plus = [op for op in texts(ops) if op[3] == "+"]
        self.assertTrue(all(frames[0][3] < op[1] < frames[1][1] for op in plus), "symbols in the gap")
        narrow = self.draw(OLD, NEW, 420)
        nf = [op for op in narrow if op[0] == "frame"]
        self.assertEqual(len(nf), 2)
        self.assertLess(nf[0][4], nf[1][2], "narrow: stacked")

    def test_no_change_no_legend(self):
        words = [op[3] for op in texts(self.draw(["same"], ["same"], 900))]
        self.assertNotIn("+ added", words)

    def test_any_item(self):
        ops = self.draw(["Adds 5 to 10 Fire Damage", "gone line", "kept"], ["Adds 5 to 12 Fire Damage", "kept", "fresh"], 900)
        self.assertEqual([op[3] for op in texts(ops) if op[5] == "bg"], ["12"], "only the number that moved")
        self.assertIn("gone", [op[3] for op in texts(ops) if op[4].actual("overstrike") and op[5] == "red"])
        self.assertIn("fresh", [op[3] for op in texts(ops) if op[5] == "green"])


if __name__ == "__main__":
    unittest.main()
