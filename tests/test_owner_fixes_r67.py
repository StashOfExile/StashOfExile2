"""Owner's checklist r67: Exchange Rates without Refresh now, with Rising / Falling and Top Movers; Clear keeps
History; a fold redraws the card only."""
import inspect
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r67-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Rates(unittest.TestCase):
    def test_no_refresh_button(self):
        from soe2.app import App
        self.assertNotIn('text="Refresh now"', inspect.getsource(App.build_rates_window))

    def test_sorts_and_movers(self):
        from soe2 import rates_view as RV
        self.assertEqual(RV.SORTS, ("Most traded", "Most valuable", "Rising", "Falling", "A–Z"))
        self.assertTrue(hasattr(RV.RatesList, "paint_movers"))


class ClearKeepsHistory(unittest.TestCase):
    def test_clear_view(self):
        from soe2 import pricecheck_page as PP
        cls = next(c for c in vars(PP).values() if isinstance(c, type) and hasattr(c, "pc_clear_view"))

        class Fake:
            pc_rid, shown = 7, "x"
            records = {7: {}}

            def pc_show(self, rec):
                self.shown = rec
        f = Fake()
        cls.pc_clear_view(f)
        self.assertIsNone(f.pc_rid)
        self.assertIsNone(f.shown)
        self.assertIn(7, f.records, "History keeps the check")


class FoldCardOnly(unittest.TestCase):
    def test_fold_redraws_card_only(self):
        from soe2.app import App
        calls = []

        class Fake:
            def pc_show(self, rec, card_only=False):
                calls.append(card_only)

            def show_detail(self, rec):
                calls.append("all")
        App._card_refold(Fake(), {"src": "pc"})
        self.assertEqual(calls, [True])


class Hybrid(unittest.TestCase):
    def test_same_stat_rolls_add_up(self):
        from soe2.mods import merge_dups
        self.assertEqual(merge_dups([{"id": "a", "value": {"min": 39}}, {"id": "a", "value": {"min": 92}}]),
                         [{"id": "a", "value": {"min": 131}}], "one filter: the trade site adds them up too")

    def test_hybrid_lines(self):
        from soe2.app import App
        a = {"text": "41% increased Energy Shield", "kind": "Prefix", "mid": 2}
        b = {"text": "+34 to maximum Mana", "kind": "Prefix", "mid": 2}
        c = {"text": "+72 to maximum Energy Shield", "kind": "Prefix", "mid": 1}
        rec = {"item": {"mods": [c, a, b]}}
        self.assertEqual(App.hybrid_lines(rec, b), [a, b])
        self.assertEqual(App.hybrid_lines(rec, c), [c])

    def test_add_mod_desecrated_chip(self):
        from soe2 import addmod
        rows = [{"text": "# to strength and dexterity", "kind": "Suffix", "desecrated": True},
                {"text": "# to intelligence", "kind": "Suffix", "desecrated": False}]
        self.assertEqual([r["text"] for r in addmod.matches(rows, "", "Desecrated")], ["# to strength and dexterity"])


class ListingFacts(unittest.TestCase):
    def test_defences_and_sockets(self):
        from soe2.pricecheck_page import listing_facts
        from soe2.listingcard import _facts_line
        e = {"item": {"typeLine": "Ancestral Tiara", "properties": [
            {"name": "Helmet"}, {"name": "Energy Shield", "values": [["532", 1]]}],
            "sockets": [{}, {}], "socketedItems": [{"typeLine": "Soul Core of Tacati"}]}, "listing": {}}
        self.assertEqual(_facts_line(listing_facts(e)), "Energy Shield 532 · 2 sockets: Soul Core of Tacati")
        e["item"].pop("socketedItems")
        self.assertEqual(_facts_line(listing_facts(e)), "Energy Shield 532 · 2 sockets, empty")


class ResistanceTotal(unittest.TestCase):
    def test_one_resistance_is_searched_as_the_total(self):
        from soe2 import gear as G
        from soe2.trade import mod_impact
        text = """Item Class: Gloves
Rarity: Rare
Doom Grasp
Vaal Wraps
--------
Item Level: 80
--------
{ Prefix Modifier "Hale" (Tier: 5) }
+60(55-69) to maximum Life
{ Suffix Modifier "of the Ice" (Tier: 4) }
+20(16-20)% to Cold Resistance
"""
        it = G.parse_gear(text)
        rec = {"item": it, "ov": {}}
        tot = [m for m in it["mods"] if "total Elemental Resistance" in m["text"]]
        cold = [m for m in it["mods"] if "Cold Resistance" in m["text"] and m["kind"] == "Suffix"]
        self.assertTrue(tot, "one resistance mod: the total is searched")
        self.assertEqual(mod_impact(rec, cold[0]), "ignore", "the element itself isn't")
        self.assertEqual(mod_impact(rec, tot[0]), "high")


class DoneSound(unittest.TestCase):
    def test_chime_ships_and_is_bundled(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        wav = os.path.join(root, "soe2", "sounds", "app_sound.wav")
        import wave
        with wave.open(wav) as w:
            self.assertGreater(w.getnframes() / w.getframerate(), 0.5)
        for f in ("build_exe.bat", "build_linux.sh", os.path.join(".github", "workflows", "release.yml")):
            self.assertIn("sounds", open(os.path.join(root, f), encoding="utf-8").read(), f)


class GameOrder(unittest.TestCase):
    def test_implicit_prefix_suffix(self):
        from soe2.listingcard import game_order
        got = game_order([("S1", "+45% to Fire Resistance", "fractured"), ("P1", "41% increased Energy Shield",
                          "explicit"), ("", "+34 to maximum Mana", "explicit"), ("", "+10% to Cold Resistance",
                          "implicit"), ("P1", "+73 to maximum Energy Shield", "explicit")])
        self.assertEqual([t for _x, t, _k in got], ["+10% to Cold Resistance", "41% increased Energy Shield",
                         "+34 to maximum Mana", "+73 to maximum Energy Shield", "+45% to Fire Resistance"])


class FlagsAreAny(unittest.TestCase):
    def test_rare_flags_not_searched(self):
        from soe2.trade import flag_filters
        self.assertEqual(flag_filters({"fractured", "desecrated", "corrupted", "mirrored"}),
                         {"mirrored": {"option": "true"}})
        self.assertIn("fractured_item", flag_filters({"fractured"}, keep_all=True))

    def test_default_opts_any(self):
        from soe2.searchopts_page import default_opts
        o = default_opts({"gear": True, "rarity": "Rare", "flags": ["fractured", "desecrated"], "search": {}})
        self.assertEqual(o["corrupted"], "any")
        self.assertNotIn("fractured", o)
        self.assertNotIn("desecrated", o)


class UpdateSplash(unittest.TestCase):
    def test_bar_follows_the_download(self):
        import tkinter as tk
        from soe2.splash import Splash, W
        from soe2.winsys import ICON_B64
        root = tk.Tk()
        root.withdraw()
        try:
            sp = Splash(root, ICON_B64, "3.3.1")
            sp.keep_open()
            sp.progress(0.42, "Downloading the update… 42%")
            self.assertEqual(sp.msg.cget("text"), "Downloading the update… 42%")
            self.assertAlmostEqual(sp.bar.coords(sp.fill)[2], (W - 80) * 0.42, delta=1)
            sp.close(fade=False)
        finally:
            root.destroy()

    def test_app_wires_it(self):
        from soe2.app import App
        self.assertIn("_upd_splash_open", inspect.getsource(App._download_update))
        self.assertTrue(hasattr(App, "ev_update_progress"))


if __name__ == "__main__":
    unittest.main()


class OneSound(unittest.TestCase):
    """3.3.0 owner: every sound is the app's one sound, each with its own switch."""
    def test_no_other_beeps(self):
        import glob
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for f in glob.glob(os.path.join(root, "soe2", "*.py")):
            if f.endswith("sound.py"):
                continue
            src = open(f, encoding="utf-8").read()
            self.assertNotIn("MessageBeep", src, f)
            self.assertNotIn(".bell()", src, f)

    def test_price_check_switch(self):
        from soe2.config import DEFAULTS
        self.assertTrue(DEFAULTS["pc_sound"])


class FewListingsPrice(unittest.TestCase):
    """3.3.0 owner: a 2-exalt Doom Cloak came out 25 div from listings at 2, 5, 45 and 850 div."""
    def setUp(self):
        from soe2 import trade
        self.t = trade
        self._to = trade.RATES.to_div
        trade.RATES.to_div = lambda a, c, lg: float(a) if c == "divine" else None

    def tearDown(self):
        self.t.RATES.to_div = self._to

    def est(self, *v, instant=False):
        return self.t.estimate([(x, "divine") for x in v], "L", instant=instant)

    def test_r140_instant_buyout_keeps_the_cheap_one(self):
        """r140 owner: an Instant Buyout listing can't be a fake price - it sells at that price."""
        self.assertEqual(self.est(0.03, 50, 55, instant=True), 0.03)
        self.assertEqual(self.est(0.01, 2, 2.2, instant=True), 0.01)

    def test_few_far_apart_is_the_cheapest(self):
        self.assertEqual(self.est(2, 5, 45, 850), 2)

    def test_fixer_left_out(self):
        self.assertEqual(self.est(0.01, 2, 2.2), 2)
        self.assertAlmostEqual(self.est(0.01, 2, 2.1, 2.2, 2.5), 2.15)

    def test_r140_one_dear_listing_is_not_the_price(self):
        """r140 owner: a junk crossbow priced 50 div from listings at 5 exalted and 50 div."""
        self.assertEqual(self.est(0.03, 50), 0.03)
        self.assertEqual(self.est(0.03, 50, 900), 0.03, "the two above don't agree: the cheap one is real")
        self.assertEqual(self.est(0.03, 50, 55), 50, "the two above agree: the cheap one is a price-fixer")

    def test_enough_listings_cheapest_cluster(self):
        self.assertEqual(self.est(2, 5, 45, 850, 900), 3.5)
        self.assertEqual(self.est(10, 11, 12, 13, 14), 12)


class CraftedIsAny(unittest.TestCase):
    """3.3.0 owner: crafted searches as Any, like fractured, desecrated and corrupted."""
    def test_crafted_not_sent(self):
        from soe2.trade import flag_filters
        self.assertEqual(flag_filters({"crafted"}), {})

    def test_default_opts_leaves_it_any(self):
        from soe2.searchopts_page import default_opts
        self.assertNotIn("crafted", default_opts({"gear": True, "flags": ["crafted"], "search": {"type": "x"}}))


class BroadenKeepsWhatTheItemIs(unittest.TestCase):
    """3.3.0 owner: a Megalomaniac was broadened down to any Megalomaniac and priced at 1 chaos."""
    def test_passives_never_dropped(self):
        from soe2.engine import fewer_offer
        a = {"sid": "enchant.stat_2954116742", "option": 20686, "auto": "high", "text": "Allocates Paragon"}
        b = {"sid": "enchant.stat_2954116742", "option": 40985, "auto": "high", "text": "Allocates Empowering Remnants"}
        self.assertIsNone(fewer_offer({"item": {"mods": [a, b]}, "ov": {}}, [a, b]))


class ViewsEveryWidth(unittest.TestCase):
    """3.3.0 owner: the four views looked the same in the Drawer - the columns follow the room, the view stays."""
    def test_columns(self):
        from soe2 import listingcard as LC
        from soe2.config import SETTINGS
        old = SETTINGS.get("pc_view")
        try:
            SETTINGS["pc_view"] = "Tiles"
            self.assertEqual(LC.view_cols(640), 2)
            self.assertEqual(LC.view_cols(1820), 4)
            SETTINGS["pc_view"] = "Two per row"
            self.assertEqual(LC.view_cols(600), 1)
            self.assertEqual(LC.view_cols(900), 2)
        finally:
            SETTINGS["pc_view"] = old

    def test_hybrid_line_doesnt_hide_the_single_mod(self):
        from soe2 import addmod
        from unittest import mock
        rows = [{"text": "# to maximum mana", "kind": "Prefix"}]
        it = {"gear": True, "gclass": "helmet", "base": "x",
              "mods": [{"text": "+38 to maximum Mana", "mid": "h1"}, {"text": "42% increased Energy Shield", "mid": "h1"}]}
        with mock.patch("soe2.gearbook.class_mods", return_value=rows):
            self.assertEqual(len([r for r in addmod.candidates({"item": it}) if not r.get("crafted")]), 1)


class NinjaThroughTheBoard(unittest.TestCase):
    """Owner, 16 Dec 2026: poe.ninja only through the board. Its API page asks desktop apps to use their own server."""
    def test_board_only(self):
        from unittest import mock
        from soe2 import ninja, board
        with mock.patch.dict(os.environ, {"SOE2_NINJA": ""}), \
                mock.patch.object(board, "configured", return_value=True), \
                mock.patch.object(board, "url", return_value="https://b.example"):
            self.assertEqual(ninja.bases(), ["https://b.example/ninja"])

    def test_no_board_no_request(self):
        from unittest import mock
        from soe2 import ninja, board
        ninja.forget()
        self.addCleanup(ninja.forget)
        with mock.patch.dict(os.environ, {"SOE2_NINJA": ""}), \
                mock.patch.object(board, "configured", return_value=False), \
                mock.patch.object(ninja.requests, "get") as get:
            with self.assertRaises(ninja.NinjaDown):
                ninja.get("/poe2/api/economy/leagues")
        get.assert_not_called()

    def test_board_down_asks_nobody_else(self):
        from unittest import mock
        import requests
        from soe2 import ninja
        seen = []

        def fake(url, **k):
            seen.append(url)
            raise requests.ConnectionError("down")
        ninja.forget()
        self.addCleanup(ninja.forget)
        with mock.patch.object(ninja, "bases", return_value=["https://b.example/ninja"]), \
                mock.patch.object(requests, "get", side_effect=fake):
            with self.assertRaises(requests.ConnectionError):
                ninja.get("/poe2/api/economy/leagues")
        self.assertEqual(seen, ["https://b.example/ninja/poe2/api/economy/leagues"])

    def test_no_poe_ninja_address_in_the_code(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soe2", "ninja.py"),
                   encoding="utf-8").read()
        self.assertNotIn("https://poe.ninja", src)


class ListingHybridsAndPassives(unittest.TestCase):
    def test_hybrid_lines_in_object_form_group(self):
        from soe2.pricecheck_page import mod_rows
        it = {"explicitMods": [
            {"description": "40% increased Energy Shield", "mods": [{"name": "Angel's", "tier": "P1", "magnitudes": [1]}]},
            {"description": "+73 to maximum Energy Shield", "mods": [{"name": "Shimmering", "tier": "P1"}]},
            {"description": "+38 to maximum Mana", "mods": [{"name": "Angel's", "tier": "P1", "magnitudes": [2]}]}]}
        rows = mod_rows(it)
        self.assertEqual([r[0] for r in rows], ["P1", "", "P1"])
        self.assertEqual(rows[1][1], "+38 to maximum Mana")

    def test_notable_effect(self):
        from soe2.gamesearch import notable_effect
        self.assertTrue(notable_effect("Empowering Remnants"))


class NinjaBoardRefuses(unittest.TestCase):
    def test_refused_answer_is_returned_not_sent_elsewhere(self):
        from unittest import mock
        import requests
        from soe2 import ninja
        ninja.forget()
        self.addCleanup(ninja.forget)
        with mock.patch.object(ninja, "bases", return_value=["https://b.example/ninja"]), \
                mock.patch.object(requests, "get", return_value=mock.Mock(status_code=401)) as get:
            self.assertEqual(ninja.get("/poe2/api/economy/leagues").status_code, 401)
        self.assertEqual(get.call_count, 1)


class AddModSides(unittest.TestCase):
    """3.3.0 owner: an added mod sits on its own side; desecrated mods sort into Prefixes or Suffixes."""

    def test_card_sorts_by_side(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soe2", "app.py"), encoding="utf-8").read()
        self.assertIn('side_rank.get(m.get("kind"), 2)', src)

    def test_list_groups_by_source_with_sides(self):
        """r73: the DESECRATED group stays, each mod marked with its side; CRAFTED has its own group."""
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soe2", "app.py"), encoding="utf-8").read()
        self.assertIn('("DESECRATED", lambda r: r.get("desecrated"))', src)
        self.assertIn('("CRAFTED", lambda r: r.get("crafted"))', src)

    def test_crafted_rows_take_the_lines_side(self):
        from soe2 import addmod
        rows = [{"text": "+# to maximum Life", "kind": "Prefix"}, {"text": "+# to Strength", "kind": "Suffix"}]
        got = {r["text"].lower(): r["kind"] for r in addmod.crafted_rows(rows)}
        self.assertEqual(got.get("# to strength"), "Suffix")
        self.assertTrue(any("modifier allowed" in t for t in got))
