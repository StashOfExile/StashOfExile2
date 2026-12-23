"""r193 owner, 10 Dec: "These are the fragments available for 0.5.5, please update the list under In your map device
under farming strategies." New strat's + Fragment list offers exactly the game's 10, in its two groups and order:
Ultimatum Fragments, then Pinnacle Fragments. r193 owner, step 8, added 11 more, under their league mechanic:
tests/test_fragments_exchange_r194.py.

    python3.12 -m unittest tests.test_device_fragments_r193"""
import json
import os
import sys
import tempfile
import unittest

os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp(prefix="soe2-test-")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import gamedata  # noqa: E402
from soe2 import moneymakers as MM  # noqa: E402

GAME = (("Ultimatum Fragments", ("Cowardly Fate", "Deadly Fate", "Victorious Fate")),
        ("Pinnacle Fragments", ("Ancient Crisis Fragment", "Faded Crisis Fragment", "Weathered Crisis Fragment",
                                "Origin Cradle", "Origin Spark", "Origin Core", "Call of the Shadows")),
        ("Abyss", ("Kulemak's Invitation",)),
        ("Breach", ("Breachstone",)),
        ("Delirium", ("Simulacrum", "Raven's Reflection")),
        ("Expedition", ("Medved's Saga", "Vorana's Saga", "Uhtred's Saga", "Olroth's Saga", "The Triskelion Reforged")),
        ("Ritual", ("An Audience with the King", "Head of the King")))


class DeviceFragments(unittest.TestCase):
    def test_the_groups_are_the_games(self):
        self.assertEqual(MM.fragment_groups(), GAME)

    def test_exactly_these_21_in_the_games_order(self):
        got = MM.fragments()
        self.assertEqual(len(got), 21)
        self.assertEqual(got, tuple(n for _g, names in GAME for n in names))

    def test_crisis_fragments_are_back_calamity_stays_out(self):
        got = MM.fragments()
        for n in ("Ancient Crisis Fragment", "Faded Crisis Fragment", "Weathered Crisis Fragment"):
            self.assertIn(n, got)
        for n in ("Primary Calamity Fragment", "Secondary Calamity Fragment", "Tertiary Calamity Fragment",
                  "The Arbiter's Reliquary Key"):
            self.assertNotIn(n, got)

    def test_every_name_is_in_the_game_data(self):
        cur = gamedata.load().get("currency") or {}
        with open(os.path.join(ROOT, "data", "cxnames.json"), encoding="utf-8") as f:
            cx = set(json.load(f).values())
        missing = [n for n in MM.fragments() if n not in cur and n not in cx]
        self.assertEqual(missing, [], "a renamed fragment would lose its picture and trade link")


class Menu(unittest.TestCase):
    def test_menu_shows_the_groups(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        root.withdraw()
        try:
            from soe2 import stratnew
            page = next(c for c in vars(stratnew).values() if isinstance(c, type) and
                        hasattr(c, "mm_new_fragment_menu"))

            class P(page):
                def __init__(self):
                    self.root = root

            m = P().mm_new_fragment_menu()
            rows = []
            for i in range(m.index("end") + 1):
                kind = m.type(i)
                rows.append((kind, m.entrycget(i, "label") if kind != "separator" else "",
                             m.entrycget(i, "state") if kind != "separator" else ""))
            want = []
            for gi, (head, names) in enumerate(GAME):
                if gi:
                    want.append(("separator", "", ""))
                want.append(("command", head, "disabled"))
                want += [("command", n, "normal") for n in names]
            self.assertEqual(rows, want)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
