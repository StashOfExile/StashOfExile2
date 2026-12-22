"""r223 owner: a Game Search card's picture is its own thing's. The Greatsword and Ingenuity notables showed the
sword's and the belt's pictures because the picture was looked up by name alone."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import gamesearch  # noqa: E402
from soe2.core import gs_art, gs_merge as M  # noqa: E402

SWORD = "https://web.poecdn.com/gen/image/sword.png"
BELT = "https://web.poecdn.com/gen/image/unique-belt.png"
URLS = {"Greatsword": SWORD, "Ingenuity": BELT, "Requiem": BELT}


def lookup(name):
    return URLS.get(name)


def is_unique(url):
    return url == BELT


def row(name, group, cls, **kw):
    return dict({"n": name, "g": group, "c": cls, "k": "", "t": "", "ln": name.lower()}, **kw)


def pic(r):
    return gs_art.picture(r, lookup, is_unique)


class Passives(unittest.TestCase):
    def test_greatsword_notable_has_no_weapon_picture(self):
        self.assertIsNone(pic(row("Greatsword", "Notable Passives", "Notable", db=True)))

    def test_ingenuity_notable_has_no_belt_picture(self):
        self.assertIsNone(pic(row("Ingenuity", "Notable Passives", "Notable", db=True)))

    def test_anoints_of_those_names_have_no_picture(self):
        self.assertIsNone(pic(row("Greatsword", "Anoints", "Amulet Anoint")))
        self.assertIsNone(pic(row("Ingenuity", "Anoints", "Amulet Anoint")))


class Items(unittest.TestCase):
    def test_weapon_keeps_its_picture(self):
        self.assertEqual(pic(row("Greatsword", "Weapons", "Two Hand Sword")), SWORD)

    def test_unique_belt_keeps_its_picture(self):
        self.assertEqual(pic(row("Ingenuity", "Unique Items", "Belt")), BELT)

    def test_gem_never_takes_a_uniques_picture(self):
        self.assertIsNone(pic(row("Requiem", "Skill Gems", "Skill Gem")))

    def test_changed_unique_keeps_its_picture(self):
        self.assertEqual(pic(row("Ingenuity", "Changed in 1.0", "Unique Belt", chg=[])), BELT)


class Sweep(unittest.TestCase):
    """Every row of the real data: a row that is not an item never resolves to a picture, even when every name has
    one."""

    @classmethod
    def setUpClass(cls):
        gamesearch.forget()
        d = gamesearch.load()
        cls.rows = list(d["rows"]) + list(d.get("changes") or [])

    def test_no_non_item_row_resolves_to_an_item_picture(self):
        bad = [(r["n"], r["g"]) for r in self.rows
               if M.kind(r) not in gs_art.PICTURED and gs_art.picture(r, lambda n: SWORD, lambda u: False)]
        self.assertEqual(bad, [])

    def test_the_passive_groups_and_the_owners_examples_are_in_the_data(self):
        groups = {r["g"] for r in self.rows}
        for g in ("Notable Passives", "Keywords & Mechanics", "Anoints", "Pinnacles & Areas"):
            self.assertIn(g, groups)
        names = {(r["n"], r["g"]) for r in self.rows}
        self.assertIn(("Greatsword", "Notable Passives"), names)
        self.assertIn(("Ingenuity", "Notable Passives"), names)

    def test_items_still_resolve(self):
        items = [r for r in self.rows if r["g"] in ("Weapons", "Unique Items", "Currency & Omens", "Skill Gems")]
        self.assertTrue(items)
        self.assertTrue(all(gs_art.picture(r, lambda n: SWORD, lambda u: False) == SWORD for r in items))


class Page(unittest.TestCase):
    """The page's card art goes through the keyed lookup."""

    def test_page_art_for_notable_and_weapon(self):
        from unittest import mock
        from soe2 import search_page, pricecheck_page
        from soe2.config import SETTINGS
        fake = mock.Mock()
        fake.pc_art = lambda url, px=None: url
        with mock.patch.dict(SETTINGS, {"pc_art": True}), \
                mock.patch.object(pricecheck_page, "art_url", lookup), \
                mock.patch.object(pricecheck_page, "unique_art", is_unique):
            art = search_page.SearchPage._gs_art
            self.assertIsNone(art(fake, row("Greatsword", "Notable Passives", "Notable", db=True)))
            self.assertIsNone(art(fake, row("Ingenuity", "Notable Passives", "Notable", db=True)))
            self.assertEqual(art(fake, row("Greatsword", "Weapons", "Two Hand Sword")), SWORD)
            self.assertEqual(art(fake, row("Ingenuity", "Unique Items", "Belt")), BELT)


if __name__ == "__main__":
    unittest.main()
