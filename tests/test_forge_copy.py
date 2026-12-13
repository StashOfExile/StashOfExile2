"""r188 owner, items 16 and 19: copy an item into The Forge. soe2/core/itemfill.py reads a copied item into Make an
Item's mod list and gives Craft Cost Tracker the base type's mod pool and its item view.

    python3.12 -m unittest tests.test_forge_copy"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import makeitem as MI  # noqa: E402
from soe2.core import itemfill as IF  # noqa: E402


def fixture(name):
    """One item from the price checker's golden corpus, as the game copies it."""
    with open(os.path.join(ROOT, "tests", "fixtures", "pricecheck_items.txt"), encoding="utf-8") as f:
        blocks = f.read().split("=== ")
    for b in blocks:
        head, _, body = b.partition("\n")
        if head.strip() == name:
            return body
    raise KeyError(name)


HYBRID_PLAIN = """Item Class: Quarterstaves
Rarity: Rare
Storm Pole
Slicing Quarterstaff
--------
Item Level: 82
--------
34% increased Cold Damage
12% increased Freeze Buildup
+20 to Dexterity
"""


def ring_opts(ilvl=82):
    opts = MI.options("Sapphire Ring", ilvl)
    return opts + MI.crafted_options(opts)


class LineKey(unittest.TestCase):
    def test_numbers_and_ranges_become_hash(self):
        self.assertEqual(IF.line_key("+95(85-99) to maximum Life"), "# to maximum life")
        self.assertEqual(IF.line_key("+32% to Fire Resistance"), "#% to fire resistance")
        self.assertEqual(IF.line_key("Adds 3 to 7 Physical Damage"), "adds # to # physical damage")
        self.assertEqual(IF.line_key("+28(26-30)% to Fire Resistance (desecrated)"), "#% to fire resistance")

    def test_tpl_key_matches_line_key(self):
        self.assertEqual(IF.tpl_key("+# to maximum Life"), IF.line_key("+95 to maximum Life"))


class ReadCopy(unittest.TestCase):
    def test_not_an_item(self):
        got = IF.read_copy("hello there")
        self.assertIsNone(got["base"])
        self.assertEqual(got["error"], IF.NOT_ITEM)

    def test_base_and_props(self):
        got = IF.read_copy(fixture("rare_ring"))
        self.assertEqual((got["base"], got["ilvl"], got["error"]), ("Sapphire Ring", 82, None))
        self.assertEqual(len(got["mods"]), 5, "implicits are left out")

    def test_unknown_base(self):
        text = "Item Class: Rings\nRarity: Rare\nOdd Loop\nNo Such Thing\n--------\nItem Level: 80\n"
        self.assertEqual(IF.read_copy(text, MI.bases())["error"], IF.NO_BASE)


class Match(unittest.TestCase):
    def test_advanced_copy_keeps_tiers(self):
        got = IF.read_copy(fixture("rare_ring"))
        mods, missed = IF.match_mods(got["mods"], ring_opts())
        self.assertEqual(missed, [])
        life = next(m for m in mods if m["tpl"] == "+# to maximum Life")
        self.assertEqual((life["side"], life["tier"]), ("Prefix", 3), "1.0 game data: 80 to 99 is T3 on rings")
        self.assertEqual(sum(1 for m in mods if m["side"] == "Prefix"), 2)
        self.assertEqual(sum(1 for m in mods if m["side"] == "Suffix"), 3)

    def test_plain_copy_finds_tier_by_value(self):
        got = IF.read_copy(fixture("rare_ring_plain_copy"))
        mods, missed = IF.match_mods(got["mods"], ring_opts())
        self.assertEqual(missed, [])
        life = next(m for m in mods if m["tpl"] == "+# to maximum Life")
        self.assertEqual(life["tier"], 3, "95 sits in 80 to 99, T3 in 1.0")

    def test_plain_copy_hybrid_from_two_lines(self):
        opts = MI.options("Slicing Quarterstaff", 82)
        got = IF.read_copy(HYBRID_PLAIN)
        mods, missed = IF.match_mods(got["mods"], opts)
        self.assertEqual(missed, [])
        self.assertTrue(any(" / " in m["tpl"] and "Cold Damage" in m["tpl"] for m in mods))
        self.assertEqual(len(mods), 2)

    def test_desecrated_source_picks_a_desecrated_mod_when_there_is_one(self):
        got = IF.read_copy(fixture("rare_ring_unrevealed_header"))
        opts = MI.options("Gold Ring", 80)
        mods, _missed = IF.match_mods(got["mods"], opts)
        fire = next(m for m in mods if "Fire Resistance" in m["tpl"])
        has_des = any(o["desecrated"] and "Fire Resistance" in o["tpl"] for o in opts)
        self.assertEqual(fire["desecrated"], has_des)

    def test_unknown_mod_is_missed_not_dropped_silently(self):
        text = fixture("rare_ring_plain_copy").replace("+8 to Dexterity", "Grants a Wish")
        mods, missed = IF.match_mods(IF.read_copy(text)["mods"], ring_opts())
        self.assertEqual(missed, ["Grants a Wish"])
        self.assertEqual(len(mods), 4)

    def test_never_more_than_three_a_side(self):
        got = IF.read_copy(fixture("rare_ring_plain_copy") + "+70 to maximum Mana\n+20 to Accuracy Rating\n"
                           "+40 to Armour\n")
        mods, missed = IF.match_mods(got["mods"], ring_opts())
        self.assertLessEqual(sum(1 for m in mods if m["side"] == "Prefix"), 3)
        self.assertTrue(missed)

    def test_copied_values_ride_along(self):
        got = IF.read_copy(fixture("rare_ring"))
        mods, _ = IF.match_mods(got["mods"], ring_opts())
        life = next(m for m in mods if m["tpl"] == "+# to maximum Life")
        self.assertEqual(life["copied"], "+95 to maximum Life")


class Pool(unittest.TestCase):
    def test_pool_names_are_the_base_types_mods_with_ranges(self):
        names = IF.pool_names(ring_opts())
        self.assertIn("+(10–139) to maximum Life", names)
        self.assertFalse(any("#" in n for n in names), "never a bare #")
        self.assertEqual(len(names), len(set(names)))
        self.assertFalse(any(n.startswith("c:") for n in names))

    def test_ring_pool_has_no_weapon_mods(self):
        names = [IF.line_key(n) for n in IF.pool_names(ring_opts())]
        self.assertNotIn("adds # to # physical damage", names)

    def test_range_entry_reads_as_one_roll(self):
        self.assertEqual(IF.line_key("+(10–119) to maximum Life"), "# to maximum life")

    def test_side_of(self):
        opts = ring_opts()
        self.assertEqual(IF.side_of("+# to maximum Life", opts), "Prefix")
        self.assertEqual(IF.side_of("+(10–119) to maximum Life", opts), "Prefix")
        self.assertEqual(IF.side_of("+30 to Dexterity", opts), "Suffix", "a rolled line works too")
        self.assertIsNone(IF.side_of("+3 int", opts), "free text stays free")

    def test_filter(self):
        names = IF.pool_names(ring_opts())
        got = IF.filter_names(names, "fire res")
        self.assertTrue(got and all("fire" in n.lower() and "res" in n.lower() for n in got))
        self.assertEqual(IF.filter_names(names, ""), names)


def step(result, used="Exalted Orb"):
    return {"used": [{"name": used, "qty": 1}], "result": result}


class ItemView(unittest.TestCase):
    def test_copied_mods_then_results(self):
        opts = ring_opts()
        start = [{"text": "+95 to maximum Life", "side": "Prefix"}]
        view = IF.item_view(start, [step("+(5–33) to Dexterity"), step("+3 int"), step(""),
                                    step("+60 to maximum Mana")], opts)
        self.assertEqual(view["Prefix"], ["+95 to maximum Life", "+60 to maximum Mana"])
        self.assertEqual(view["Suffix"], ["+(5–33) to Dexterity"])

    def test_never_a_bare_hash(self):
        view = IF.item_view([], [step("+# to Accuracy Rating")], ring_opts())
        self.assertEqual(len(view["Prefix"]), 1)
        self.assertNotIn("#", view["Prefix"][0])
        self.assertIn("Accuracy Rating", view["Prefix"][0])

    def test_annulment_takes_a_mod_off(self):
        start = [{"text": "+95 to maximum Life", "side": "Prefix"}, {"text": "+60 to maximum Mana", "side": "Prefix"}]
        view = IF.item_view(start, [step("+(10–119) to maximum Life", "Orb of Annulment")], ring_opts())
        self.assertEqual(view["Prefix"], ["+60 to maximum Mana"])

    def test_chaos_swaps_one_for_another(self):
        start = [{"text": "+8 to Dexterity", "side": "Suffix"}]
        view = IF.item_view(start, [step("+8 to Dexterity → +32% to Fire Resistance", "Chaos Orb")], ring_opts())
        self.assertEqual(view["Suffix"], ["+32% to Fire Resistance"])
        self.assertEqual(IF.step_change(step("a -> b")), ("a", "b"))

    def test_each_side_capped_at_three(self):
        start = [{"text": t, "side": "Prefix"} for t in ("+95 to maximum Life", "+60 to maximum Mana",
                                                         "+100 to Accuracy Rating")]
        view = IF.item_view(start, [step("+20 to maximum Mana")], ring_opts())
        self.assertEqual(len(view["Prefix"]), 3)
        self.assertEqual(view["Prefix"][-1], "+20 to maximum Mana", "the newest stays")

    def test_empty(self):
        self.assertEqual(IF.item_view([], [], []), {"Prefix": [], "Suffix": []})


class CopyKeyRoute(unittest.TestCase):
    """The copy key's one read goes to the Forge page shown, and only then. More in test_forge_copykey."""

    def app(self, active, state="open"):
        import types
        view = types.SimpleNamespace(take_copy=lambda text: "Make an Item")
        win = types.SimpleNamespace(state_=state)
        shell = types.SimpleNamespace(active=active, windows={active: win},
                                      modules={active: types.SimpleNamespace(view=view)})
        root = types.SimpleNamespace(state=lambda: "normal")
        return types.SimpleNamespace(shell=shell, root=root)

    def test_shown_page_takes_it(self):
        from soe2.ui import itempaste
        self.assertEqual(itempaste.take(self.app("makeitem"), "Item Class: Rings"), "Make an Item")

    def test_other_page_or_minimised_does_not(self):
        from soe2.ui import itempaste
        self.assertIsNone(itempaste.capturing(self.app("checks")))
        self.assertIsNone(itempaste.capturing(self.app("makeitem", "minimised")))
        self.assertIsNone(itempaste.take(self.app("wealth"), "Item Class: Rings"))


class MakeItemPage(unittest.TestCase):
    """Make an Item: a copied item fills the page; the page keeps its widgets."""

    def setUp(self):
        try:
            import tkinter as tk
            self.root = tk.Tk()
        except Exception:
            raise unittest.SkipTest("no display")
        self.addCleanup(self.root.destroy)
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, self.root)
        S.setup_style(self.root)

    def test_copy_in_fills_base_and_mods(self):
        import tkinter as tk
        import types
        from soe2.makeitem_page import MakeItemView
        app = types.SimpleNamespace(records={}, add_item_text=lambda t: None, shell=None)
        mv = MakeItemView(app, tk.Frame(self.root))
        keep = (mv.tree, mv.card, mv.paste.box, mv.check_btn)
        self.assertEqual(mv.take_copy(fixture("rare_ring")), "Make an Item")
        self.assertEqual((mv.base.get(), mv.ilvl.get()), ("Sapphire Ring", "82"))
        self.assertEqual(len(mv.mods), 5)
        self.assertTrue(mv.paste.status_text().startswith("✓ Sapphire Ring · 5 mods"))
        self.assertEqual(str(mv.check_btn.cget("state")), "normal")
        life = next(m for m in mv.mods if m["tpl"] == "+# to maximum Life")
        mv.swap(life["key"], MI.tiers_of(life, mv.opts)[0])
        self.assertEqual(next(m for m in mv.mods if m["group"] == life["group"])["tier"], 1, "copied mods change")
        self.assertEqual(keep, (mv.tree, mv.card, mv.paste.box, mv.check_btn))

    def test_not_an_item(self):
        import tkinter as tk
        import types
        from soe2.makeitem_page import MakeItemView
        mv = MakeItemView(types.SimpleNamespace(records={}, shell=None), tk.Frame(self.root))
        before = (mv.base.get(), mv.paste.status_text())
        self.assertIsNone(mv.take_copy("hello"), "the copy key's read goes on to Price Checks")
        self.assertEqual((mv.base.get(), mv.paste.status_text()), before, "the page is unchanged")
        press(mv.paste, "hello")
        self.assertEqual(mv.paste.status_text(), "✕ Not an item.")
        self.assertEqual(mv.base.get(), before[0], "the page is unchanged")

    def test_ctrl_v_on_the_box_fills_base_ilvl_and_mods(self):
        """r189 step 12: click the box, press Ctrl+V: the item's base, item level and mods fill the page."""
        import tkinter as tk
        import types
        from soe2.makeitem_page import MakeItemView
        mv = MakeItemView(types.SimpleNamespace(records={}, shell=None), tk.Frame(self.root))
        self.assertEqual(str(mv.paste.box.cget("text")), "Ctrl+Alt+C your item in game, then click here and press Ctrl+V.")
        press(mv.paste, fixture("rare_belt_desecrated"))
        self.assertEqual((mv.base.get(), mv.ilvl.get()), ("Heavy Belt", "82"))
        self.assertEqual(len(mv.mods), 3)
        self.assertTrue(mv.paste.status_text().startswith("✓ Heavy Belt · 3 mods"))

    def test_plain_copy_pasted(self):
        import tkinter as tk
        import types
        from soe2.makeitem_page import MakeItemView
        mv = MakeItemView(types.SimpleNamespace(records={}, shell=None), tk.Frame(self.root))
        press(mv.paste, fixture("rare_ring_plain_copy"))
        self.assertEqual(len(mv.mods), 5)

    def test_a_click_never_reads(self):
        import tkinter as tk
        import types
        from soe2 import clipread
        from soe2.makeitem_page import MakeItemView
        mv = MakeItemView(types.SimpleNamespace(records={}, shell=None), tk.Frame(self.root))
        reads = []
        clipread.READER[0] = lambda: (reads.append(1), fixture("rare_ring"))[1]
        self.addCleanup(lambda: clipread.READER.__setitem__(0, None))
        self.assertEqual(mv.paste.paste(types.SimpleNamespace(type="4")), False)
        self.assertEqual(reads, [], "a click is not a key press")


def press(pastebox, text):
    """Ctrl+V on the paste box: one key press, one clipboard read through clipread."""
    import types
    from soe2 import clipread
    reads = []
    clipread.READER[0] = lambda: (reads.append(1), text)[1]
    try:
        out = pastebox.paste(types.SimpleNamespace(type="2", keysym="v"))
    finally:
        clipread.READER[0] = None
    assert reads == [1], reads
    return out

if __name__ == "__main__":
    unittest.main()
