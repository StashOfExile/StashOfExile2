"""A153, 24 Dec 2026, owner: every mod keeps its own row on the price check, and an added-up value stands only in the
pseudo rows. Pandemonium Finger has a crafted Rarity suffix, Foe Knot a normal one, Vengeance Contraption two
Physical Damage prefixes. All three are real copies.

    python3 tests/run_each.py test_a153_rows"""
import os
import re
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-a153-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import engine as EN, gear, trade  # noqa: E402

RARITY = "stat_3917489142"
FIX = os.path.join(ROOT, "tests", "fixtures")


def item(name):
    with open(os.path.join(FIX, name + ".txt"), encoding="utf-8") as f:
        return gear.parse_gear(f.read())


def rows(it, word, kind=None):
    return [m for m in it["mods"] if word in m["text"] and (kind is None or m["kind"] == kind)]


def searched(it, ticks=()):
    """What one press searches for the item: {id: Min}, with these rows ticked by hand too."""
    rec = {"item": it, "ov": {trade.ov_key(m): "normal" for m in ticks}}
    must = [m for m in it["mods"] if m.get("sid") and trade.mod_impact(rec, m) != "ignore"]
    EN.one_stat_once(must, [])
    q = gear.build_query(it, must, [], 0, {id(m): {"min": m["value"]} for m in must})
    return {f["id"]: f["value"]["min"] for g in q["stats"] for f in g["filters"] if f.get("value")}


class Rows(unittest.TestCase):
    def test_pandemonium_finger(self):
        it = item("a153_pandemonium")
        self.assertEqual([(m["kind"], m["value"]) for m in rows(it, "Rarity")],
                         [("Prefix", 19), ("Suffix", 17), ("Total", 36)] if it["mods"][0]["kind"] != "Total" else
                         [("Total", 36), ("Prefix", 19), ("Suffix", 17)])
        total = rows(it, "Rarity", "Total")[0]
        self.assertEqual(total["shown"], "36% total increased Rarity of Items found  (19 + 17)")
        self.assertEqual(total["group"], "pseudo")
        got = searched(it)
        self.assertEqual(got["explicit." + RARITY], 36)
        self.assertNotIn("crafted." + RARITY, got)

    def test_the_crafted_one_ticked_too_is_searched_as_crafted(self):
        it = item("a153_pandemonium")
        got = searched(it, rows(it, "Rarity", "Suffix"))
        self.assertEqual((got["explicit." + RARITY], got["crafted." + RARITY]), (36, 17))

    def test_foe_knot(self):
        it = item("a153_foe_knot")
        self.assertEqual({(m["kind"], m["value"], m["tier"]) for m in rows(it, "Rarity")},
                         {("Prefix", 14, "2"), ("Suffix", 18, "1"), ("Total", 32, None)})
        self.assertEqual(searched(it)["explicit." + RARITY], 32)
        self.assertEqual(searched(it, rows(it, "Rarity", "Prefix"))["explicit." + RARITY], 32, "never 14 on top of 32")

    def test_trap_weapon(self):
        it = item("a152_trap")
        self.assertEqual([m["value"] for m in rows(it, "Physical Damage", "Prefix")], [20, 64])
        self.assertEqual([m["shown"] for m in rows(it, "Physical Damage", "Total")],
                         ["84% total increased Physical Damage  (20 + 64)"])

    def test_a_hybrid_counts_as_one_mod(self):
        from soe2.core.modifiable import mod_count
        self.assertEqual(mod_count(item("a152_trap")["mods"]), "4 mods")
        self.assertEqual(mod_count(item("a153_pandemonium")["mods"]), "6 mods, 1 crafted")

    def test_a_tick_lands_on_one_row(self):
        """The first B-2 report: "bugs out when you try to correct it". Both rows shared one tick."""
        for name in ("a153_pandemonium", "a153_foe_knot"):
            it = item(name)
            keys = [trade.ov_key(m) for m in rows(it, "Rarity")]
            self.assertEqual(len(set(keys)), 3, keys)
            rec = {"item": it, "ov": {trade.ov_key(rows(it, "Rarity", "Suffix")[0]): "high"}}
            self.assertEqual(trade.mod_impact(rec, rows(it, "Rarity", "Prefix")[0]), "ignore")


class TotalWords(unittest.TestCase):
    def test_words(self):
        for a, b, v, want in (
                ("10% increased Rarity of Items found", "5% reduced Rarity of Items found", 5, "5% total increased Rarity of Items found"),
                ("4% increased Rarity of Items found", "9% reduced Rarity of Items found", -5, "5% total reduced Rarity of Items found"),
                ("2% increased Spell Damage per 100 maximum Mana", "3% increased Spell Damage per 100 maximum Mana", 5,
                 "5% total increased Spell Damage per 100 maximum Mana"),
                ("Adds 8 to 11 Cold Damage", "Adds 5 to 10 Cold Damage", 17, "Total: Adds 13 to 21 Cold Damage"),
                ("+29 to maximum Mana", "+81 to maximum Mana", 110, "+110 total to maximum Mana")):
            cols = [[float(x) for x in gear._ANY_NUM.findall(w)] for w in (a, b)]
            self.assertEqual(gear._total_words([a, b], cols, v), want)


class Compare(unittest.TestCase):
    def test_two_of_yours_match_the_sites_one_line(self):
        from soe2.youritem import mark_mods, shapes
        mine = shapes(None, {"item": item("a153_foe_knot")})
        _out, missing, _n = mark_mods([("S2", "28% increased Rarity of Items found", "explicit")], mine)
        self.assertEqual([m for m in missing if "Rarity" in m[1]], [])
        mine = shapes(None, {"item": item("a153_pandemonium")})
        _out, missing, _n = mark_mods([("C", "18% increased Rarity of Items found", "crafted")], mine)
        self.assertEqual(len([m for m in missing if "Rarity" in m[1]]), 1, "a crafted one alone is one of your two")


class EveryItem(unittest.TestCase):
    """Every item copy the tests have, all kinds: a mod line is a row of its own, with the item's own number."""
    HEAD = re.compile(r"^\{ .*?(Prefix|Suffix) Modifier")

    def test_no_two_mods_share_a_row(self):
        copies = []
        for name in sorted(os.listdir(FIX)):
            if name.endswith(".txt"):
                with open(os.path.join(FIX, name), encoding="utf-8", errors="replace") as f:
                    text = f.read()
                for block in re.split(r"^=== .*$", text, flags=re.M):
                    if "Item Class:" in block and "Modifier" in block:
                        copies.append((name, block[block.index("Item Class:"):]))
        seen, kinds = 0, set()
        for name, block in copies:
            try:
                it = gear.parse_gear(block)
            except Exception:
                it = None
            if not it:
                continue
            lines, on = [], False
            for ln in (x.strip() for x in block.split("\n")):
                if ln.startswith("{"):
                    on = bool(self.HEAD.match(ln))
                elif not ln or ln.startswith("---"):
                    on = False
                elif on and not ln.startswith("("):
                    lines.append(ln)
            got = [m for m in it["mods"] if m["kind"] in ("Prefix", "Suffix")]
            if not lines or not got:
                continue
            seen += 1
            kinds.add(it["class"])
            with self.subTest(name, item=it["name"]):
                for m in got:
                    self.assertIsNone(m.get("parts"))
                    self.assertNotRegex(str(m["shown"]), r"\(-?[\d.]+ \+ ")
                self.assertEqual(len({(m["mid"], m["text"]) for m in got}), len(got))
        self.assertGreater(seen, 60)
        self.assertGreater(len(kinds), 12, kinds)


if __name__ == "__main__":
    unittest.main()
