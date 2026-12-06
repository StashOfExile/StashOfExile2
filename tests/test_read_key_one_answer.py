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

    def test_windowed_game_keeps_it(self):
        """r150: a windowed game wraps each job (screenread.outer_first); the wrapper keeps outranks."""
        from soe2 import screenread as SR
        from soe2.look_page import found
        jobs = [job("Map profit"), job("Map Boss", outranks=("Map profit", "Top Up"))]
        both = SR.outer_first(jobs, [job("Map profit"), job("Map Boss", outranks=("Map profit", "Top Up"))], found)
        import inspect
        from soe2 import app
        self.assertIn("b[1].outranks = j[1].outranks", inspect.getsource(app.App.look_jobs))
        for j, b in zip(jobs, both):                       # what App.look_jobs does
            if b is not j and getattr(j[1], "outranks", None):
                b[1].outranks = j[1].outranks
        self.assertIsNone(self.one(both, [(False, {"open": True}, True), (False, ("Sump", [], []), True)])[0])

    def test_wired(self):
        import inspect
        from soe2 import look_page, mapboss_page
        self.assertIn("got = one_answer(jobs, got)", inspect.getsource(look_page))
        self.assertIn('work.outranks = ("Map profit", "Top Up")', inspect.getsource(mapboss_page))


class AtlasTitle(unittest.TestCase):
    """r150: only the panel's title names the map; a mod line saying "Range" isn't Ravine."""
    def test_title_only(self):
        from soe2 import mapboss as MB
        self.assertIsNone(MB.name_from_tooltip(["GRAZED PRAIRIE", "BIOME: OCEAN", "RANGE"]))
        self.assertEqual(MB.name_from_tooltip(["- STRONGHOLD ~", "BIOME: OCEAN"]), "Stronghold")
        self.assertIsNone(MB.name_from_tooltip(["BIOME: OCEAN", "MONSTER LEVEL: 79", "RAVINE"]))

    def test_two_bosses_name_once(self):
        import inspect
        from soe2 import mapboss_page
        self.assertIn("title, sub = name,", inspect.getsource(mapboss_page))


if __name__ == "__main__":
    unittest.main()
