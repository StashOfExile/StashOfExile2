"""tools/build_snapshot.py: a snapshot made from a version-only RePoE commit is replaced; any other is never changed."""
import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("bs", os.path.join(ROOT, "tools", "build_snapshot.py"))
BS = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BS)


def snap(repoe, mods):
    return {"sources": {"repoe": repoe, "pob": "p"}, "uniques": {}, "gems": {}, "mods": mods}


class Stale(unittest.TestCase):
    def test_other_commit_other_data_is_replaced(self):
        self.assertTrue(BS.stale(snap("3d47e93", {"a": 1}), snap("9f756c1", {"a": 1, "b": 2})))

    def test_same_commit_is_kept(self):
        self.assertFalse(BS.stale(snap("9f756c1", {"a": 1}), snap("9f756c1", {"a": 2})))

    def test_other_commit_same_data_is_kept(self):
        self.assertFalse(BS.stale(snap("3d47e93", {"a": 1}), snap("9f756c1", {"a": 1})))

    def test_unreadable_file_is_replaced(self):
        self.assertTrue(BS.stale({}, snap("9f756c1", {})))


if __name__ == "__main__":
    unittest.main()
