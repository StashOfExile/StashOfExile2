"""Owner, 8 Dec: a new challenge league on the trade site's list asks once, "New league: X. Switch?". A player whose
league is still listed stays on it until they choose. Never on a new install; "Not now" never asks again."""
import unittest

from soe2.core import leagues as LG

OLD = ["Fate of the Vaal", "HC Fate of the Vaal", "Standard", "Hardcore"]
NEW = ["Conquerors of Wraeclast", "HC Conquerors of Wraeclast", "SSF Conquerors of Wraeclast", "Standard", "Hardcore"]
C = "Conquerors of Wraeclast"


class Ask(unittest.TestCase):
    def test_asks_when_a_new_challenge_league_appears(self):
        self.assertTrue(LG.ask_switch("Standard", NEW, C, "Fate of the Vaal"))

    def test_never_on_a_new_install(self):
        self.assertFalse(LG.ask_switch("", NEW, C, None))
        self.assertFalse(LG.ask_switch(C, NEW, C, None))

    def test_not_again_for_the_same_league(self):
        self.assertFalse(LG.ask_switch("Standard", NEW, C, C), "Not now: that league was seen")

    def test_not_when_already_on_it_or_when_the_saved_league_is_gone(self):
        self.assertFalse(LG.ask_switch(C, NEW, C, "Fate of the Vaal"))
        self.assertFalse(LG.ask_switch("Fate of the Vaal", NEW, C, "Fate of the Vaal"), "a gone league switches by itself")

    def test_only_a_challenge_league(self):
        for l in ("Standard", "Hardcore", "HC Conquerors of Wraeclast", "SSF Conquerors of Wraeclast", ""):
            self.assertFalse(LG.challenge(l), l)
            self.assertFalse(LG.ask_switch("Standard", NEW, l, "Fate of the Vaal"), l)
        self.assertTrue(LG.challenge(C))

    def test_the_words(self):
        from soe2 import app
        self.assertEqual(app.NEW_LEAGUE.format(league=C), "New league: Conquerors of Wraeclast. Switch?")
        src = open(app.__file__, encoding="utf-8").read()
        self.assertIn('[("Switch", lambda n=newest: self.league_switch(n)),', src)
        self.assertIn('("Not now", self.league_stay)], secs=600, ok=False)', src)


if __name__ == "__main__":
    unittest.main()
