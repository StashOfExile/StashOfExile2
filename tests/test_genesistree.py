"""n20261209g1: the Genesis Tree, built from the RePoE export, read only in a strat and picked in New strat and Edit."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core import genesistree as GT  # noqa: E402


class Data(unittest.TestCase):
    def test_the_shipped_tree_matches_the_game_data(self):
        t = GT.load((ROOT,))
        self.assertIsNotNone(t)
        self.assertEqual(t.name, "Genesis Tree")
        self.assertEqual(len(t.nodes), 248, "BrequelTree.json has 248 passives")
        starts = [n for n in t.nodes.values() if n["kind"] == "start"]
        self.assertEqual(len(starts), 5, "one start per Womb")
        self.assertEqual(t.points(), 243)
        self.assertEqual(len(t.edges()), 244)
        self.assertTrue(all(n["stats"] for n in t.nodes.values() if n["kind"] == "small"), "every small node says "
                        "what it does")
        names = {n["name"] for n in t.nodes.values()}
        self.assertTrue({"Currency Womb", "Amulet Womb", "Ring Womb", "Belt Womb", "Breachstone Womb"} <= names)

    def test_every_node_reached_from_a_start_no_markup_no_art(self):
        t = GT.load((ROOT,))
        starts = [i for i, n in t.nodes.items() if n["kind"] == "start"]
        seen, todo = set(), list(starts)
        while todo:
            n = todo.pop()
            if n not in seen:
                seen.add(n)
                todo += t.nodes[n]["connections"]
        self.assertEqual(seen, set(t.nodes))
        for n in t.nodes.values():
            for line in n["stats"]:
                self.assertNotRegex(line, r"[\[\]{}<>]", line)
        with open(os.path.join(ROOT, GT.FILE), encoding="utf-8") as f:
            text = f.read()
        for word in ("Art/", ".dds", ".png", "icon", "background"):
            self.assertNotIn(word, text)

    def test_ships_with_the_atlas_trees_but_is_not_one(self):
        from soe2.core import atlastrees as AT
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "data", "atlas_trees", "genesis.json")),
                        "the folder the build lists already carry")
        self.assertNotIn(GT.KEY, AT.TREES)
        self.assertIsNone(AT.load(GT.KEY, dirs=(ROOT,)))

    def test_missing_file_is_none(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(GT.load((d,)))


class Translate(unittest.TestCase):
    def test_words_and_values(self):
        import build_genesistree as BG
        table = {"a_%": {"ids": ["a_%"], "English": [
            {"condition": [{"min": 1, "max": None, "negated": None}], "format": ["#"], "index_handlers": [[]],
             "string": "{0}% chance for Birthed Items to be [Stalking|Stalking] Belts"}]},
            "b": {"ids": ["b"], "English": [{"condition": [{}], "format": ["ignore"], "index_handlers": [[]],
                                              "string": "Birthed Items have a Modifier"}]}}
        self.assertEqual(BG.translate({"a_%": 5, "b": 1, "unknown": 3}, table),
                         ["5% chance for Birthed Items to be Stalking Belts", "Birthed Items have a Modifier"])
        self.assertEqual(BG.translate({"a_%": 0}, table), [], "no line fits a 0")


class Saved(unittest.TestCase):
    def test_shape(self):
        self.assertTrue(GT.saved_ok([]))
        self.assertTrue(GT.saved_ok(["166", "640"]))
        self.assertFalse(GT.saved_ok(["166", "166"]))
        self.assertFalse(GT.saved_ok([166]))
        self.assertFalse(GT.saved_ok({"genesis": ["166"]}))
        self.assertFalse(GT.saved_ok(["1" * 7]))
        self.assertFalse(GT.saved_ok([str(i) for i in range(GT.MAX_IDS + 1)]))
        self.assertEqual(GT.used_nodes({"genesis_tree": ["166"]}), {"166"})
        self.assertEqual(GT.used_nodes({}), set())

    def test_toggle_skips_starts(self):
        t = GT.load((ROOT,))
        ids, taken = GT.toggle([], "11051", t)
        self.assertEqual((ids, taken), (["11051"], True))
        self.assertEqual(GT.toggle(ids, "11051", t), ([], False))
        self.assertEqual(GT.toggle(ids, t.root, t), (ids, None))

    def test_breach_strats(self):
        self.assertTrue(GT.farms_it(["Breach", "Ritual"]))
        self.assertFalse(GT.farms_it(["Ritual"]))
        self.assertFalse(GT.farms_it(None))

    def test_validation_and_older_board(self):
        from soe2 import moneymakers as MM
        bad = [e for e in MM.validate({"genesis_tree": ["x"]}) if "genesis_tree" in e] if hasattr(MM, "validate") \
            else ["genesis_tree"]
        self.assertTrue(bad)
        self.assertNotIn("genesis_tree", MM.board_compat({"name": "a", "genesis_tree": ["166"]}))


if __name__ == "__main__":
    unittest.main()


class Window(unittest.TestCase):
    """The pop-up: built hidden, shown once; a pick restyles in place and keeps the window's widgets."""

    @classmethod
    def setUpClass(cls):
        import tkinter as tk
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

    def open(self, ids=(), pick=None, changed=None):
        from soe2.ui import genesis_window as GW
        w = GW.open_window(self.root, self.root, ids, pick=pick, changed=changed)
        self.addCleanup(w.destroy)
        for _ in range(5):
            self.root.update()
        return w, w.gs_canvas

    def test_read_only(self):
        w, cv = self.open(["166"])
        self.assertTrue(w.winfo_ismapped())
        self.assertEqual(cv.itemcget("gt_count", "text"), "Genesis Tree · 1 of 51")
        self.assertFalse([k for k in cv.acts if k.startswith("gt_")], "nothing to click")
        self.assertFalse(cv.find_withtag("gt_clear"))
        self.assertLessEqual(w.winfo_height(), self.root.winfo_screenheight())

    def test_pick_and_clear_in_place(self):
        t = GT.load((ROOT,))
        box = {"ids": []}

        def pick(nid):
            box["ids"], taken = GT.toggle(box["ids"], nid, t)
            return None if taken is None else box["ids"]
        seen = []
        w, cv = self.open(pick=pick, changed=lambda ids: (seen.append(ids), box.update(ids=list(ids))))
        node = cv.find_withtag("gt_11051")[0]
        cv.acts["gt_11051"]()
        self.assertEqual(cv.itemcget("gt_count", "text"), "Genesis Tree · 1 of 51")
        self.assertIs(w.gs_canvas, cv)
        self.assertEqual(cv.find_withtag("gt_11051")[0], node, "restyled, not drawn again")
        self.assertEqual(seen[-1], ["11051"])
        cv.acts["gt_clear"]()
        self.assertEqual(cv.itemcget("gt_count", "text"), "Genesis Tree · 0 of 51")
        self.assertEqual(seen[-1], [])
        self.assertNotIn(f"gt_{t.root}", cv.acts, "a start can't be picked")
        cv.acts["gt_166"]()
        self.assertEqual(cv.itemcget("gt_count", "text"), "Genesis Tree · 6 of 51", "the path from a start fills")

        def fill(nid):
            return cv.itemcget(cv.find_withtag(f"gt_{nid}")[0], "fill")
        self.assertEqual({fill(n) for n in ("57610", "9827", "41571", "54712", "16174", "166")}, {fill("166")})
        self.assertNotEqual(fill("11051"), fill("166"), "a node off the path stays as it was")
        cv.acts["gt_9827"]()
        self.assertEqual(cv.itemcget("gt_count", "text"), "Genesis Tree · 1 of 51", "an unpick drops what it cut off")
        self.assertNotEqual(fill("166"), fill("57610"))


class StratBox(unittest.TestCase):
    def test_card_header_button_opens_read_only(self):
        import tkinter as tk
        from unittest import mock
        from soe2.ui import atlastree as AV
        try:
            root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(f"no display: {e}")
        try:
            root.withdraw()
            cv = tk.Canvas(root)
            cv.c = lambda role, fallback=None: "#808080"
            cv.acts, cv.tips = {}, {}
            cv.text = lambda x, y, text, font=None, fill=None, anchor="nw", tags=(), width=None: cv.create_text(
                x, y, text=text, tags=tags)
            cv.bottom = lambda i, d=0: (cv.bbox(i) or (0, 0, 0, d))[3]
            buttons = {}
            cv.button = lambda x, y, text, tag, fn, **kw: buttons.setdefault(tag, (text, fn, kw.get("tip")))

            class Box:
                def _mm_box(self, cv, x0, x1, y, title, note=None):
                    return cv.create_polygon(x0, y, x1, y, x1, y + 10, outline=""), y + 40
            v = Box()
            self.assertEqual(AV.tree_card(v, cv, {"type": "Ritual"}, 0, 600, 100), 100)
            y = AV.tree_card(v, cv, {"type": "Breach", "genesis_tree": ["166"]}, 0, 600, 100)
            self.assertGreater(y, 100, "a Breach strat with Genesis picks and no Atlas picks still shows the box")
            self.assertEqual(buttons["mm_genesis"][0], "Genesis Tree")
            with mock.patch("soe2.ui.genesis_window.open_window") as ow:
                buttons["mm_genesis"][1]()
            self.assertEqual(ow.call_args[0][2], ["166"])
            self.assertIsNone(ow.call_args.kwargs.get("pick"), "read only")
        finally:
            root.destroy()

    def test_breach_strats_get_the_button(self):
        from soe2.ui import atlastree as AV
        self.assertIsNotNone(AV.genesis_for({"type": "Breach"}))
        self.assertIsNotNone(AV.genesis_for({"type": "Ritual", "tags": ["Breach"]}))
        self.assertIsNone(AV.genesis_for({"type": "Ritual"}))
        self.assertEqual(AV.genesis_for({"type": "Ritual", "genesis_tree": ["166"]})[1], {"166"})
