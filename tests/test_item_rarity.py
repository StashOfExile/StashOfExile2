"""Price check owner: an Item rarity row in Base and properties, with the trade site's own choices, at the read item's
rarity until changed, sent in the search.

    python3.12 -m unittest tests.test_item_rarity"""
import unittest
from tkinter import ttk
from unittest import mock

import test_pricecheck_layout as L
from soe2 import trade as T
from soe2.searchopts_page import default_opts

# The trade site's own list (its filter data, type_filters › rarity, read 2026-11-30)
SITE = [{"id": None, "text": "Any"}, {"id": "normal", "text": "Normal"}, {"id": "magic", "text": "Magic"},
        {"id": "rare", "text": "Rare"}, {"id": "unique", "text": "Unique"}, {"id": "uniquefoil", "text": "Unique (Foil)"},
        {"id": "nonunique", "text": "Any Non-Unique"}]


class Choices(unittest.TestCase):
    def test_the_choices_are_the_sites_own(self):
        self.assertEqual(T.RARITY_CHOICES, [(o["text"], o["id"]) for o in SITE])

    def test_it_starts_at_the_items_rarity(self):
        for rar, want in (("Normal", "normal"), ("Magic", "magic"), ("Rare", "rare"), ("Unique", "unique")):
            self.assertEqual(default_opts({"rarity": rar, "gear": True, "search": {}})["rarity"], want)
        for rar in ("Currency", "Gem"):
            self.assertNotIn("rarity", default_opts({"rarity": rar, "search": {}}))

    def test_the_pick_is_sent(self):
        q = {"query": {}, "filters": {"type_filters": {"filters": {"rarity": {"option": "rare"}}}}}
        T.apply_opts(q, None, {"rarity": "nonunique"})
        self.assertEqual(q["filters"]["type_filters"]["filters"]["rarity"], {"option": "nonunique"})
        T.apply_opts(q, None, {"rarity": None})
        self.assertNotIn("rarity", (q["filters"].get("type_filters") or {}).get("filters", {}), "Any: no filter")

    def test_an_unknown_value_is_never_sent(self):
        q = {"filters": {}}
        T.apply_opts(q, None, {"rarity": "legendary"})
        self.assertEqual(q["filters"], {})


class Card(unittest.TestCase):
    setUpClass = classmethod(L.Layout.setUpClass.__func__)
    @classmethod
    def tearDownClass(cls):
        L.Layout.tearDownClass.__func__(cls)
        import gc
        gc.collect()          # (Tk's leftovers go here, on the main thread, not later on another one)
    setUp, size, pump, show, card = L.Layout.setUp, L.Layout.size, L.Layout.pump, L.Layout.show, L.Layout.card

    def test_the_row_shows_the_items_rarity_and_a_pick_searches_nothing(self):
        from soe2.config import SETTINGS
        SETTINGS["pc_fold"] = {}
        rec = self.show("rare_gloves_quality_sockets")
        cv = self.card()
        self.assertTrue(cv.find_withtag("cardrarity"))
        self.assertEqual(cv.itemcget("cardrarity", "text"), "Item rarity")
        box = [cv.nametowidget(cv.itemcget(i, "window")) for i in cv.find_all() if cv.type(i) == "window"]
        cb = next(b for b in box if isinstance(b, ttk.Combobox) and "Any Non-Unique" in b.cget("values"))
        self.assertEqual(cb.get(), "Rare")
        searched = []
        with mock.patch.object(self.app, "reprice", lambda ids: searched.append(ids)):
            cb.set("Any Non-Unique")
            cb.event_generate("<<ComboboxSelected>>")
            self.pump()
        self.assertEqual(rec["opts"]["rarity"], "nonunique")
        self.assertEqual(searched, [], "a pick only marks the card: Search again sends it")


if __name__ == "__main__":
    unittest.main()
