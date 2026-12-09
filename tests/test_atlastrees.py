"""Farming Strategies: the six mechanic Atlas trees. The data files load, every link points to a real node, the point
counts match the game, a strat's saved nodes are checked, and the view draws every node with plain shapes.

    python3.12 -m unittest tests.test_atlastrees"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2.core import atlastrees as AT  # noqa: E402  the path is set first

# Points each tree takes, as the game's counter shows them: the owner's screenshots of 9 Dec 2026.
POINTS = {"ritual": 36, "delirium": 31, "breach": 32, "abyss": 35, "expedition": 24, "temple": 36}


def tree(key):
    return AT.load(key, dirs=(ROOT,))


class Data(unittest.TestCase):
    def test_every_tree_loads(self):
        for key in AT.TREES:
            t = tree(key)
            self.assertIsNotNone(t, key)
            self.assertEqual(t.key, key)
            self.assertEqual(t.nodes[t.root]["kind"], "start")

    def test_points_match_the_game(self):
        for key, n in POINTS.items():
            self.assertEqual(tree(key).points(), n, key)

    def test_every_link_points_to_a_real_node(self):
        for key in AT.TREES:
            t = tree(key)
            for nid, n in t.nodes.items():
                for c in n["connections"]:
                    self.assertIn(c, t.nodes, f"{key} {nid} -> {c}")
                    self.assertIn(nid, t.nodes[c]["connections"], f"{key} {c} doesn't link back to {nid}")
                for c in n["arcs"]:
                    self.assertIn(c, n["connections"], f"{key} {nid} curve to {c}")

    def test_every_node_is_reached_from_the_start(self):
        for key in AT.TREES:
            t = tree(key)
            seen, todo = set(), [t.root]
            while todo:
                n = todo.pop()
                if n not in seen:
                    seen.add(n)
                    todo += t.nodes[n]["connections"]
            self.assertEqual(seen, set(t.nodes), key)

    def test_nodes_have_names_and_no_markup(self):
        for key in AT.TREES:
            for n in tree(key).nodes.values():
                if n["kind"] == "start":
                    continue
                self.assertTrue(n["name"], n["id"])
                for line in n["stats"]:
                    self.assertNotRegex(line, r"[\[\]{}<>]", line)

    def test_no_art_paths_in_the_files(self):
        for key in AT.TREES:
            with open(os.path.join(ROOT, AT.FOLDER, f"{key}.json"), encoding="utf-8") as f:
                text = f.read()
            for word in ("Art/", ".dds", ".png", "icon", "background"):
                self.assertNotIn(word, text, f"{key}: {word}")


class Loader(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="soe2-at-")
        os.makedirs(os.path.join(self.dir, AT.FOLDER))
        AT._CACHE.clear()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        AT._CACHE.clear()

    def write(self, key, text):
        with open(os.path.join(self.dir, AT.FOLDER, f"{key}.json"), "w", encoding="utf-8") as f:
            f.write(text)

    def test_missing_file_is_no_tree(self):
        self.assertIsNone(AT.load("ritual", dirs=(self.dir,)))

    def test_broken_file_is_no_tree(self):
        self.write("ritual", "{not json")
        self.assertIsNone(AT.load("ritual", dirs=(self.dir,)))
        self.write("delirium", json.dumps({"format": 1, "key": "delirium", "root": "9", "nodes": []}))
        self.assertIsNone(AT.load("delirium", dirs=(self.dir,)))

    def test_unknown_key_and_other_format(self):
        self.assertIsNone(AT.load("essence", dirs=(ROOT,)))
        doc = {"format": 99, "key": "ritual", "root": "1",
               "nodes": [{"id": "1", "kind": "start", "x": 0, "y": 0}]}
        self.write("ritual", json.dumps(doc))
        self.assertIsNone(AT.load("ritual", dirs=(self.dir,)))


class Strats(unittest.TestCase):
    def test_saved_nodes(self):
        s = {"atlas_trees": {"ritual": ["5933", "7074"]}}
        self.assertEqual(AT.used_nodes(s, "ritual"), {"5933", "7074"})
        self.assertEqual(AT.used_nodes(s, "breach"), set())
        self.assertEqual(AT.used_nodes({}, "ritual"), set())

    def test_saved_ok(self):
        self.assertTrue(AT.saved_ok({"ritual": ["5933"], "temple": []}))
        for bad in ([], {"essence": []}, {"ritual": "5933"}, {"ritual": [5933]}, {"ritual": ["x"]},
                    {"ritual": ["1"] * 61}):
            self.assertFalse(AT.saved_ok(bad), bad)

    def test_tree_keys(self):
        self.assertEqual(AT.tree_keys({}, ["Ritual", "Breach"]), ["ritual", "breach"])
        self.assertEqual(AT.tree_keys({}, ["Temple"]), ["temple"])
        self.assertEqual(AT.tree_keys({"atlas_trees": {"abyss": []}}, ["Ritual"]), ["abyss", "ritual"])
        self.assertEqual(AT.tree_keys({}, ["Overseer", "Essence"]), [])

    def test_strat_format_takes_the_field(self):
        from soe2 import moneymakers as MM
        base = {"id": "x", "name": "X", "author": "a", "updated": "2026-12-09", "patch": "0.4",
                "category": "Mapping", "type": "Ritual", "summary": "s", "thoughts_per_click": 2,
                "clicks_per_hour": "Steady", "steps": ["one"]}
        ok = MM.validate(dict(base, atlas_trees={"ritual": ["5933"]}))
        self.assertFalse([p for p in ok if "atlas_trees" in p], ok)
        bad = MM.validate(dict(base, atlas_trees={"ritual": [5933]}))
        self.assertTrue([p for p in bad if "atlas_trees" in p], bad)
        self.assertIn("atlas_trees", MM.tidy(dict(base, atlas_trees={"ritual": ["5933"]})))


class View(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import tkinter as tk
            cls.root = tk.Tk()
        except Exception as e:  # no display: skip the view; the data tests still run
            raise unittest.SkipTest(f"no display: {type(e).__name__}")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def canvas(self):
        import tkinter as tk
        cv = tk.Canvas(self.root, width=600, height=500)
        cv.c = lambda role, fallback=None: "#808080"
        cv.tips = {}
        return cv

    def test_draws_every_node(self):
        from soe2.ui import atlastree as V
        for key in AT.TREES:
            t = tree(key)
            cv = self.canvas()
            used = list(t.nodes)[:3]
            y = V.draw_tree(cv, t, 0, 600, 10, used, tag="t")
            self.assertGreater(y, 10)
            self.assertLessEqual(y, 10 + V.MAX_H + 1)
            self.assertEqual(sorted(cv.at_nodes["t"]), sorted(t.nodes), key)
            for nid in t.nodes:
                self.assertTrue(cv.find_withtag(f"t_{nid}"), f"{key} {nid} not drawn")
                self.assertIn(f"t_{nid}", cv.tips)
            self.assertEqual(len(cv.find_withtag("all")) - sum(len(cv.find_withtag(f"t_{n}")) for n in t.nodes),
                             len(t.edges()), key)
            self.assertFalse(cv.find_all() and any(cv.type(i) == "image" for i in cv.find_all()), "no pictures")
            cv.destroy()

    def test_used_nodes_are_filled_unused_hollow(self):
        from soe2.ui import atlastree as V
        t = tree("ritual")
        cv = self.canvas()
        cv.c = lambda role, fallback=None: {"accent": "#ff8000", "surface_sunken": "#101010"}.get(role, "#808080")
        small = next(n for n, v in t.nodes.items() if v["kind"] == "notable")
        other = next(n for n, v in t.nodes.items() if v["kind"] == "notable" and n != small)
        V.draw_tree(cv, t, 0, 600, 0, {small}, tag="t")
        self.assertEqual(cv.itemcget(cv.find_withtag(f"t_{small}")[0], "fill"), "#ff8000")
        self.assertEqual(cv.itemcget(cv.find_withtag(f"t_{other}")[0], "fill"), "#101010")
        cv.destroy()

    def test_card_shows_the_strats_trees_and_hides_without_one(self):
        import tkinter as tk
        from soe2.ui import atlastree as V
        cv = self.canvas()
        cv.acts = {}
        cv.tw = lambda text, font: 8 * len(text)
        cv.text = lambda x, y, text, font=None, fill=None, anchor="nw", tags=(): cv.create_text(
            x, y, text=text, anchor=anchor, tags=tags)
        cv.later = lambda ms=40: None

        class View:
            def _mm_box(self, cv, x0, x1, y, title, note=None):
                self.title, self.note = title, note
                return cv.create_rectangle(x0, y, x1, y + 10), y + 40
        v = View()
        self.assertEqual(V.tree_card(v, cv, {}, 0, 600, 100, ["Overseer"]), 100)
        s = {"atlas_trees": {"ritual": ["5933", "18887"]}}
        y = V.tree_card(v, cv, s, 0, 600, 100, ["Ritual", "Breach"])
        self.assertGreater(y, 140)
        self.assertEqual(v.title, "Atlas Tree")
        self.assertEqual(v.note, "Ritual · 1 of 36")
        self.assertTrue(cv.find_withtag("at_tab_breach"))
        cv.acts["at_tab_breach"]()
        self.assertEqual(v._mm_tree_tab, "breach")
        self.assertIsInstance(cv, tk.Canvas)
        cv.destroy()


if __name__ == "__main__":
    unittest.main()
