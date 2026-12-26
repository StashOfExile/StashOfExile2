"""A158 1 to 3: one ladder picks how the trade site is asked for each mod. A test per step and per past bug."""
import types
import unittest
from unittest import mock

from soe2 import gear, mods, trade
from soe2.core import searchforms as F

LEVEL = "explicit.stat_448592698"
KILL, KILL_JEWEL = "stat_1030153674", "stat_1604736568"
TABLE = {
    "recover #% of maximum mana on kill": {"explicit": f"explicit.{KILL}", "rune": f"rune.{KILL}"},
    "recover #% of maximum mana on kill (jewel)": {"explicit": f"explicit.{KILL_JEWEL}", "fractured": f"fractured.{KILL_JEWEL}"},
    "+# to level of all tornado shot skills": {"explicit": LEVEL + "|44"},
    "#% increased rarity of items found": {"explicit": "explicit.stat_3917489142"},
    "#% increased attack speed": {"explicit": "explicit.stat_681332047"},
    "#% increased attack speed (local)": {"explicit": "explicit.stat_210067635"},
    "#% increased gold found in map (gold piles)": {"explicit": "explicit.stat_1276056105"},
    "forgemark (weapons)": {"explicit": "explicit.stat_1"}, "forgemark (armour)": {"explicit": "explicit.stat_2"},
    "a mod only runes have": {"rune": "rune.stat_3"},
    "#% total elemental resistance": {"pseudo": "pseudo.pseudo_total_elemental_resistance"},
}
VALID = {i for g in TABLE.values() for i in g.values()}


def mod(text, *ids, kind="Suffix", **kw):
    return dict({"text": text, "shown": text, "kind": kind, "group": "explicit", "sid": ids[0] if ids else None, "ids": list(ids),
                 "option": None, "value": 1.0, "lo": None, "hi": None}, **kw)


class Ladder(unittest.TestCase):
    def setUp(self):
        old = [dict(d) for d in (trade.SIDTEXT, trade.TEXT2SID, trade.SITE_IDS)]
        trade.build_sidtext(TABLE)

        def back():
            for d, was in zip((trade.SIDTEXT, trade.TEXT2SID, trade.SITE_IDS), old):
                d.clear()
                d.update(was)
        self.addCleanup(back)

    def pick(self, m, cls="ring"):
        return F.pick(m, {"gclass": cls}, VALID)[:2]

    def test_b13_a_jewels_mana_on_kill_is_its_own_stat(self):
        both = (f"explicit.{KILL}", f"explicit.{KILL_JEWEL}")
        self.assertEqual(self.pick(mod("Recover 2% of maximum Mana on Kill", *both), "jewel"), (F.EXACT, [both[1]]))
        self.assertEqual(self.pick(mod("Recover 2% of maximum Mana on Kill", *both), "ring")[0], F.COUNT)
        self.assertEqual(F.item_word({"class": "Jewel"}), "jewel", "the jewel reader's own word for the item")

    def test_b13_the_jewel_reader(self):
        from soe2 import engine
        e = types.SimpleNamespace(table=TABLE, newer_list=lambda: False, log_unmatched=lambda *a: None)
        it = mods.parse_item("Item Class: Jewels\nRarity: Rare\nDread Prism\nSapphire\n--------\nItem Level: 81\n--------\n"
                             '{ Suffix Modifier "of Enlightenment" (Tier: 1) }\nRecover 2(1-2)% of maximum Mana on Kill\n')
        engine.Engine.resolve_rec(e, {"item": it})
        self.assertEqual(it["mods"][0]["sid"], f"explicit.{KILL_JEWEL}")
        self.assertIn("recover #% of maximum mana on kill", trade.acceptable_texts(it["mods"][0]["sid"]))

    def test_a_skills_level_is_one_choice(self):
        m = mod("+3 to Level of all Tornado Shot Skills", LEVEL + "|44")
        self.assertEqual(self.pick(m), (F.CHOICE, [LEVEL + "|44"]))

    def test_a_kind_of_items_own_word(self):
        self.assertEqual(self.pick(mod("Forgemark"), "bow"), (F.EXACT, ["explicit.stat_1"]))
        self.assertEqual(self.pick(mod("Forgemark"), "gloves"), (F.EXACT, ["explicit.stat_2"]))

    def test_one_wording_two_stats_is_a_count(self):
        ids = ["explicit.stat_210067635", "explicit.stat_681332047"]
        self.assertEqual(self.pick(mod("14% increased Attack Speed", *ids), "bow"), (F.COUNT, ids))
        with mock.patch.dict(mods.DUPS, clear=True):
            seen = trade.built_by(lambda: trade.search_ids("X", "Sapphire", [trade._flt(mod("a", *ids, search_ids=ids))], None))
        self.assertEqual(seen["stats"], [{"type": "count", "value": {"min": 1}, "filters": [{"id": i, "value": {"min": 1.0}} for i in ids]}])

    def test_two_mods_of_one_stat_are_one_total(self):
        rarity = "explicit.stat_3917489142"
        fs = [{"id": rarity, "value": {"min": 18}}, {"id": rarity, "value": {"min": 10}}]
        q = trade.built_by(lambda: trade.search_ids("X", "Sapphire", fs, None))
        self.assertEqual(q["stats"][0]["filters"], [{"id": rarity, "value": {"min": 28}}])
        ms = [mod("18% increased Rarity of Items found", rarity, mid=n, covered=None, note=None, shown=f"{v}% increased Rarity of Items found",
                  value=v) for n, v in ((0, 18.0), (1, 10.0))]
        t = gear.same_stat_totals(ms)[0]
        self.assertEqual(self.pick(t), (F.TOTAL, [rarity]))

    def test_the_sites_own_total_stands_in(self):
        m = mod("+20% to Cold Resistance", "explicit.gone", ref="#% to Cold Resistance")
        with mock.patch.object(gear, "_pseudo_id", lambda ref: "pseudo.pseudo_total_elemental_resistance" if "Elemental" in ref else None):
            self.assertEqual(self.pick(m), (F.PSEUDO, ["pseudo.pseudo_total_elemental_resistance"]))

    def test_the_one_wording_with_a_word_in_brackets(self):
        self.assertEqual(self.pick(mod("27% increased Gold found in Map")), (F.EXACT, ["explicit.stat_1276056105"]))

    def test_listed_under_another_kind_only(self):
        self.assertEqual(self.pick(mod("A mod only runes have", "explicit.stat_3")), (F.COUNT, ["rune.stat_3"]))

    def test_none_is_left_out_and_named(self):
        m = mod("Some mod nobody lists", "explicit.nope")
        self.assertEqual(F.fit(m, {"gclass": "ring"}, VALID), F.NONE)
        self.assertIn("left out", m["note"])
        self.assertEqual(F.left_out({"left_out": ["Some mod nobody lists"]}), "Not on the trade site, ignored: Some mod nobody lists.")
        self.assertEqual(F.left_out({}), "")

    def test_fractured_only_on_a_mod_with_its_own_wording(self):
        m = mod("Recover 2% of maximum Mana on Kill", f"explicit.{KILL}", f"explicit.{KILL_JEWEL}")
        F.fit(m, {"gclass": "jewel"}, VALID)
        self.assertEqual(F.only_as(m, "fractured", VALID), [f"fractured.{KILL_JEWEL}"])
        self.assertEqual(F.only_as(m, "desecrated", VALID), [])

    def test_a_total_the_site_no_longer_lists_is_left_out(self):
        m = mod("5% increased nothing", "explicit.stat_9", same_stat=True)
        self.assertEqual(self.pick(m), (F.NONE, []))

    def test_no_list_yet_keeps_every_mod(self):
        self.assertEqual(F.pick(mod("x", "explicit.a", "explicit.b"), {"gclass": "ring"}, set())[:2], (F.EXACT, ["explicit.a", "explicit.b"]))


if __name__ == "__main__":
    unittest.main()
