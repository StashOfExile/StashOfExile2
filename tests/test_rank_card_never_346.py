"""3.4.6 owner, 1 Dec: the Rank this map card offers Never ask again on every card, not only the first."""
import inspect
import unittest

from soe2 import migrations as M
from soe2 import ovparts


class NeverAskAgain(unittest.TestCase):
    def test_every_card_offers_it(self):
        src = inspect.getsource(ovparts)
        self.assertIn('("optout", "Never ask again")', src)
        self.assertNotIn("card_seen", src)                    # gone from the card

    def test_the_old_mark_goes_once(self):
        S = {"rank_card_seen": True, "theme": "gruvbox"}                # removed: the old mark, as saved
        M._rank_card_seen_gone_346(S)
        self.assertEqual(S, {"theme": "gruvbox"})
        self.assertIn("rank_card_seen_gone_346", [s[0] for s in M.STEPS])


if __name__ == "__main__":
    unittest.main()
