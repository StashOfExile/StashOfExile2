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
        self.assertIn('work.outranks = ("Map profit",)', inspect.getsource(mapboss_page))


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


class AtlasNames(unittest.TestCase):
    """r152: the title is the line above Biome; whole-line match; aliases; a gold-on-red title."""
    def test_titles(self):
        from soe2 import mapboss as MB
        self.assertEqual(MB.name_from_tooltip(["ESTAZUNTI\u2019S VAULT", "BIOME: MOUNTAIN"]), "Sealed Vault")
        self.assertEqual(MB.name_from_tooltip(["oe.", "STRONGHOLD", "BIOME: OCEAN"]), "Stronghold")
        self.assertIsNone(MB.name_from_tooltip(["MERCHANTS AND PIRATES ALIKE NEED A SAFE PORT TO"]))   # not Port
        self.assertIsNone(MB.name_from_tooltip(["GRAZED PRAIRIE", "BIOME: OCEAN", "RANGE"]))

    def test_windows_reader_spellings(self):
        """r153: Bastille and Burial Bog got no card on the owner's PC: "Biome" is matched loosely, and with no
        Biome line a whole line still names a map."""
        from soe2 import mapboss as MB
        self.assertEqual(MB.name_from_tooltip(["BASTILLE", "BlOME: GRASS"]), "Bastille")
        self.assertEqual(MB.name_from_tooltip(["Burial Bog"]), "Burial Bog")
        self.assertIn("Bastille", MB.miss_line([("Bastille", (0, 0, 1, 1))]))

    def test_gold_band(self):
        import numpy as np
        from PIL import Image
        from soe2 import mapboss as MB
        a = np.zeros((120, 200, 3), "uint8")
        a[:, :] = (120, 10, 10)                            # a red band
        a[30:40, 50:150] = (230, 190, 120)                # gold title pixels
        band = MB.gold_band(Image.fromarray(a), [("BIOME: MOUNTAIN", (60, 80, 140, 95))])
        px = np.asarray(band)
        self.assertEqual(px.min(), 0)                      # the gold came through, black on white
        self.assertIsNone(MB.gold_band(Image.fromarray(a), [("OCEAN", (0, 0, 1, 1))]))


class AtlasOpen(unittest.TestCase):
    """r151: Map Profit stays closed while the Atlas's act tabs show; bosses with the same stats share a block."""
    def test_tabs(self):
        from soe2 import mapboss as MB
        self.assertTrue(MB.atlas_tabs(["ACT 1 | = = S26 UNSW SE : E AME"]))     # read off the owner's screenshot
        self.assertTrue(MB.atlas_tabs(["ACT 2 ACT 3 ACT 4 INTERLUDE ENDGAME"]))
        self.assertFalse(MB.atlas_tabs(["Hideout", "Kingsmarch"]))
        self.assertEqual(MB.acts_rect((0, 0, 2560, 1440)), (921, 72, 1638, 122))

    def test_wired(self):
        import inspect
        from soe2 import topup_page
        src = inspect.getsource(topup_page)
        self.assertIn('"atlas": _atlas_open(SR, game, name)', src)
        self.assertIn('if not res.get("atlas"):', src)

    def test_same_stats_once(self):
        from soe2 import bosses as B, mapboss as MB
        B._D.clear()
        B._D.update({"maps": {"The Iron Citadel": {"bosses": ["Count Geonor", "Geonor, the Putrid Wolf"]}},
                     "info": {"Count Geonor": {"resist": {"Cold": "45%"}}, "Geonor, the Putrid Wolf": {"resist": {"Cold": "45%"}}}})
        try:
            _n, _w, lines = MB.card_for_name("The Iron Citadel")
        finally:
            B._D.clear()
        self.assertEqual(lines, ["Count Geonor · Geonor, the Putrid Wolf\nResistances: Cold 45%"])


if __name__ == "__main__":
    unittest.main()
