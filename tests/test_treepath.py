"""Atlas Tree and Genesis Tree picks stay joined to the start: a pick takes the shortest path of nodes up to it from
what is already picked or from a start, and an unpick drops every pick that no longer reaches a start.

    python3.12 -m unittest tests.test_treepath"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2.core import atlastrees as AT  # noqa: E402  the path is set first
from soe2.core import genesistree as GT  # noqa: E402
from soe2.core import treepath as TP  # noqa: E402

# Ritual, from its start 18887 up its left side: each node links to the next.
RITUAL_ARM = ["31156", "41045", "56566", "39561", "40563", "62860"]
# Genesis, from its start 36599.
GENESIS_ARM = ["11051", "21000", "50063", "21001", "6671", "4903", "62720", "3273", "22634", "37369", "36855"]


def ritual():
    return AT.load("ritual", dirs=(ROOT,))


class Pick(unittest.TestCase):
    def test_a_far_node_fills_the_path_from_the_start(self):
        t = ritual()
        ids, taken = TP.pick(t, [], "62860")
        self.assertTrue(taken)
        self.assertEqual(ids, RITUAL_ARM)

    def test_a_pick_grows_from_what_is_picked(self):
        t = ritual()
        ids, _ = TP.pick(t, [], "41045")
        self.assertEqual(ids, ["31156", "41045"])
        ids, _ = TP.pick(t, ids, "62860")
        self.assertEqual(ids, RITUAL_ARM, "only the missing nodes are added, in order")

    def test_a_node_next_to_the_start(self):
        t = ritual()
        self.assertEqual(TP.pick(t, [], "5933"), (["5933"], True))

    def test_unpick_drops_what_no_longer_reaches_the_start(self):
        t = ritual()
        ids, _ = TP.pick(t, [], "62860")
        ids, _ = TP.pick(t, ids, "5933")
        ids, taken = TP.pick(t, ids, "56566")
        self.assertFalse(taken)
        self.assertEqual(ids, ["31156", "41045", "5933"])

    def test_unpick_a_leaf_keeps_the_rest(self):
        t = ritual()
        ids, _ = TP.pick(t, [], "62860")
        self.assertEqual(TP.pick(t, ids, "62860"), (RITUAL_ARM[:-1], False))

    def test_unpick_next_to_the_start_drops_its_whole_branch(self):
        t = ritual()
        ids, _ = TP.pick(t, [], "62860")
        self.assertEqual(TP.pick(t, ids, "31156"), ([], False))

    def test_the_start_and_unknown_ids_do_nothing(self):
        t = ritual()
        self.assertEqual(TP.pick(t, ["5933"], t.root), (["5933"], None))
        self.assertEqual(TP.pick(t, ["5933"], "424242"), (["5933"], None))

    def test_ids_the_tree_no_longer_has_stay(self):
        t = ritual()
        self.assertEqual(TP.pick(t, ["999999"], "5933"), (["999999", "5933"], True))
        self.assertEqual(TP.pick(t, ["999999", "5933"], "5933"), (["999999"], False))

    def test_old_floating_picks_join_when_a_path_reaches_them(self):
        t = ritual()
        ids, _ = TP.pick(t, ["62860"], "41045")
        self.assertEqual(ids, ["62860", "31156", "41045"], "an older strat's pick stays until an unpick")
        ids, _ = TP.pick(t, ids, "41045")
        self.assertEqual(ids, ["31156"], "an unpick drops every pick cut off from the start")

    def test_joined(self):
        t = ritual()
        self.assertTrue(TP.joined(t, RITUAL_ARM))
        self.assertFalse(TP.joined(t, ["62860"]))
        self.assertTrue(TP.joined(t, []))

    def test_every_tree_every_node_ends_joined(self):
        trees = [AT.load(k, dirs=(ROOT,)) for k in AT.TREES] + [GT.load((ROOT,))]
        for t in trees:
            for nid, n in t.nodes.items():
                if n["kind"] == "start":
                    continue
                ids, taken = TP.pick(t, [], nid)
                self.assertTrue(taken and nid in ids and TP.joined(t, ids), (t.key, nid))
                self.assertEqual(TP.pick(t, ids, ids[0]), ([], False), (t.key, nid))


class Wrappers(unittest.TestCase):
    def test_atlas_toggle_fills_the_path(self):
        t = ritual()
        saved, taken = AT.toggle({"breach": ["9"]}, "ritual", "62860", t)
        self.assertEqual((saved, taken), ({"breach": ["9"], "ritual": RITUAL_ARM}, True))
        self.assertEqual(AT.toggle(saved, "ritual", "31156", t), ({"breach": ["9"]}, False))

    def test_genesis_toggle_fills_the_path(self):
        t = GT.load((ROOT,))
        ids, taken = GT.toggle([], "36855", t)
        self.assertEqual((ids, taken), (GENESIS_ARM, True))
        self.assertEqual(GT.toggle(ids, "11051", t), ([], False))


if __name__ == "__main__":
    unittest.main()
