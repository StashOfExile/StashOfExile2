"""B-7, 24 Dec 2026: a trap weapon could not be price checked. Every trap base grants Shrapnel Trap, written with no
level, and the trade site has no stat for it, so the price check stopped before its search and Trade Site had
nothing to open. A skill with no level comes with the base. One with a level still asks for a look by hand."""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-b7-test-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import engine as EN, gear  # noqa: E402


def copies(cls):
    with open(os.path.join(ROOT, "tests", "fixtures", "items_1_0_real.txt"), encoding="utf-8") as f:
        blocks = [b.partition("\n")[2] for b in f.read().split("=== ")[1:]]
    return [b for b in blocks if b.startswith("Item Class: " + cls)]


def price(item):
    """The price check's own path with the network left out -> (the record, the searches sent)."""
    e = EN.Engine.__new__(EN.Engine)
    e.table = {}
    e._valid_ids = lambda: set()
    e._turn = lambda rec: None
    e._stage = lambda *a, **k: {"name": a[1], "qid": a[5], "n": 0, "est": None, "prices": [], "total": 0}
    sent = []

    def search(_league, q):
        sent.append(q)
        return 0, [], "abc123"
    rec = {"item": item, "text": "", "state": "queued", "src": "fav"}
    with mock.patch.object(gear, "run_search", search), mock.patch.dict(EN.SETTINGS, {"league": "Standard"}):
        e._price_rec(rec, lambda: None)
    return rec, sent


class TrapSearch(unittest.TestCase):
    def test_every_trap_copy_is_searched_once_and_opens(self):
        traps = [t for t in copies("Traps") if "Grants Skill: Shrapnel Trap" in t]
        self.assertGreaterEqual(len(traps), 5)
        for text in traps:
            with self.subTest(text.splitlines()[2]):
                rec, sent = price(gear.parse_gear(text))
                self.assertEqual(len(sent), 1, rec.get("manual_why"))
                self.assertEqual(rec["qid"], "abc123", "Trade Site has a search to open")

    def test_a_leveled_skill_the_site_does_not_list_still_stops(self):
        text = copies("Traps")[0].replace("Grants Skill: Shrapnel Trap", "Grants Skill: Level 12 Nobody Knows This")
        rec, sent = price(gear.parse_gear(text))
        self.assertEqual(sent, [])
        self.assertIn("Nobody Knows This", rec["manual_why"])


if __name__ == "__main__":
    unittest.main()
