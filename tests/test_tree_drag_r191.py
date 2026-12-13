"""r191 owner notes on the Atlas Tree and the Genesis Tree:

  * the Genesis Tree's five sections each show "x of limit" and never take past their limit; they're drawn apart
  * the trees keep the game's shape: width over height matches the game data, never squished
  * press and drag: the press takes or drops a node like a click, the drag does the same along the way; one restyle
    for a burst of nodes, nothing drawn again

    python3.12 -m unittest tests.test_tree_drag_r191"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core import atlastrees as AT          # noqa: E402
from soe2.core import genesistree as GT         # noqa: E402


class Sections(unittest.TestCase):
    def test_five_sections_in_order(self):
        t = GT.load((ROOT,))
        secs = GT.sections(t)
        self.assertEqual([s["name"] for s in secs], list(GT.SECTION_ORDER))
        self.assertEqual(sum(len(s["ids"]) for s in secs), t.points())
        self.assertEqual(GT.section_text(*GT.section_counts(t, [])[3]), "Rings · 0 of 10")     # owner, 9 Dec: the game's limit

    def test_a_limit_stops_a_take(self):
        t = GT.load((ROOT,))
        rings = next(s for s in GT.sections(t) if s["name"] == "Rings")
        far = max(rings["ids"], key=lambda n: len(__import__("soe2.core.treepath", fromlist=["x"])._path(
            t, [rings["start"]], n) or ()))
        with mock.patch.dict(GT.CAPS, {"Rings": 2}):
            ids, taken = GT.toggle([], far, t)
            self.assertIsNone(taken, "a path past the limit is not taken")
            self.assertEqual(ids, [])
            near = next(n for n in rings["ids"] if rings["start"] in t.nodes[n]["connections"]
                        or n in t.nodes[rings["start"]]["connections"])
            ids, taken = GT.toggle([], near, t)
            self.assertTrue(taken)
            self.assertEqual(GT.section_text(*next(c for c in GT.section_counts(t, ids) if c[0]["name"] == "Rings")),
                             "Rings · 1 of 2")

    def test_spread_moves_sections_apart_and_keeps_shapes(self):
        t = GT.load((ROOT,))
        s = GT.spread(t)
        self.assertEqual(set(s.nodes), set(t.nodes))
        self.assertIsNot(s.nodes, t.nodes)
        for sec in GT.sections(t):
            ids = sorted(sec["ids"] | {sec["start"]})
            a, b = ids[0], ids[-1]
            d0 = (t.nodes[a]["x"] - t.nodes[b]["x"], t.nodes[a]["y"] - t.nodes[b]["y"])
            d1 = (s.nodes[a]["x"] - s.nodes[b]["x"], s.nodes[a]["y"] - s.nodes[b]["y"])
            self.assertAlmostEqual(d0[0], d1[0], 3)
            self.assertAlmostEqual(d0[1], d1[1], 3)

        def gap(tree):
            c = {x["name"]: x for x in GT.sections(tree)}
            return abs(c["Currency"]["cx"] - c["Amulets"]["cx"]) + abs(c["Currency"]["cy"] - c["Amulets"]["cy"])
        self.assertGreater(gap(s), gap(t))
        self.assertEqual(t.nodes[t.root]["x"], GT.load((ROOT,)).nodes[t.root]["x"], "the loaded tree is untouched")


class Shape(unittest.TestCase):
    def test_fit_keeps_the_game_aspect(self):
        from soe2.ui import atlastree as AV
        for key in AT.TREES:
            t = AT.load(key, (ROOT,))
            k, _ox, _oy, h = AV.fit(t, 0, 1400)
            bx0, by0, bx1, by1 = t.bounds()
            pad = AV.NOTABLE_R + 4
            w_px, h_px = (bx1 - bx0) * k, h - 2 * pad
            self.assertAlmostEqual(w_px / h_px, (bx1 - bx0) / (by1 - by0), 3, key)


class Drag(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2 import style as S
        from soe2 import themes as TH
        S.apply_look(TH.DEFAULT, cls.root)
        cls.root.geometry("1400x900+0+0")
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def center(self, cv, tag):
        b = cv.bbox(cv.find_withtag(tag)[0])
        return int((b[0] + b[2]) / 2 - cv.canvasx(0)), int((b[1] + b[3]) / 2 - cv.canvasy(0))

    def drag(self, cv, tags):
        x, y = self.center(cv, tags[0])
        cv.event_generate("<Motion>", x=x, y=y, warp=False)
        cv._fire(cv.acts, type("E", (), {"x": x, "y": y})())
        for t in tags[1:]:
            x, y = self.center(cv, t)
            cv.event_generate("<B1-Motion>", x=x, y=y, state=0x100)
        cv.event_generate("<ButtonRelease-1>", x=x, y=y)
        self.root.update()

    def test_genesis_drag_takes_then_drops(self):
        from soe2.ui import genesis_window as GW
        t = GT.load((ROOT,))
        box = {"ids": []}

        def pick(nid):
            box["ids"], taken = GT.toggle(box["ids"], nid, t)
            return None if taken is None else box["ids"]
        w = GW.open_window(self.root, self.root, [], pick=pick)
        self.addCleanup(w.destroy)
        import time
        for _ in range(3):                             # the window's first size settles: one redraw, then none
            self.root.update()
            time.sleep(.1)
        self.root.update()
        cv = w.gs_canvas
        path = ["57610", "9827", "41571"]
        before = {n: cv.find_withtag(f"gt_{n}")[0] for n in path}
        self.drag(cv, [f"gt_{n}" for n in path])
        self.assertTrue(set(path) <= set(box["ids"]), box["ids"])
        self.assertEqual({n: cv.find_withtag(f"gt_{n}")[0] for n in path}, before, "restyled, never drawn again")
        self.drag(cv, ["gt_41571", "gt_9827"])
        self.assertNotIn("41571", box["ids"])
        self.assertNotIn("9827", box["ids"])
        self.assertIn("57610", box["ids"], "a press on a taken node drops; the drag drops only what it passes")
        self.assertTrue(cv.itemcget("gt_sec_0", "text").startswith("Currency"))

    def test_atlas_drag_one_restyle_for_a_burst(self):
        from soe2.stratview import StratCanvas
        from soe2.ui import atlastree as AV
        import tkinter as tk
        top = tk.Toplevel(self.root)
        self.addCleanup(top.destroy)
        saved = {}

        def pick(key, nid):
            nonlocal saved
            saved, taken = AT.toggle(saved, key, nid, AT.load(key, (ROOT,)))
            return None if taken is None else saved.get(key, [])
        cv = StratCanvas(top, self.root, lambda c: AV.tree_panel(c, 10, 900, 10, ["abyss"], {}, "abyss", None,
                                                                pick=pick, tag="nwt"))
        cv.pack(fill="both", expand=True)
        top.geometry("920x700")
        for _ in range(5):
            self.root.update()
        cv.redraw()
        self.root.update()
        tree = AT.load("abyss", (ROOT,))
        start = tree.root
        a = sorted(tree.nodes[start]["connections"])[0]
        b = next(n for n in sorted(tree.nodes[a]["connections"]) if n != start)
        calls = []
        real = AV.restyle_changed
        with mock.patch.object(AV, "restyle_changed", side_effect=lambda *x: (calls.append(1), real(*x))):
            self.drag(cv, [f"nwt_abyss_{a}", f"nwt_abyss_{b}"])
        self.assertEqual(set(saved["abyss"]), {a, b})
        self.assertEqual(len(calls), 2, "the press, then one restyle for the drag")


if __name__ == "__main__":
    unittest.main()
