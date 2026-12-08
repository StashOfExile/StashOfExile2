"""Owner, 8 Dec: a learned area the boss data knows shows its real kind; the update box skips the 2.x notice box."""
import unittest
from unittest import mock

from soe2 import bosses, maplib
from soe2.app import plain_notes


class LearnedKind(unittest.TestCase):
    def lib(self):
        with mock.patch.object(maplib, "_bundled", lambda: {"m1": {"name": "Sump", "kind": "Map"}}), \
                mock.patch.object(maplib, "learned", lambda: {"a1": {"name": "Atziri's Temple"}, "a2": {"name": "New Place"},
                                                              "a3": {"name": "Gone", "not_map": True}}), \
                mock.patch.object(bosses, "maps", lambda: {"Atziri's Temple": {"kind": "Pinnacle", "bosses": ["Atziri"]}}):
            return maplib.library(reload=True)

    def tearDown(self):
        maplib._lib = None

    def test_kind_from_the_boss_data(self):
        lib = self.lib()
        self.assertEqual((lib["Atziri's Temple"]["kind"], lib["Atziri's Temple"]["learned"]), ("Pinnacle", True))
        self.assertEqual(lib["New Place"]["kind"], "Learned", "an area nothing knows stays Learned")
        self.assertEqual(lib["Sump"]["kind"], "Map")
        self.assertNotIn("Gone", lib)


class UpdateBox(unittest.TestCase):
    NOTES = ("> ### Coming from 2.x? Download this one by hand, once.\n> The project moved.\n>\n> **Why update:** 3.0.\n\n"
             "## What's new in 3.4.5\n\n### Boss Ledger\n- **Added** the page.\n")

    def test_new_notes_first_and_no_raw_marks(self):
        out = plain_notes(self.NOTES)
        self.assertEqual(out, "Boss Ledger:\n• Added the page.")
        for mark in (">", "#", "**", "Coming from 2.x"):
            self.assertNotIn(mark, out)


if __name__ == "__main__":
    unittest.main()
