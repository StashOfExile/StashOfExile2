"""Owner, 6 Dec: one Read Key press, one answer (soe2/look_page.one_answer)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def job(name, found=True, reads_nothing=False, outranks=()):
    def w():
        return None
    w.found = lambda res: bool(res) and found
    w.reads_nothing = reads_nothing
    if outranks:
        w.outranks = outranks
    return (name, w, lambda res: None)


class OneAnswer(unittest.TestCase):
    def setUp(self):
        from soe2 import look_page
        self.one = look_page.one_answer

    def test_atlas_map_named_drops_map_profit(self):
        jobs = [job("Map profit"), job("Map Boss", outranks=("Map profit", "Top Up"))]
        self.assertEqual(self.one(jobs, [{"open": True}, ("Sump", [], [])]), [None, ("Sump", [], [])])

    def test_no_map_named_keeps_map_profit(self):
        jobs = [job("Map profit"), job("Map Boss", outranks=("Map profit", "Top Up"))]
        self.assertEqual(self.one(jobs, [{"open": True}, None]), [{"open": True}, None])

    def test_in_a_map_boss_gives_way(self):
        jobs = [job("Expedition"), job("Map Boss", reads_nothing=True)]
        self.assertEqual(self.one(jobs, [["rows"], ("Sump", [], [])]), [["rows"], None])

    def test_in_a_map_boss_alone_still_shows(self):
        jobs = [job("Expedition"), job("Map Boss", reads_nothing=True)]
        self.assertEqual(self.one(jobs, [None, ("Sump", [], [])]), [None, ("Sump", [], [])])

    def test_wired(self):
        import inspect
        from soe2 import look_page, mapboss_page
        self.assertIn("got = one_answer(jobs, got)", inspect.getsource(look_page))
        self.assertIn('work.outranks = ("Map profit", "Top Up")', inspect.getsource(mapboss_page))


if __name__ == "__main__":
    unittest.main()
