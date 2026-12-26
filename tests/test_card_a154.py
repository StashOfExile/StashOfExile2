"""A154 and A153 22, owner, 25 Dec 2026, the price check Overlay: no Rate, + Add mod or Clear; the Item rarity box over
Min and Max; flags in even columns; no button that does nothing; the listings beside the item.

    python3 tests/run_each.py test_card_a154"""
import json
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_a152_items as IT  # noqa: E402
import test_pcpop_typing as TY  # noqa: E402

from soe2 import engine as EN, gear, trade  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402
from soe2.core import cardlayout as L, searchwhy  # noqa: E402
from soe2.online import tradelink  # noqa: E402


def engine_and(name, ov=None, opts=None):
    """An engine and an item with nothing sent, as IT.price makes them."""
    rec, _sent = IT.price(name, ov=ov)
    e = EN.Engine.__new__(EN.Engine)
    e.table, e.logged_unmatched = IT.TABLE, set()
    e._valid_ids = lambda: {i for v in IT.TABLE.values() for i in v.values()}
    if opts:
        rec["opts"] = opts
    return e, rec


class TradeSite(unittest.TestCase):
    def opened(self, rec, engine):
        from soe2 import app as A
        me, went = mock.Mock(engine=engine), []
        me.open_qid = lambda qid: went.append(qid)
        with mock.patch.object(A.webbrowser, "open", went.append), mock.patch.dict(SETTINGS, {"league": "Standard"}), \
                mock.patch.object(gear, "run_search", wraps=gear.run_search), \
                mock.patch.object(gear, "call", side_effect=AssertionError("a search was sent")), \
                mock.patch.object(trade, "call", side_effect=AssertionError("a search was sent")):
            A.App.open_rec_trade(me, rec)
        me.reprice.assert_not_called()
        return went

    def test_it_opens_with_nothing_ticked(self):
        e, rec = engine_and("ring", ov="ignore", opts={"corrupted": "yes"})
        rec["qid"] = None
        went = self.opened(rec, e)
        self.assertEqual(len(went), 1)
        q = json.loads(unquote(went[0].split("?q=", 1)[1]))["query"]
        self.assertEqual(q["filters"]["misc_filters"]["filters"]["corrupted"], {"option": "true"})
        self.assertEqual([f for g in q["stats"] for f in g["filters"]], [])

    def test_changed_picks_go_in_the_link_and_send_nothing(self):
        e, rec = engine_and("trap", ov="high")
        rec.update(qid="old", changed=True)
        self.assertIn("explicit.stat_1509134228", unquote(self.opened(rec, e)[0]))
        self.assertTrue(rec["changed"], "the app's own Search still has to run")

    def test_an_unchanged_search_opens_its_own_link(self):
        e, rec = engine_and("trap")
        rec.update(qid="abc123", changed=False)
        self.assertEqual(self.opened(rec, e), ["abc123"])

    def test_it_opens_even_when_the_link_is_too_long_or_cannot_be_made(self):
        e = SimpleNamespace(query_of=lambda rec: {"stats": [{"type": "and", "filters": [{"id": "x" * 90}] * 30}]})
        got, left = tradelink.of(e, {}, "Standard")
        self.assertLessEqual(len(got), tradelink.LONGEST)
        self.assertEqual(got.count("x" * 90) + left, 30)
        self.assertEqual(tradelink.of(SimpleNamespace(query_of=lambda rec: None), {}, "Standard"), (tradelink.PAGE + "/Standard", 0))
        self.assertEqual(tradelink.of(e, {}, ""), (tradelink.PAGE, 0))

    def test_an_item_still_in_the_queue_keeps_its_mods(self):
        e, rec = engine_and("trap", ov="high")
        rec.update(qid=None, resolved=False)
        e.table = {}
        with mock.patch.object(e, "resolve_rec") as res:
            e.query_of(rec)
        res.assert_called_once()
        self.assertIsNot(res.call_args[0][0], rec)


class Why(unittest.TestCase):
    def test_a_flag_alone_is_searched(self):
        e, rec = engine_and("ring", ov="ignore", opts={"corrupted": "yes"})
        sent = []
        e._turn = lambda r: None
        e._stage = lambda *a, **k: {"name": a[1], "qid": a[5], "n": 0, "est": None, "prices": [], "total": 0}
        with mock.patch.object(gear, "run_search", lambda _l, q: (sent.append(q), (0, [], "q1"))[1]), \
                mock.patch.dict(SETTINGS, {"league": "Standard"}):
            e._price_rec(rec, lambda: None)
        self.assertEqual((len(sent), rec["qid"], searchwhy.why(rec)), (1, "q1", ""))

    def test_nothing_ticked_says_so(self):
        _e, rec = engine_and("ring", ov="ignore")
        self.assertEqual((rec["qid"], searchwhy.why(rec)), (None, searchwhy.NOTHING))
        self.assertEqual(searchwhy.why({"state": "done", "manual_why": "its skill is new"}), "Check by hand: its skill is new.")
        self.assertEqual(searchwhy.why({"state": "pricing"}), "")

    def test_a_broadened_or_empty_box_is_no_pick(self):
        from soe2.core import searchwhy
        for o in ({"age": "1 week"}, {"ilvl": {"min": None}}, {"widened": "x", "quality": {"min": 15}, "age": "1 week"}):
            self.assertFalse(searchwhy.picked({"opts": o}), o)
        self.assertTrue(searchwhy.picked({"opts": {"quality": {"min": 15}}}))

    def test_how_to_search_is_not_what_to_search(self):
        self.assertFalse(searchwhy.picked({"opts": {"listed": "1day", "status": "any", "corrupted": "any"}}))
        self.assertTrue(searchwhy.picked({"opts": {"ilvl": {"min": 82}}}))


class Columns(unittest.TestCase):
    def test_flags_stand_in_even_columns(self):
        cells = [L.Row(f"r{i}", [L.Cell(f"c{i}", width=100)]) for i in range(5)]
        out, _h = L.layout(L.Grid("g", cells, cols=3), 0, 330, lambda k, a: (100, 10))
        self.assertEqual([out[f"c{i}"][0] for i in range(5)], [0, 0, 110, 110, 220])
        out, _h = L.layout(L.Grid("g", cells, cols=3), 0, 220, lambda k, a: (100, 10))
        self.assertEqual({out[f"c{i}"][0] for i in range(5)}, {0, 110}, "a narrow card: two columns")


class Card(unittest.TestCase):
    setUpClass = classmethod(TY.Typing.setUpClass.__func__)
    tearDownClass = classmethod(TY.Typing.tearDownClass.__func__)
    card = TY.Typing.card

    def tearDown(self):
        SETTINGS.pop("pc_beside", None)

    def buttons(self, p):
        return [w.cget("text") for w in p.pp_foot.winfo_children()]

    def test_rate_add_mod_and_clear_are_gone(self):
        p, _rec, _t = self.card("rare_ring")
        said = [t for _i, t in TY.canvas_texts(p)]
        self.assertFalse([t for t in said if "▾" in t and "BASE" not in t] + [t for t in said if "Add mod" in t])
        self.assertNotIn("Clear", self.buttons(p))

    def test_the_rarity_box_covers_min_and_max(self):
        with mock.patch.object(TY.Pop, "card_rarity_pick", lambda *a: None, create=True):
            p, _rec, _t = self.card("rare_ring")
        out = p.pp_card._out
        self.assertEqual((out["p.rar.box"][0], out["p.rar.box"][2]), (out["p.ilvl.min"][0], out["p.ilvl.max"][2]))
        self.assertEqual(out["p.rar.t"][0], out["p.ilvl.tl"][0], "its name over the others' names")

    def test_a_search_that_could_not_run_says_why_by_the_button(self):
        p, rec, _t = self.card("rare_ring")
        rec.update(state="done", qid=None, est=None, label="nothing ticked to search on")
        p.pcpop_fill(rec)
        self.assertEqual((p.pp_why.cget("text"), bool(p.pp_why.winfo_manager())), ("! " + searchwhy.NOTHING, True))
        self.assertNotEqual(str(p.pp_why.cget("fg")), p.pp_alert, "red is for an alert")
        self.assertNotIn(str(p.pp_wait.cget("fg")), (p.pp_alert, str(p.pp_why.cget("fg"))), "the wait line is orange")
        with TY.mock.patch.object(searchwhy, "why", lambda r: ""):      # Worm, 25 Dec 2026: "make it red so it stands out"
            p._pcpop_say({"left_out": ["Adds an Expedition to a Map"]})
        self.assertEqual((p.pp_why.cget("text"), str(p.pp_why.cget("fg"))),
                         ("! Not on the trade site, ignored: Adds an Expedition to a Map.", p.pp_alert))
        self.assertNotIn("No recent listings found", [t for _i, t in TY.canvas_texts(p)])
        rec.update(qid="q", label="")
        p.pcpop_fill(rec)
        self.assertFalse(p.pp_why.winfo_manager())

    def test_the_listings_beside_the_item(self):
        SETTINGS["pc_beside"] = True
        p, rec, _t = self.card("rare_ring")
        self.assertTrue(p.pp_side)
        self.assertFalse([k for k in p.pp_card.it if k.startswith(("l0.", "lhead"))], "none under the mods")
        self.assertIn("lhead.t", p.pp_list.it)
        before = p.pp_list.items()
        p.pcpop_fill(rec)
        self.assertEqual(p.pp_list.items(), before, "a refresh keeps its items")
        self.root.update()
        self.assertAlmostEqual(p.pp_cv.winfo_width(), p.pp_cv2.winfo_width(), delta=2)
        p.pcpop_rates("Chaos Orb", 1, 0.02, "")
        self.assertFalse(p.pp_right.winfo_manager(), "a currency has no listings")
        p.pcpop_show(rec)
        self.assertTrue(p.pp_right.winfo_manager())


if __name__ == "__main__":
    unittest.main()
