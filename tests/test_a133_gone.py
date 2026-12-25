"""A133, Worm, 22 Dec 2026: "Some support gems were changed, some were removed for 1.0 ... why are they in game search".

  * tools/gem_off.py tells a retired support gem from a current one, and follows a game id to its new name
  * Game Search marks what is gone Removed, lists it under Removed in, and never with the current ones
  * a renamed thing shows once, under its new name, and its old name still finds it
  * the daily job counts only what went missing in that run, and tools/gone_watch.py tells Worm

    python3.12 -m unittest tests.test_a133_gone"""
import copy
import json
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-a133-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_searchdata as BS  # noqa: E402
import gem_off as G  # noqa: E402
import gone_watch  # noqa: E402
import update_game_data as U  # noqa: E402
from soe2 import gamecards, gamesearch, gamesnap  # noqa: E402
from soe2.core import gs_sections, gs_tree as GT, removed as RM  # noqa: E402

SG = "Support Gems"


def gem(name, level=0, kind="support", lineage=False, types=None):
    return {"base_item": {"display_name": name}, "gem_type": kind, "crafting_level": level, "crafting_types": types,
            "is_lineage": lineage}


GEMS = {"a": gem("Bleed I"), "b": gem("Pin", 1), "c": gem("Kaom's Madness", lineage=True), "d": gem("Pen"),
        "e": gem("Pen", 2), "f": gem("Punch", kind="active"), "g": gem("[DNT] X"), "h": gem("Brand New"),
        "i": gem("Hoarfrost"), "j": gem("Old One")}


class Data(unittest.TestCase):
    def test_which_supports_are_dead(self):
        self.assertEqual(G.dead(GEMS), {"Bleed I", "Brand New", "Hoarfrost", "Old One"},
                         "not a craftable one, a lineage, a name another gem still has, a skill or a developer's")

    def test_the_record_carries_on(self):
        old = {"rows": [["Bleed I", SG, "", "", ""], ["Old One", SG, "", "", ""], ["Pin", SG, "", "", ""]],
               "gone": {f"Old One|{SG}": "0.3.0"}}
        start = {"off": {"Hoarfrost": "", "Old One": "0.3.0"}}
        got = G.carry(GEMS, old, start, "1.0.0.9")
        self.assertEqual(got, {"off": {"Bleed I": "1.0.0.9", "Hoarfrost": "", "Old One": "0.3.0"}, "unsure": ["Brand New"]})
        again = G.carry(GEMS, {"rows": [["Brand New", SG, "", "", ""]], "gone": {}, **got}, start, "1.1.0")
        self.assertEqual(again, got, "the next run says the same")
        back = dict(GEMS, a=gem("Bleed I", 3))
        self.assertNotIn("Bleed I", G.carry(back, {**old, **got}, start, "1.2.0")["off"], "a gem that comes back is back")

    def test_an_id_with_a_new_name_is_a_rename(self):
        was = {"1": f"Pin I|{SG}", "2": f"Cold Pen|{SG}", "3": f"Fire Pen|{SG}", "4": f"Same|{SG}", "5": "Swap|Armour"}
        now = {"1": f"Pin|{SG}", "2": f"Pen|{SG}", "3": f"Pen|{SG}", "4": f"Same|{SG}", "5": "Other|Armour", "6": "Swap|Armour"}
        self.assertEqual(G.renamed(was, now), {f"Pin I|{SG}": "Pin", f"Cold Pen|{SG}": "Pen", f"Fire Pen|{SG}": "Pen"},
                         "a name another thing took over is not gone")
        self.assertEqual(G.renamed({}, now, {f"Pin I|{SG}": "Pin", "Swap|Armour": "x"}), {f"Pin I|{SG}": "Pin"})

    def test_the_seed_holds_the_patch_notes_list(self):
        """Names from GGG's 1.0.0 notes, "can no longer be obtained": the data's own mark finds every one."""
        off = G.seed()["off"]
        for n in ("Admixture", "Barbs III", "Bleed I", "Bleed II", "Bleed III", "Bleed IV", "Blindside", "Bounty II",
                  "Catharsis", "Commiserate", "Crackling Barrier", "Excise", "Execrate", "Fire Penetration II", "Incision",
                  "Overreach", "Persistent Ground III", "Pin II", "Pin III", "Pinpoint Critical", "Poison I", "Poison II",
                  "Poison III", "Practical Magic II", "Reinforced Totems I", "Reinforced Totems II", "Remnant Potency III",
                  "Rending Apex", "Syzygy", "Upwelling I", "Upwelling II", "Urgent Totems III", "Volatility"):
            self.assertEqual(off.get(n), "1.0.0", n)

    def test_ggg_renames_match_the_ids(self):
        ren = {k.split("|")[0]: v for k, v in G.seed()["renamed"].items()}
        wrong = {a: (b, ren.get(a)) for a, b in RM.RENAMES["1.0"].items() if ren.get(a) != b}
        self.assertEqual(wrong, {"Elemental Armament III": ("Elemental Conflux", "Elemental Confluence")},
                         "one name in GGG's list differs from the game's own; the game's wins")


class Job(unittest.TestCase):
    OLD = {"rows": [["Bleed I", SG, "", "", "t"], ["Hoarfrost", SG, "", "", "t"], ["Pin I", SG, "", "", "t"],
                    ["Long Gone", "Weapons", "", "", "t"]], "gone": {"Long Gone|Weapons": "0.5"}}
    NEW = {"rows": [["Pin", SG, "", "", "t"]], "off": {"Bleed I": "1.0.0", "Hoarfrost": ""},
           "renamed": {f"Pin I|{SG}": "Pin"}}

    def test_only_what_is_new_counts(self):
        new = copy.deepcopy(self.NEW)
        kept = U.keep_missing("searchdata.json", self.OLD, new, "1.0.0.9", U.never_had(new))
        self.assertEqual(sorted(kept), [f"Bleed I|{SG}", f"Pin I|{SG}"], "a mark from an earlier run is not news")
        self.assertEqual(new["gone"], {f"Bleed I|{SG}": "1.0.0", f"Pin I|{SG}": "1.0.0.9", "Long Gone|Weapons": "0.5"})
        self.assertNotIn("Hoarfrost", [r[0] for r in new["rows"]], "players never had it")
        nxt = copy.deepcopy(self.NEW)
        self.assertEqual(U.keep_missing("searchdata.json", new, nxt, "1.0.1", U.never_had(nxt)), [], "the next day is quiet")
        self.assertEqual(nxt["gone"], new["gone"])

    def test_a_gem_whose_words_are_missing_is_not_gone(self):
        old = {"rows": [["Cast on Death", "Spirit Gems", "", "", "words"]], "gone": {"Cast on Death|Spirit Gems": "0.5"}}
        new = {"rows": [], "blank": ["Cast on Death|Spirit Gems"]}
        self.assertEqual(U.keep_missing("searchdata.json", old, new, "1.0.0"), [])
        self.assertFalse(new.get("gone"))
        self.assertEqual(len(new["rows"]), 1)

    def test_marked_items_of_the_other_files_are_not_news(self):
        old = {"bases": {"A": {"gone": "0.5"}, "B": {}}}
        self.assertEqual(U.keep_missing("gamedata.json", old, {"bases": {}}, "1.0"), ["B"])

    def test_the_alert(self):
        lines = U.left_lines("searchdata.json", self.NEW, [f"Bleed I|{SG}", f"Pin I|{SG}"])
        text = gone_watch.alert("- searchdata.json: ...\n" + "\n".join(lines))
        self.assertIn("No longer in the game files: 1\n- Bleed I, Support Gems", text)
        self.assertIn("Renamed: 1\n- Pin I is now Pin", text)
        self.assertEqual(gone_watch.alert("- searchdata.json: 5 → 5 items. 0 new, 0 kept though not in the new files."), "")
        many = gone_watch.alert("\n".join(f"  - GONE x: Item {i}" for i in range(400)))
        self.assertIn("and 385 more", many)
        self.assertLess(len(many), 1900)

    def test_a_full_build_drops_and_records(self):
        from test_searchdata_repoe import FILES
        files = copy.deepcopy(FILES)
        files["skill_gems.json"]["x"] = dict(gem("Bleed I"), tags=["support"])
        files["skill_gems.json"]["Metadata/Items/Gems/SupportGemB"]["crafting_level"] = 1
        root = tempfile.mkdtemp(prefix="a133-root-")
        data = os.path.join(root, "repoe", "data")
        os.makedirs(data)
        os.makedirs(os.path.join(root, "data"))
        for name, d in files.items():
            with open(os.path.join(data, name), "w", encoding="utf-8") as f:
                json.dump(d, f)
        with open(os.path.join(root, "repoe", "version.txt"), "w") as f:
            f.write("1.0.0.9")
        with open(os.path.join(root, "data", "gamedata.json"), "w") as f:
            json.dump({"bases": {}, "currency": {}, "uniques": {}}, f)
        path = os.path.join(root, "data", "searchdata.json")
        with open(path, "w") as f:
            json.dump({"rows": [["Bleed I", SG, "", "", ""], ["Pierce I", SG, "", "", ""]],
                       "ids": {f"Pierce I|{SG}": "Metadata/Items/Gems/SupportGemB"}}, f)
        from unittest import mock
        with mock.patch.object(BS, "ROOT", root):
            self.assertEqual(BS.main(["--repoe", data]), 0)
        with open(path, encoding="utf-8") as f:
            out = json.load(f)
        self.assertEqual(out["off"], {"Bleed I": "1.0.0.9"})
        self.assertEqual(out["renamed"], {f"Pierce I|{SG}": "Pierce"})
        names = [r[0] for r in out["rows"]]
        self.assertIn("Pierce", names)
        self.assertNotIn("Bleed I", names)


class Search(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gamesearch.forget()
        gamesnap.reset()
        cls.rows = gamesearch.load()["rows"]
        cls.addClassCleanup(gamesearch.forget)

    def one(self, name, group=SG):
        got = [r for r in self.rows if r["n"] == name and r["g"] == group]
        self.assertEqual(len(got), 1, name)
        return got[0]

    def test_bleed_and_poison_are_removed(self):
        for n in ("Bleed I", "Bleed IV", "Poison I", "Poison III", "Volatility", "Brutus' Brain", "Catha's Brilliance"):
            r = self.one(n)
            self.assertFalse(GT.in_node(r, SG), n + " is not with the current ones")
            self.assertTrue(GT.in_node(r, "Removed in 1.0"), n)
            card = gamecards.card(r)
            self.assertIn(("removed", "− Removed"), gs_sections.sections(r, card)["marks"], n)
            self.assertIn("Removed in 1.0", card["muted"], n)
            self.assertFalse(r.get("changed_in"), n)

    def test_what_stays_current(self):
        for n in ("Pin", "Deadly Poison I", "Elemental Penetration", "Kaom's Madness"):
            self.assertTrue(GT.in_node(self.one(n), SG), n)
        self.assertTrue(GT.in_node(self.one("Cast on Death", "Spirit Gems"), "Spirit Gems"), "still in the game files")
        self.assertTrue(GT.in_node(self.one("Incision", "Keywords & Mechanics"), "Keywords & Mechanics"),
                        "a keyword of the same name is its own thing")

    def test_other_categories(self):
        for n, g in (("Vision Rune", "Soul Cores & Runes"), ("Omen of Chaotic Rarity", "Currency & Omens"),
                     ("Refutation", "Skill Gems")):
            self.assertFalse(GT.in_node(self.one(n, g), g), n)
            self.assertTrue(GT.in_node(self.one(n, g), "Removed in 1.0"), n)

    def test_no_current_category_holds_a_gone_row(self):
        for r in self.rows:
            if r.get("gone"):
                self.assertFalse([i for i in GT.node_ids(r) if not i.startswith("Removed in ")], r["n"])

    def test_a_renamed_thing_shows_once_under_its_new_name(self):
        for old, new, g in (("Pin I", "Pin", SG), ("Infernoclasp", "Molten Tenet", "Unique Items"),
                            ("Slayer Armour", "Overclad Armour", "Armour"), ("Fire Penetration I", "Elemental Penetration", SG)):
            self.assertFalse([r for r in self.rows if r["n"] == old], old)
            r = self.one(new, g)
            self.assertIn(old, r["was"])
            self.assertIn(r, gamesearch.search(f'"{old}"'), "the old name still finds it")
            card = gamecards.card(r)
            shown = list(card["muted"]) + [w for _k, w in gs_sections.sections(r, card)["marks"]]
            self.assertTrue(any("Renamed from " in x and old in x for x in shown), new)
            self.assertTrue(any(w.startswith("~ Renamed from ") for w in shown), "r229: marked as Compare does")

    def test_kind_removed_finds_them(self):
        names = [r["n"] for r in gamesearch.search('kind:removed kind:"support gem"')]
        self.assertIn("Bleed I", names)
        self.assertNotIn("Pin", names)

    def test_removed_ones_come_last_unless_named(self):
        got = gamesearch.search("bleed")
        first = next(i for i, r in enumerate(got) if r.get("gone"))
        self.assertTrue(all(r.get("gone") for r in got[first:]))
        self.assertGreater(first, 10)
        got = gamesearch.search("Bleed I")
        self.assertLess(next(i for i, r in enumerate(got) if r["n"] == "Bleed I"),
                        next(i for i, r in enumerate(got) if r.get("gone") and r["n"] != "Bleed I"))

    def test_compare_takes_them_for_removed_not_changed(self):
        vs = gamesnap.versions()
        cmp = gamesnap.compare(gamesnap.load("0.5.5.10"), gamesnap.load(vs[-1]))
        self.assertIn("Poison I", cmp["gone_gems"])
        self.assertNotIn("Poison I", cmp["gems"])
        for n in ("Dazing Cry", "Enervation"):               # gone, or never there, before both patches
            self.assertNotIn(n, cmp["gone_gems"])
            self.assertNotIn(n, cmp["gems"])

    def test_nothing_is_left_unsure(self):
        self.assertEqual(gamesearch.load().get("review"), [])


class InTheGame(unittest.TestCase):
    """Worm's Gemcutting window, 1.0, 22 Dec 2026: every support a search for Bleed and for poison offers."""
    SEEN = {"bleed": ("Open Wound", "Bloodthirst", "Concoct I", "Gouge", "Haemocrystals", "Compound Fracture", "Deep Cuts I",
                      "Rip", "Tear", "Blood Reave", "Concoct II", "Deep Cuts II", "Open Wound II"),
            "poison": ("Corrosion", "Escalating Poison", "Bursting Plague", "Deadly Poison I", "Cloud Of Vipers",
                       "Poison Spores", "Deadly Poison II")}
    DROPS = {"Arakaali's Lust", "Tacati's Ire"}                     # lineage supports: they drop, nobody cuts them

    def test_the_same_supports_are_current(self):
        for word, seen in self.SEEN.items():
            rows = gamesearch.search(f"kind:support {word}")
            later = {r["n"] for r in rows if r.get("added") and gamesnap._vkey(r["added"]) >= [1, 0, 1]}    # new after it
            self.assertEqual({r["n"] for r in rows if not r.get("gone")} - self.DROPS - later, set(seen), word)


if __name__ == "__main__":
    unittest.main()
