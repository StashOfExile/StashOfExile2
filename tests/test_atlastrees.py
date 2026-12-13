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


class Curves(unittest.TestCase):
    """A curved link bends to the side the game draws it: the owner's overlay of the game's trees, 9 Dec 2026."""

    def test_a_positive_spline_puts_the_center_on_the_left_of_a_to_b(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import build_atlastrees as BA
        pos = {1: (0.0, 0.0, 0, 0, 0), 2: (100.0, 0.0, 0, 0, 0)}
        radii = [0, 82]
        up = BA.arc(pos, 1, 2, 1, radii)
        down = BA.arc(pos, 1, 2, -1, radii)
        self.assertLess(up[1], 0, "center above the chord, screen y down: the curve sags below it")
        self.assertGreater(down[1], 0)
        self.assertAlmostEqual(up[0], 50.0)

    def test_delirium_outer_links_sag_below_the_start(self):
        t = tree("delirium")
        for nid in ("55157", "61491"):
            n = t.nodes[nid]
            arc = n["arcs"].get(t.root) or t.nodes[t.root]["arcs"].get(nid)
            self.assertLess(arc[1], n["y"], f"{nid}: the center sits above, so the link bows down as in the game")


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
                    {"ritual": [str(i) for i in range(61)]}, {"ritual": ["1", "1"]}, {"ritual": ["١٢"]}):
            self.assertFalse(AT.saved_ok(bad), bad)

    def test_tree_keys(self):
        self.assertEqual(AT.saved_keys({"atlas_trees": {"abyss": ["1"], "ritual": [], "breach": ["2"]}}),
                         ["breach", "abyss"])
        self.assertEqual(AT.saved_keys({}), [])
        self.assertEqual(AT.editor_keys(["Temple", "Ritual"])[:2], ["temple", "ritual"])
        self.assertEqual(sorted(AT.editor_keys(["Overseer"])), sorted(AT.TREES))

    def test_toggle_takes_and_drops(self):
        t = tree("ritual")
        saved, taken = AT.toggle({}, "ritual", "5933", t)
        self.assertEqual((saved, taken), ({"ritual": ["5933"]}, True))
        saved, taken = AT.toggle(saved, "ritual", "5933", t)
        self.assertEqual((saved, taken), ({}, False))
        self.assertEqual(AT.toggle({"breach": ["9"]}, "ritual", t.root, t), ({"breach": ["9"]}, None))
        self.assertEqual(AT.toggle({}, "ritual", "424242", t)[1], None)
        self.assertEqual(AT.toggle({"breach": ["9"]}, "ritual", "5933", t)[0], {"breach": ["9"], "ritual": ["5933"]})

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
        taken = next(n for n, v in t.nodes.items() if v["kind"] == "notable")
        other = next(n for n, v in t.nodes.items() if v["kind"] == "notable" and n != taken)
        V.draw_tree(cv, t, 0, 600, 0, {taken}, tag="t")
        self.assertEqual(cv.itemcget(cv.find_withtag(f"t_{taken}")[0], "fill"), "#ff8000")
        self.assertEqual(cv.itemcget(cv.find_withtag(f"t_{other}")[0], "fill"), "#101010")
        self.assertIn(V.TAKEN, cv.tips[f"t_{taken}"])
        self.assertNotIn(V.TAKEN, cv.tips[f"t_{other}"])
        cv.destroy()

    def stratcanvas(self):
        cv = self.canvas()
        cv.acts = {}
        cv.tw = lambda text, font: 8 * len(text)
        cv.text = lambda x, y, text, font=None, fill=None, anchor="nw", tags=(): cv.create_text(
            x, y, text=text, anchor=anchor, tags=tags)
        cv.later = lambda ms=40: (_ for _ in ()).throw(AssertionError("no full redraw"))
        return cv

    class Box:
        def _mm_box(self, cv, x0, x1, y, title, note=None):
            self.title = title
            return cv.create_polygon(x0, y, x1, y, x1, y + 10, outline=""), y + 40

    def test_card_shows_only_trees_with_saved_nodes(self):
        from soe2.ui import atlastree as V
        cv, v = self.stratcanvas(), self.Box()
        self.assertEqual(V.tree_card(v, cv, {"type": "Ritual"}, 0, 600, 100), 100)
        self.assertEqual(V.tree_card(v, cv, {"atlas_trees": {"ritual": []}}, 0, 600, 100), 100)
        self.assertEqual(V.tree_card(v, cv, {"atlas_trees": {"ritual": ["424242"]}}, 0, 600, 100), 100,
                         "ids the tree doesn't have count as none")
        s = {"atlas_trees": {"ritual": ["5933"], "breach": [next(iter(tree("breach").nodes))]}}
        y = V.tree_card(v, cv, s, 0, 600, 100)
        self.assertGreater(y, 140)
        self.assertEqual(v.title, "Atlas Tree")
        self.assertEqual(cv.itemcget("at_count_ritual", "text"), "Ritual · 1 of 36")
        self.assertTrue(cv.find_withtag("at_tab_breach"))
        self.assertFalse(cv.find_withtag("at_tab_delirium"))
        self.assertFalse([k for k in cv.acts if k.startswith("at_ritual_")], "read only: no node clicks")

    def test_tab_switch_hides_and_shows_without_a_redraw(self):
        from soe2.ui import atlastree as V
        cv, v = self.stratcanvas(), self.Box()
        s = {"atlas_trees": {"ritual": ["5933"], "breach": [next(iter(tree("breach").nodes))]}}
        V.tree_card(v, cv, s, 0, 600, 0)
        n = len(cv.find_all())
        states = lambda k: {cv.itemcget(i, "state") or "normal" for i in cv.find_withtag(f"at_g_{k}")}
        self.assertEqual((states("ritual"), states("breach")), ({"normal"}, {"hidden"}))
        cv.acts["at_tab_breach"]()
        self.assertEqual((states("ritual"), states("breach")), ({"hidden"}, {"normal"}))
        self.assertEqual(len(cv.find_all()), n, "nothing drawn again")
        self.assertEqual(v._mm_tree_tab, "breach")

    def test_card_hides_when_the_data_folder_is_missing(self):
        from unittest import mock
        from soe2.ui import atlastree as V
        empty = tempfile.mkdtemp(prefix="soe2-at-none-")
        load = AT.load
        AT._CACHE.clear()
        with mock.patch.object(AT, "load", lambda k, dirs=None: load(k, dirs=(empty,))):
            cv = self.stratcanvas()
            self.assertEqual(V.tree_card(self.Box(), cv, {"atlas_trees": {"ritual": ["5933"]}}, 0, 600, 50), 50)
            self.assertFalse(cv.find_all())
        AT._CACHE.clear()

    def test_editor_pick_restyles_in_place(self):
        from soe2.ui import atlastree as V
        cv = self.stratcanvas()
        cv.c = lambda role, fallback=None: {"accent": "#ff8000", "surface_sunken": "#101010"}.get(role, "#808080")
        t = tree("ritual")
        saved = {}

        def pick(key, nid):
            nonlocal saved
            saved, taken = AT.toggle(saved, key, nid, t)
            return None if taken is None else saved.get(key, [])
        V.tree_panel(cv, 0, 600, 0, ["ritual", "temple"], saved, "ritual", None, pick=pick, tag="nwt")
        n, items = len(cv.find_all()), set(cv.find_all())
        root_link = next(c for c in t.nodes[t.root]["connections"])
        self.assertNotIn(f"nwt_ritual_{t.root}", cv.acts, "the start can't be picked")
        cv.acts[f"nwt_ritual_{root_link}"]()
        self.assertEqual(saved, {"ritual": [root_link]})
        self.assertEqual(cv.itemcget(cv.find_withtag(f"nwt_ritual_{root_link}")[0], "fill"), "#ff8000")
        self.assertIn(V.TAKEN, cv.tips[f"nwt_ritual_{root_link}"])
        link = set(cv.find_withtag(f"nwt_ritual_l_{t.root}")) & set(cv.find_withtag(f"nwt_ritual_l_{root_link}"))
        i = next(iter(link))
        self.assertEqual(cv.itemcget(i, "outline" if cv.type(i) == "arc" else "fill"), "#ff8000")
        self.assertEqual(cv.itemcget("nwt_count_ritual", "text"), "Ritual · 1 of 36")
        self.assertEqual((len(cv.find_all()), set(cv.find_all())), (n, items), "same items, no redraw")
        cv.acts[f"nwt_ritual_{root_link}"]()
        self.assertEqual(saved, {})
        self.assertEqual(cv.itemcget(cv.find_withtag(f"nwt_ritual_{root_link}")[0], "fill"), "#101010")
        self.assertNotIn(V.TAKEN, cv.tips[f"nwt_ritual_{root_link}"])
        cv.acts["nwt_ritual_62860"]()
        arm = ["31156", "41045", "56566", "39561", "40563", "62860"]
        self.assertEqual(saved, {"ritual": arm}, "a far node fills the path from the start")
        for nid in arm:
            self.assertEqual(cv.itemcget(cv.find_withtag(f"nwt_ritual_{nid}")[0], "fill"), "#ff8000", nid)
        self.assertEqual(cv.itemcget("nwt_count_ritual", "text"), "Ritual · 6 of 36")
        cv.acts["nwt_ritual_41045"]()
        self.assertEqual(saved, {"ritual": ["31156"]})
        self.assertEqual(cv.itemcget(cv.find_withtag("nwt_ritual_62860")[0], "fill"), "#101010", "cut off: dropped")
        self.assertEqual((len(cv.find_all()), set(cv.find_all())), (n, items), "same items, no redraw")
        cv.destroy()



STRAT = {"id": "x", "name": "X", "author": "a", "updated": "2026-12-09", "patch": "0.4", "category": "Mapping",
         "type": "Ritual", "summary": "s", "thoughts_per_click": 2, "clicks_per_hour": "Steady", "steps": ["one"],
         "masters": {}, "atlas_trees": {"ritual": ["5933"]}}


class Board(unittest.TestCase):
    def send_twice(self, answer):
        from soe2.moneymakers_page import MoneyMakersPage
        sent = []

        def send(x):
            sent.append(x)
            return answer if len(sent) == 1 else (True, "ok")
        MoneyMakersPage.mm_board_send(None, send, dict(STRAT))
        return sent

    def test_a_new_board_gets_the_nodes(self):
        sent = self.send_twice((True, "ok"))
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["atlas_trees"], {"ritual": ["5933"]})

    def test_an_old_board_gets_the_strat_without_them(self):
        sent = self.send_twice((False, "unknown field(s): atlas_trees"))
        self.assertEqual(len(sent), 2)
        self.assertNotIn("atlas_trees", sent[1])

    def test_strat_tracker_upload_takes_the_same_path(self):
        from unittest import mock
        from soe2 import board as B
        from soe2.ledger_page import LedgerPage
        from soe2.moneymakers_page import MoneyMakersPage
        posted = []

        class Fake:
            fl_setup = lambda self: {"name": "X"}
            fl_pub_missing = lambda self, g: False
            fl_guide_of = lambda self, s: {}
            cm_need_sharing = lambda self, fn: True
            fl_keep_mine = lambda self, s: dict(STRAT)
            mm_need_login = lambda self, why: False
            mm_board_result = lambda self, r, msg: None
            fl_show_in_mm = lambda self, sid: None
            _say = lambda self, *a: None
            mm_board_send = MoneyMakersPage.mm_board_send
            _mm_bg = lambda self, work, done: done(work())
            fl_upload = LedgerPage.fl_upload

        def post(kind, data, based_on=None):
            posted.append(data)
            return (False, "unknown field(s): atlas_trees") if len(posted) == 1 else (True, {})
        with mock.patch.object(B, "post", post):
            self.assertEqual(LedgerPage.fl_upload(Fake()), "posted")
        self.assertEqual(posted[0]["atlas_trees"], {"ritual": ["5933"]})
        self.assertNotIn("atlas_trees", posted[1])


class Log(unittest.TestCase):
    def test_a_broken_file_is_logged_once_with_its_place(self):
        from unittest import mock
        from soe2 import buglog
        d = tempfile.mkdtemp(prefix="soe2-at-log-")
        os.makedirs(os.path.join(d, AT.FOLDER))
        with open(os.path.join(d, AT.FOLDER, "ritual.json"), "w", encoding="utf-8") as f:
            f.write("{broken")
        AT._CACHE.clear()
        AT._MISSED.clear()
        got = []
        with mock.patch.object(buglog, "record", lambda kind, where, detail="", exc=None: got.append((where, detail))):
            self.assertIsNone(AT.load("ritual", dirs=(d,)))
            self.assertIsNone(AT.load("ritual", dirs=(d,)))
        self.assertEqual(len(got), 1)
        self.assertNotIn("atlastrees.py:_log_miss", got[0][0])
        self.assertIn("JSONDecodeError in ritual.json", got[0][1])
        self.assertNotIn(d, got[0][1], "no folder names in the log")


if __name__ == "__main__":
    unittest.main()


class BoardAnswer(unittest.TestCase):
    def test_only_the_named_fields_are_dropped_first(self):
        from soe2 import moneymakers as MM
        self.assertEqual(MM.unknown_fields("unknown field(s): atlas_trees"), {"atlas_trees"})
        self.assertEqual(MM.unknown_fields("unknown field(s): a, genesis_tree"), {"a", "genesis_tree"})
        self.assertEqual(MM.unknown_fields("name too long"), set())
