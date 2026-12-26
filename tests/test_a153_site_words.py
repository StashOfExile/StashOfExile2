"""A153, 24 Dec 2026, owner: "Not on trade site" stood on mods the trade site lists. A skill's own level mod had the
stat's id without the skill, a mod over several lines had no id on any line, and a "-#" wording never matched.
The wordings and ids below are the site's own.

    python3 tests/run_each.py test_a153_site_words"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-a153w-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import gear, trade  # noqa: E402

LEVEL = "explicit.stat_448592698"
TABLE = {
    "+# to level of all tornado shot skills": {"explicit": LEVEL + "|44"},
    "+# to level of all berserk skills": {"explicit": LEVEL + "|12"},
    "+#% of armour also applies to lightning damage": {"explicit": "explicit.stat_2134207902"},
    "#% of armour also applies to lightning damage": {"rune": "rune.stat_2200571612"},
    "#% chance to inflict bleeding on hit": {"explicit": "explicit.stat_1519615863"},
    "-# second to base energy shield recharge delay": {"explicit": "explicit.stat_4231559485"},
    "#% more ignite duration": {"implicit": "implicit.stat_586872261"},
    "gain # explosive rhythm every # time you use a grenade skill remove all explosive rhythm on reaching # to gain "
    "explosive fervour for # seconds": {"explicit": "explicit.stat_4128965096"},
    "spells fire # additional projectiles spells fire projectiles in a circle": {"explicit": "explicit.stat_1013492127"},
    "#% increased movement speed": {"explicit": "explicit.stat_2250533757", "crafted": "crafted.stat_2250533757",
                                    "fractured": "fractured.stat_2250533757"},
    "# to maximum life": {"explicit": "explicit.stat_3299347043"},
}


def read(*lines, head="{ Unique Modifier }", rarity="Unique"):
    return gear.parse_gear(f"Item Class: Rings\nRarity: {rarity}\nTest Name\nGold Ring\n--------\nItem Level: 80\n--------\n"
                           + "\n".join(f"{head}\n{ln}" for ln in lines) + "\n")["mods"]


class SiteWords(unittest.TestCase):
    def setUp(self):
        old = [dict(d) for d in (trade.SIDTEXT, trade.TEXT2SID, trade.SITE_IDS)]
        trade.build_sidtext(TABLE)

        def back():
            for d, was in zip((trade.SIDTEXT, trade.TEXT2SID, trade.SITE_IDS), old):
                d.clear()
                d.update(was)
        self.addCleanup(back)

    def listed(self, m):
        return any(i in trade.SIDTEXT for i in m["ids"]) and gear.search_sid(m) in trade.SIDTEXT

    def test_a_skills_own_level_mod(self):
        for line, sid in (("+3 to Level of all Tornado Shot Skills", "|44"), ("+2 to Level of all Berserk Skills", "|12")):
            m = read(line)[0]
            self.assertEqual((m["sid"], gear.search_sid(m), m["value"]), (LEVEL + sid, LEVEL + sid, float(line[1])))

    def test_the_sites_own_kind_comes_first(self):
        for line, sid in (("+11% of Armour also applies to Lightning Damage", "explicit.stat_2134207902"),
                          ("20% chance to inflict Bleeding on Hit", "explicit.stat_1519615863")):
            self.assertEqual(read(line)[0]["sid"], sid)
        self.assertEqual(read("20% more Ignite Duration", head="{ Implicit Modifier }")[0]["sid"], "implicit.stat_586872261")

    def test_a_minus_the_site_writes_itself(self):
        m = read("-0.5 second to base Energy Shield Recharge delay")[0]
        self.assertEqual((m["sid"], m["value"]), ("explicit.stat_4231559485", .5))

    def test_a_reduced_the_site_writes_itself(self):
        from soe2.mods import vfilter
        m = read("20% reduced Flask Charges used", rarity="Rare", head='{ Suffix Modifier "of the Test" (Tier: 1) }')[0]
        self.assertEqual((m["value"], list(vfilter(m))), (20, ["min"]))
        m = read("20% reduced Movement Speed", rarity="Rare", head='{ Suffix Modifier "of the Test" (Tier: 1) }')[0]
        self.assertEqual((m["value"], list(vfilter(m))), (-20, ["max"]), "the site lists only increased")

    def test_a_mod_over_several_lines(self):
        a, b = read("Gain 1 Explosive Rhythm every 2 time you use a Grenade Skill\n"
                    "Remove all Explosive Rhythm on reaching 10 to gain Explosive Fervour for 10 Seconds")
        self.assertEqual((a["sid"], a["novalue"], b["sid"]), ("explicit.stat_4128965096", True, "explicit.stat_4128965096"))
        self.assertTrue(self.listed(a) and self.listed(b))
        self.assertIsNone(b["auto"], "searched once, by its first line")
        a, b = read("Spells fire 4 additional Projectiles\nSpells fire Projectiles in a circle")
        self.assertEqual((a["sid"], a["value"], a["novalue"]), ("explicit.stat_1013492127", 4, False))

    def test_an_item_read_before_the_list_was_there(self):
        """relink gives it what a read with the list gives."""
        lines = ("+3 to Level of all Tornado Shot Skills", "-0.5 second to base Energy Shield Recharge delay",
                 "Gain 1 Explosive Rhythm every 2 time you use a Grenade Skill\n"
                 "Remove all Explosive Rhythm on reaching 10 to gain Explosive Fervour for 10 Seconds")
        want = [(m["sid"], m["value"], bool(m.get("joined"))) for m in read(*lines)]
        for d in (trade.SIDTEXT, trade.TEXT2SID, trade.SITE_IDS):
            d.clear()
        mods = read(*lines)
        trade.build_sidtext(TABLE)
        for _twice in range(2):
            gear.relink({"rarity": "Unique", "mods": mods})
            self.assertEqual([(m["sid"], m["value"], bool(m.get("joined"))) for m in mods], want)

    def test_a_mods_second_line_is_never_searched(self):
        from soe2.engine import one_stat_once
        must = read("Spells fire 4 additional Projectiles\nSpells fire Projectiles in a circle")
        one_stat_once(must, [])
        self.assertEqual([m["value"] for m in must], [4])

    def test_a_crafted_or_fractured_one_keeps_both_ids(self):
        for kind, tag in (("Crafted", "crafted"), ("Fractured", "fractured")):
            m = read("20% increased Movement Speed", rarity="Rare",
                     head='{ %s Prefix Modifier "Sprinter\'s" (Tier: 3) }' % kind)[0]
            self.assertEqual({i.split(".")[0] for i in m["ids"]}, {"explicit", tag}, m["ids"])


if __name__ == "__main__":
    unittest.main()
