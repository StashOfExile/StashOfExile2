"""A152, 24 Dec 2026: three items that would not price, each a real copy.

Ring: a Rarity prefix and a crafted Rarity suffix. The price check left the crafted one out of the search. Its total
is searched since r238 (tests/test_a153_rows.py).
Trap: every mod is low tier, so none is ticked, and the price check stopped before its search.
Pale Sovereign's Demand, also B-10: the game writes "(...)" after each affinity, so none was found on the site's list.

    python3 tests/run_each.py test_a152_items"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-a152-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import engine as EN, gear, trade  # noqa: E402

RARITY = "stat_3917489142"
# ids and wordings as the trade site's own mod list had them on 24 Dec 2026
TABLE = {
    "#% increased rarity of items found": {g: f"{g}.{RARITY}" for g in ("explicit", "crafted", "fractured")},
    "adds # to # lightning damage to attacks": {"explicit": "explicit.stat_1754445556"},
    "# to maximum life": {"explicit": "explicit.stat_3299347043"},
    "#% to chaos resistance": {"explicit": "explicit.stat_2923486259", "desecrated": "desecrated.stat_2923486259"},
    "+#% total elemental resistance": {"pseudo": "pseudo.pseudo_total_elemental_resistance"},
    "#% increased physical damage": {"explicit": "explicit.stat_1509134228"},
    "# to accuracy rating": {"explicit": "explicit.stat_691932474"},
    "adds # to # cold damage": {"explicit": "explicit.stat_1037193709"},
    "#% to critical damage bonus": {"explicit": "explicit.stat_2694482655"},
    "grants lesser fulmination affinity": {"explicit": "explicit.stat_1867001943|3"},
    "grants moderate skulking affinity": {"explicit": "explicit.stat_3850797892|34"},
    "grants greater fulmination affinity": {"explicit": "explicit.stat_2541588780|3"},
}


def price(name, swap=("", ""), ov=None, src="pc", tier=None):
    """The price check's own path with the network left out -> (the record, the searches sent)."""
    with open(os.path.join(ROOT, "tests", "fixtures", f"a152_{name}.txt"), encoding="utf-8") as f:
        text = f.read().replace(*swap)
    trade.build_sidtext(TABLE)
    e = EN.Engine.__new__(EN.Engine)
    e.table, e.logged_unmatched = TABLE, set()
    e._valid_ids = lambda: {i for v in TABLE.values() for i in v.values()}
    e._turn = lambda rec: None
    e._stage = lambda *a, **k: {"name": a[1], "qid": a[5], "n": 0, "est": None, "prices": [], "total": 0}
    sent = []

    def search(_league, q):
        sent.append(q)
        return 0, [], "abc123"
    rec = {"item": gear.parse_gear(text), "text": text, "state": "queued", "src": src}
    e.resolve_rec(rec)
    if tier:                                             # one mod is a good one, and you untick it
        good = next(m for m in rec["item"]["mods"] if m["text"].startswith(tier))
        good.pop("auto", None)
        good.pop("low_tier", None)
        rec["ov"] = {trade.ov_key(good): "ignore"}
    if ov:
        rec["ov"] = {trade.ov_key(m): ov for m in rec["item"]["mods"]}
    with mock.patch.object(gear, "run_search", search), mock.patch.dict(EN.SETTINGS, {"league": "Standard"}):
        e._price_rec(rec, lambda: None)
    return rec, sent


def filters(q):
    return {f["id"]: (f.get("value") or {}).get("min") for g in q["stats"] for f in g["filters"]}


class Ring(unittest.TestCase):
    def test_the_two_rarity_mods_are_searched_as_their_total(self):
        _rec, sent = price("ring")
        self.assertEqual(len(sent), 1)
        got = filters(sent[0])
        self.assertEqual(got["explicit." + RARITY], 31, "34 in all, a tenth looser")
        self.assertNotIn("crafted." + RARITY, got)

    def test_no_second_crafted_mod_no_change(self):
        _rec, sent = price("ring", ("{ Prefix Modifier \"Hoarder's\" (Tier: 1) }\n18(16-19)% increased Rarity of Items "
                                    "found\n", ""))
        self.assertIn("explicit." + RARITY, filters(sent[0]))
        self.assertNotIn("crafted." + RARITY, filters(sent[0]))


class Trap(unittest.TestCase):
    def test_low_mods_search_the_base(self):
        rec, sent = price("trap")
        self.assertEqual(len(sent), 1, rec.get("label"))
        self.assertEqual(sent[0]["type"], "Clay Trap")
        self.assertEqual(filters(sent[0]), {})
        self.assertEqual(rec["qid"], "abc123", "Trade Site has a search to open")

    def test_ticked_mods_are_searched(self):
        _rec, sent = price("trap", ov="high")
        self.assertIn("explicit.stat_1509134228", filters(sent[0]))

    def test_a_good_mod_you_unticked_is_not_priced_as_the_base(self):
        rec, sent = price("trap", tier="+31")
        self.assertEqual(sent, [])
        self.assertEqual(rec["label"], "nothing ticked to search on")

    def test_bulk_pricing_sends_no_new_search(self):
        rec, _sent = price("trap")
        self.assertTrue(EN.low_only(rec))
        self.assertFalse(EN.low_only(dict(rec, src="manual")))

    def test_a_mod_the_site_does_not_list_still_stops(self):
        rec, sent = price("trap", ("Adds 8(5-8) to 11(8-13) Cold Damage", "Nobody Knows This Mod"))
        self.assertEqual(sent, [], "the base alone would mislead")
        self.assertIn("1 mods not on the trade site", rec["label"])


class Jewel(unittest.TestCase):
    def test_every_affinity_is_searched(self):
        rec, sent = price("jewel")
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["name"], "Pale Sovereign's Demand")
        self.assertEqual(set(filters(sent[0])), {"explicit.stat_1867001943|3", "explicit.stat_3850797892|34",
                                                 "explicit.stat_2541588780|3"})
        self.assertFalse([m["text"] for m in rec["item"]["mods"] if "(" in m["text"]], "no (...) on the card")

    def test_a_timeless_jewels_seed_keeps_its_number(self):
        m = {"text": "Glorifying 4821 defilements", "kind": "Explicit", "sid": "explicit.stat_3418580811|21", "value": 4821.0}
        EN.pick_choices({"rarity": "Unique", "mods": [m]})
        self.assertNotIn("option", m)

    def test_unticked_affinities_leave_the_name(self):
        _rec, sent = price("jewel", ov="ignore")
        self.assertEqual(filters(sent[0]), {})
        self.assertEqual(sent[0]["name"], "Pale Sovereign's Demand")


if __name__ == "__main__":
    unittest.main()
