"""3.4.1 owner (r105): the Price check overlay's Compact layout (pccard.CardView), the default; Full is the card as
it was, picked in the card's ⚙. The card is built once per item and state; a tick changes it in place.

    python3.12 -m unittest tests.test_pcpop_compact_341"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_pcpop_typing as TY                          # noqa: E402  (its harness: a fixture item, no network)
from soe2 import pccard_feed as F                       # noqa: E402
from soe2 import pcpop                                  # noqa: E402
from soe2.config import SETTINGS                        # noqa: E402

BOW = """Item Class: Bows
Rarity: Rare
Storm Song
Warmonger Bow
--------
Quality: +20% (augmented)
Physical Damage: 34-58 (augmented)
Lightning Damage: 41-132 (augmented)
Critical Hit Chance: 5.00%
Attacks per Second: 1.32
--------
Requires: Level 78, 163 Dex
--------
Item Level: 82
"""
BOOTS = """Item Class: Boots
Rarity: Rare
Dusk Track
Dragonscale Boots
--------
Evasion Rating: 254 (augmented)
Energy Shield: 40
--------
Item Level: 83
"""


class Feed(unittest.TestCase):
    def test_weapon_dps(self):
        self.assertEqual(F.head(BOW, {}), [("175", "Total DPS"), ("61", "Physical DPS"), ("114", "Elemental DPS")])

    def test_armour_first_properties(self):
        self.assertEqual(F.head(BOOTS, {}), [("254", "Evasion"), ("40", "Energy Shield")])

    def test_no_properties_falls_back_to_item_level(self):
        self.assertEqual(F.head("Item Class: Rings\nRarity: Rare\nX\n", {"ilvl": 80}), [("80", "Item Level")])

    def test_listing_row(self):
        f = {"mods": [("T1", "+95 to maximum Life", "explicit"), ("", "+18% to Cold Resistance", "implicit"),
                      ("", "+7% to Chaos Resistance", "rune")],
             "parts": [("Evasion Rating", "254", True), ("Corrupted", "", False)], "flags": ["corrupted"]}
        row = F.listing(f, None, 0, "2 divine", "4 h ago")
        self.assertEqual(row["stats"], "Evasion Rating 254")
        self.assertEqual([m[0] for m in row["mods"]], ["+18% to Cold Resistance", "+95 to maximum Life"],
                         "the game's order: implicits first")
        self.assertEqual(row["mods"][0][2], "implicit")
        self.assertEqual((row["price"], row["when"], row["flags"]), ("2 divine", "4 h ago", ("corrupted",)))

    def test_type_line(self):
        it = {"rarity": "Rare", "class": "Rings", "name": "Doom Grasp", "base": "Sapphire Ring", "ilvl": 82,
              "quality": 20}
        self.assertEqual(F.type_line(it), ("Sapphire Ring", ["Quality: +20%", "Item Level: 82"]))
        self.assertEqual(F.type_line({"rarity": "Normal", "class": "Gloves", "base": "Sirenscale Gloves"})[0], "",
                         "its name is the base: not said twice")

    def test_tier_word(self):
        self.assertEqual((F.tier(3), F.tier("C"), F.tier(None)), ("T3", "C", ""))

    def test_card_c_is_the_only_layout(self):
        """3.4.12 owner, A106: card C is the only layout; no saved choice changes it."""
        self.assertEqual(pcpop.card_layout(), "card")
        self.assertFalse(hasattr(pcpop, "LAYOUT_NAMES"), "the Layout choice is gone")


class Card(TY.Typing):
    """The overlay card in the Compact layout, on the typing test's fixture items."""
    test_every_box_takes_the_keyboard = None
    for _n in [n for n in dir(TY.Typing) if n.startswith("test_")]:
        locals()[_n] = None

    def test_compact_card_and_a_tick_in_place(self):
        """Canvas card: a tick keeps every canvas item."""
        p, rec, _t = self.card("rare_ring")
        cv = p.pp_card
        self.assertIsNotNone(cv)
        frame = cv.items()
        t = next(t for t in p.pp_ticks if "mod" in t)
        before = t["on"]
        p._pcpop_drag_start(t)
        p._pcpop_drag_end(rec)
        self.root.update()
        self.assertEqual(p.pp_card.items(), frame, "a tick keeps the card: no rebuild")
        self.assertEqual(id(t["mod"]) in {id(m) for m in p.pc_ticked(rec)}, not before)
        self.assertTrue(p.pp_foot.winfo_children(), "Search, Trade Site and Open in app stay")


class CardFrame(Card):
    """Owner, 4 Dec: the Card layout, frame v3 - plates in one frame, a small price, the listings beneath."""
    test_compact_card_and_a_tick_in_place = None

    def test_card_plates_and_a_tick_in_place(self):
        p, rec, _t = self.card("rare_ring")
        cv = p.pp_card
        self.assertIsNotNone(cv)
        for k in ("pic", "price", "basis"):
            self.assertIn(k, cv.refs, k)
        self.assertIn("mods", cv.it, "the mods' box")
        self.assertNotIn("searched", cv.refs, "r138 owner: the name plate holds the name alone")
        t = next(t for t in p.pp_ticks if "mod" in t)            # r138 owner: a mod keeps its color under the mouse
        fill = p.pp_cv.itemcget(t["tl"], "fill")
        x, y = TY.item_xy(p.pp_cv, t["tl"])
        p.pp_cv.event_generate("<Motion>", x=x, y=y)
        self.root.update()
        self.assertEqual(p.pp_cv.itemcget(t["tl"], "fill"), fill)
        frame = cv.items()
        p._pcpop_drag_start(t)
        p._pcpop_drag_end(rec)
        self.root.update()
        self.assertEqual(p.pp_card.items(), frame, "a tick keeps the card: no rebuild")

    def test_base_has_rarity_and_item_level(self):
        """r134 owner: a white or blue base on the overlay had no Item rarity and no Item level to change."""
        import types
        from soe2.app import App
        rec = TY.rec_of("normal_body_armour_base")
        p = TY.Pop(self.root, rec)
        p.card_rarity_pick = types.MethodType(App.card_rarity_pick, p)
        p.pcpop_show(rec)
        self.root.update()
        self.addCleanup(lambda: p.pp_win is not None and p.pcpop_close())
        self.assertEqual(p.pp_props, {}, "r138 owner: folded every time, bases too")
        p.pp_props_open = rec["id"]
        p.pcpop_fill(rec)
        self.root.update()
        self.assertIn("ilvl", p.pp_props, "Item level with Min / Max")
        self.assertEqual(p.pp_rarity.get(), "Normal")
        from soe2.trade import RARITY_CHOICES
        p.card_rarity_pick(rec, dict(RARITY_CHOICES)["Magic"])
        self.assertEqual((rec.get("opts") or {}).get("rarity"), "magic")

    def test_listed_on_the_card_and_no_results_says_when(self):
        """r135 owner: no Listed choice on the overlay, and nothing found didn't say it looked only 3 days back."""
        from soe2 import pcpop as PC
        p, rec, _t = self.card("rare_ring")
        self.assertTrue(p.pp_listed.get().startswith("Up to"))
        rec["opts"] = {"listed": "3days"}
        self.assertEqual(PC.none_found(rec), "No recent listings found")
        rec["opts"] = {"listed": "any"}
        self.assertEqual(PC.none_found(rec), "No listings found")
        rec.pop("opts")

    def test_r140_price_in_the_header_and_first_listing_open(self):
        item = {"id": 41, "name": "Gale Grip", "price": "≈ 1 div", "basis": "", "type_line": "", "type_meta": "",
                "mods": [], "flags": ()}
        row = {"amt": "2", "cur": "Divine Orb", "price": "2 Divine Orb", "when": "1 h ago", "match": 0, "of": 0,
               "stats": "", "flags": (), "name": "A", "base": "Gloves", "rarity": "Rare", "props": ["Quality: +1%"],
               "mods": [("+1 to Strength", False, "explicit", "S9")]}
        card, cv = TY.bare_card(self.root, self._P(), item, [row, dict(row, name="B", props=["Quality: +2%"])])
        self.addCleanup(cv.destroy)
        texts = [t for _i, t in TY.canvas_texts(cv)]
        said = "".join(texts)                                    # (a value is drawn apart, in white: A157)
        self.assertLess(said.index("≈ 1"), said.index("Quality: +1%"), "r212 owner: the price at the top")
        self.assertIn("div", texts, "owner, 5 Dec: the currency word drawn apart")
        self.assertNotIn("Quality: +2%", said, "only the first listing is open")
        self.assertEqual(texts.count("2"), 2, "the number, big, its currency beside it")

    def test_r140_near_limit_and_wait(self):
        from unittest import mock
        from soe2 import pcpop as PC
        from soe2.net import LIMITER
        with mock.patch.object(LIMITER, "own_use", lambda cls="search": (10, 12)):
            self.assertIn("10 of 12", PC.near_limit_text())
        with mock.patch.object(LIMITER, "own_use", lambda cls="search": (3, 12)):
            self.assertEqual(PC.near_limit_text(), "")
        with mock.patch.object(LIMITER, "state", lambda: {"wait": 37}):
            self.assertEqual(PC.waiting_text(), "Waiting in line… 37 s")

    def test_r140_vaal_unique_searches_every_mod(self):
        from soe2 import trade as T
        mods = [{"text": "a", "kind": "Explicit", "sid": "explicit.stat_1", "covered": "uniques are searched by name"},
                {"text": "b", "kind": "Explicit", "sid": "explicit.stat_2", "header": ["vaal"], "covered": "x"},
                {"text": "c", "kind": "Rune", "sid": "rune.stat_3", "covered": "socketed rune"}]
        rec = {"item": {"rarity": "Unique", "gear": True, "mods": mods}, "ov": {}}
        self.assertEqual([T.mod_impact(rec, m) for m in mods], ["normal", "normal", "ignore"])

    def test_saved_layout_choice_goes(self):
        from soe2 import migrations as MG
        S = {"pc_card_layout": "full", "other": 1}              # removed in 3.4.12: the old saved choice
        MG._card_c_only_3412(S)
        self.assertEqual(S, {"other": 1})

    def test_listings_below_as_trade_site_items(self):
        """r137 owner: the listings stay below your item, each drawn as the trade site draws it - its name, base,
        lines, then its mods in the game's order with their tiers."""
        item = {"id": 9, "name": "Bramble Hand", "price": "≈ 1 div", "basis": "", "type_line": "Rare", "type_meta": "",
                "mods": [{"text": "+1 to Strength", "kind": "explicit", "on": True, "tier": "T1"}], "flags": ()}
        lst = [{"price": "2 Divine Orb", "when": "1 h ago", "match": 1, "of": 1, "stats": "", "flags": (),
                "name": "Gale Grip", "base": "Sirenscale Gloves", "rarity": "Rare", "props": ["Quality: +20%"],
                "mods": [("+1 to Strength", True, "explicit", "S9"), ("+9 to maximum Mana", False, "explicit", "P5")]}]
        card, cv = TY.bare_card(self.root, self._P(), item, lst)
        self.addCleanup(cv.destroy)
        texts = [t for _i, t in TY.canvas_texts(cv)]
        from soe2.ovcard.tokens import tracked
        self.assertLess(texts.index("MODS SEARCHED") if "MODS SEARCHED" in texts else 0,
                        texts.index(tracked("Similar Listings")))
        for want in ("Sirenscale Gloves", "S9", "✓ +1 to Strength", "P5"):
            self.assertIn(want, texts)
        self.assertIn("Quality: +20%", "".join(texts))
        self.assertEqual(texts.count("Gale Grip"), 1, "r141 owner: no name on the rows; owner 5 Dec: the open one shows it in its title band")
        self.assertLess(texts.index("✓ +1 to Strength"), texts.index("+9 to maximum Mana"), "the game's order")

    def test_r141_listing_table_and_game_sections(self):
        """r141 owner: listings as rows in columns - price, item level, quality, when - and an open one drawn with a line
        between each of the game's sections: lines, requirements, enchant, implicits, mods."""
        item = {"id": 9, "name": "X", "price": "1", "basis": "", "type_line": "", "type_meta": "", "mods": [],
                "flags": ()}
        row = {"price": "3 Divine Orb", "when": "2 h ago", "flags": (), "base": "Absent Amulet", "rarity": "Unique",
               "props": ["Amulet"], "req": "Requires: Level 60", "ilvl": 82, "quality": "+20%",
               "mods": [("-1 Prefix Modifier allowed", False, "implicit", ""), ("Allocates Paragon", False,
                        "enchant", ""), ("+50 to Spirit", True, "explicit", "P1")]}
        card, cv = TY.bare_card(self.root, self._P(), item, [row, dict(row, price="4 Divine Orb", ilvl=79)])
        self.addCleanup(cv.destroy)
        texts = [t for _i, t in TY.canvas_texts(cv)]
        for want in ("iLvl 82", "iLvl 79", "Q 20%", "Requires: Level 60"):
            self.assertIn(want, "".join(texts))
        order = ["".join(texts).index(t) for t in ("Amulet", "Requires: Level 60", "Allocates Paragon",
                                          "-1 Prefix Modifier allowed", "✓ +50 to Spirit")]
        self.assertEqual(order, sorted(order), "the game's section order")
        self.assertEqual(texts.count("Absent Amulet"), 1, "only the first listing is open")

    def _P(self):
        from soe2.overlaywin import theme_palette
        return dict(theme_palette())

    def _labels(self, w):
        out = [w] if isinstance(w, __import__("tkinter").Label) else []
        for c in w.winfo_children():
            out += self._labels(c)
        return out

    def test_rare_properties_folded(self):
        """r136 owner: A rare's Properties start folded."""
        p, rec, _t = self.card("rare_ring")
        p.pp_props_open = None                           # (the fixture opened it: a fresh card starts folded)
        p.pcpop_fill(rec)
        self.root.update()
        self.assertEqual(p.pp_props, {}, "folded: no rows")
        p.pp_props_open = rec["id"]
        p.pcpop_fill(rec)
        self.root.update()
        self.assertIn("ilvl", p.pp_props)
        rec2 = dict(rec, id=rec["id"] + 100)
        p.records[rec2["id"]] = rec2
        p.pcpop_fill(rec2)
        self.root.update()
        self.assertEqual(p.pp_props, {}, "r138 owner: folded again on the next item")
        p.pp_props_open = None

    def test_price_is_small(self):
        p, _rec, _t = self.card("rare_ring")
        refs = p.pp_card.refs                               # canvas card: the price's own canvas text
        font = str(p.pp_cv.itemcget(refs["msg"] if refs["_msg"] else refs["price"], "font"))
        size = abs(int(font.split()[-2 if "bold" in font else -1]))
        self.assertIn(size, (14, 18), "owner, 5 Dec: 18 px price, 14 px when it says searching")


if __name__ == "__main__":
    unittest.main()


class CardLookSizes(unittest.TestCase):
    """Owner, 5 Dec: Segoe UI 14 px text, brighter muted labels, the height 80% of the monitor."""
    def test_tokens(self):
        from soe2.ovcard import tokens as T
        self.assertEqual((T.BODY_PX, T.MUTED, T.HEIGHT_PART), (14, "#a8a298", 0.8))
        from soe2.ovcard.cardart import palette
        P = palette({})
        self.assertEqual(P["font"], P["hfont"], "owner, 5 Dec: one font in the whole window")

    def test_card_sizes_only_in_the_card_look(self):
        self.assertEqual(pcpop.fz({}, 10), 10)
        self.assertEqual(pcpop.fz({"look": "card"}, 10), -14)
        self.assertEqual(pcpop.fz({"look": "card"}, 9, head=True), -12)

    def test_saved_height_reset_once(self):
        from soe2 import migrations as MG
        S = {"pc_pop_geo_341": [10, 20, 430, 600]}
        MG._pc_height_341(S)
        self.assertEqual(S["pc_pop_geo_341"], [10, 20, 430, 0], "place and width stay, the height goes")


class OneStyle(unittest.TestCase):
    """Owner, 5 Dec: your mods show their tiers; every dropdown comes from one helper."""
    def test_affix_tier(self):
        self.assertEqual(pcpop.affix_tier({"kind": "Prefix", "tier": 1}), "P1")
        self.assertEqual(pcpop.affix_tier({"kind": "Suffix", "tier": "3"}), "S3")
        self.assertEqual(pcpop.affix_tier({"kind": "Implicit"}), "")

    def test_one_dropdown_helper(self):
        import inspect
        src = inspect.getsource(pcpop)
        self.assertEqual(src.count("ttk.Combobox("), 1, "every dropdown in the card window is made by _pcpop_combo")


class ListingOrder(unittest.TestCase):
    def test_prefixes_then_suffixes(self):
        """Owner, 5 Dec: the overlay's listings in the game's order, as the app shows them."""
        f = {"mods": [("", "Grants 1 additional Skill Slot", "implicit"), ("P1", "Adds 30 to 50 Cold", "explicit"),
                      ("S1", "+16% to all Elemental Resistances", "explicit"), ("P1", "Adds 1 to 99 Lightning",
                                                                                  "desecrated"),
                      ("S0", "9% increased Attack Speed", "crafted")]}
        tiers = [m[3] for m in F.listing(f, None, 0, "1 div", "")["mods"]]
        self.assertEqual(tiers, ["", "P1", "P1", "S1", "C"])


class CraftedAndGroups(unittest.TestCase):
    """Owner, 6 Dec: a crafted mod says C, in its own color; a line between base stats, implicits and mods."""
    def test_crafted_is_c(self):
        self.assertEqual(pcpop.affix_tier({"kind": "Suffix", "tier": 0, "sid": "crafted.stat_1"}), "C")
        f = {"mods": [("S0", "60% increased effect of Socketed Augment Items", "crafted")]}
        self.assertEqual(F.listing(f, None, 0, "1 div", "")["mods"][0][3], "C")

    def test_crafted_keeps_its_color(self):
        import inspect
        from soe2.ovcard import cardrows                    # the rows' colors moved out of pcpop's drawing
        self.assertIn('"crafted"} and m.get("kind") != "Enchant"', inspect.getsource(cardrows))


class WeaponListing(unittest.TestCase):
    def test_weapon_lines(self):
        """Owner, 6 Dec: a weapon's open listing - quality, DPS, crit, attack speed; no ranges, class or requirements."""
        from soe2.ovcard.cardlist import weapon_lines
        props = ["Quarterstaff", "Quality: +30%", "Physical Damage: 72-118", "Elemental Damage: 146-222, 12-339",
                 "Chaos Damage: 10-25", "Critical Hit Chance: 17.00%", "Attacks per Second: 1.80"]
        self.assertEqual(weapon_lines(props), ["Quality: +30%", "Physical DPS: 171", "Elemental DPS: 647",
                                               "Total DPS: 850", "Critical Hit Chance: 17.00%",
                                               "Attacks per Second: 1.80"])
        self.assertIsNone(weapon_lines(["Ring", "Quality: +20%"]))


class RegexBox(unittest.TestCase):
    """Owner, 6 Dec: Edit makes the search typeable; Copy takes what was typed; no test line."""
    def test_edit_and_copy(self):
        import inspect
        from soe2 import regex_page
        src = inspect.getsource(regex_page)
        self.assertIn('text="Edit"', src)
        self.assertIn("Bind it to a key", src)
        self.assertNotIn("would light it up", src)
        self.assertIn("s = self.rx_text_now()", src)


class RegexTypedSave(unittest.TestCase):
    """r146: typed edits are saved with the search; a pick that changes the search drops them."""
    def test_typed_kept_until_a_pick(self):
        from soe2 import regex_page, regex as R
        kind = R.KINDS[0]
        st = regex_page._blank()
        built = regex_page._rx_text(st, kind)
        st["typed"], st["typed_from"] = "my own search", built
        self.assertEqual(regex_page._rx_text(st, kind), "my own search")
        st["typed_from"] = built + "x"                       # the picks moved on since it was typed
        self.assertEqual(regex_page._rx_text(st, kind), built)

    def test_no_method_defined_twice(self):
        import ast, inspect
        from soe2 import regex_page
        tree = ast.parse(inspect.getsource(regex_page))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "RegexPage")
        names = [n.name for n in cls.body if isinstance(n, ast.FunctionDef)]
        self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [])
