"""Price check overlay on for new installs, owner 12 Dec 2026: buttons [Price check overlay] [In the app only]."""
import unittest

from soe2 import config
from soe2.pricecheck_page import PriceCheckPage


class Default(unittest.TestCase):
    def test_new_install_gets_the_overlay(self):
        s = config.keep_old_place({**config.DEFAULTS}, {}, new=True)
        self.assertTrue(s["pc_popup"] and s["pc_both"])

    def test_an_install_from_before_keeps_its_choice(self):
        s = config.keep_old_place({**config.DEFAULTS}, {"league": "Standard"}, new=False)
        self.assertFalse(s["pc_popup"] or s["pc_both"])
        saved = {"pc_popup": True, "pc_both": True}
        s = config.keep_old_place({**config.DEFAULTS, **saved}, saved, new=False)
        self.assertTrue(s["pc_popup"])

    def test_the_words_and_their_order(self):
        self.assertEqual(PriceCheckPage.PC_WHERE, ("Price check overlay", "In the app only"))


if __name__ == "__main__":
    unittest.main()
