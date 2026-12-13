"""Owner, 9 Dec: "Genesis tree needs to account for the max points you can allot to each section."

The owner's in-game tree at max points, with his Breach Atlas nodes: Currency 15, Amulets 15, Rings 10, Belts 10.
A pick past a section's limit is refused and the window says so in one line; the labels read "Rings · 3 of 10"."""
import os
import sys
import tkinter as tk
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core import genesistree as GT  # noqa: E402


def fill(t, name):
    """Take nodes of one section until the game's limit refuses more. -> (ids, refused node)."""
    sec = next(s for s in GT.sections(t) if s["name"] == name)
    ids, refused = [], None
    for nid in sorted(sec["ids"], key=lambda n: (t.nodes[n]["y"], t.nodes[n]["x"])):
        if nid in ids:
            continue
        new, taken = GT.toggle(ids, nid, t)
        if taken is None:
            refused = refused or nid
            continue
        ids = new
    return ids, refused


class Caps(unittest.TestCase):
    def setUp(self):
        self.t = GT.load((ROOT,))

    def test_the_game_limits(self):
        self.assertEqual(GT.CAPS, {"Currency": 15, "Amulets": 15, "Rings": 10, "Belts": 10})
        caps = {s["name"]: c for s, _n, c in GT.section_counts(self.t, [])}
        self.assertEqual(caps["Rings"], 10)
        self.assertEqual(caps["Currency"], 15)
        self.assertEqual(caps["Breachstones"], 1, "one node: no limit of its own")

    def test_label(self):
        sec = next(s for s in GT.sections(self.t) if s["name"] == "Rings")
        self.assertEqual(GT.section_text(sec, 3, 10), "Rings · 3 of 10")

    def test_a_pick_past_the_limit_is_refused(self):
        for name, cap in GT.CAPS.items():
            ids, refused = fill(self.t, name)
            n = dict((s["name"], k) for s, k, _c in GT.section_counts(self.t, ids))[name]
            self.assertLessEqual(n, cap, name)
            self.assertIsNotNone(refused, name)
            self.assertEqual(GT.toggle(ids, refused, self.t), (ids, None))
            self.assertEqual(GT.full_section(self.t, ids, refused)["name"], name)

    def test_full_section_none_when_there_is_room(self):
        sec = next(s for s in GT.sections(self.t) if s["name"] == "Rings")
        nid = sorted(sec["ids"])[0]
        self.assertIsNone(GT.full_section(self.t, [], nid))

    def test_dropping_is_never_refused(self):
        ids, _r = fill(self.t, "Belts")
        new, taken = GT.toggle(ids, ids[-1], self.t)
        self.assertFalse(taken)


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Window(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, cls.root)
        S.setup_style(cls.root)
        cls.root.geometry("1400x900+0+0")
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_refused_pick_says_why_in_the_window(self):
        from soe2.ui import genesis_window as GW
        t = GT.load((ROOT,))
        ids, refused = fill(t, "Rings")
        box = {"ids": list(ids)}

        def pick(nid):
            box["ids"], taken = GT.toggle(box["ids"], nid, t)
            return None if taken is None else box["ids"]
        w = GW.open_window(self.root, self.root, ids, pick=pick, changed=lambda i: box.update(ids=list(i)))
        self.addCleanup(w.destroy)
        for _ in range(5):
            self.root.update()
        cv = w.gs_canvas
        self.assertEqual(cv.itemcget("gt_msg", "text"), "")
        texts = [cv.itemcget(i, "text") for i in cv.find_all() if cv.type(i) == "text"]
        self.assertIn("Rings · 10 of 10", texts)
        cv.acts[f"gt_{refused}"]()
        self.assertEqual(cv.itemcget("gt_msg", "text"), GW.FULL_TEXT.format(name="Rings", cap=10))
        self.assertEqual(sorted(box["ids"]), sorted(ids), "nothing taken")
        cv.acts[f"gt_{ids[-1]}"]()
        self.assertEqual(cv.itemcget("gt_msg", "text"), "", "the line goes with the next pick that works")


class TopLine(unittest.TestCase):
    def test_counts_against_the_section_limits(self):
        from soe2.core import genesistree as GT
        tree = GT.load()
        if tree is None:
            self.skipTest("no genesis data")
        total = sum(c for _s, _n, c in GT.section_counts(tree, set()))
        self.assertTrue(GT.count_text(tree, set()).endswith(f"0 of {total}"))
        self.assertLess(total, tree.points())


if __name__ == "__main__":
    unittest.main()
