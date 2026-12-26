"""3.0.6 (owner: the box under a fractured / desecrated mod was missing on the card over the game - Price Checks
had it): right under such a mod, "└ ☐ Fractured only" / "Desecrated only"; a click searches it only as that and
ticks the mod too.

    python3.12 -m unittest tests.test_pcpop_only          (or tests/runall.sh)"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_pcpop_typing as TY                            # noqa: E402  (sets HOME first)
from soe2.mods import norm                                 # noqa: E402


# 3.4.12: card C is the only layout; these run on it


class Only(unittest.TestCase):
    setUpClass = classmethod(TY.Typing.setUpClass.__func__)
    tearDownClass = classmethod(TY.Typing.tearDownClass.__func__)
    card = TY.Typing.card

    def texts(self, p):
        return TY.canvas_texts(p)

    def test_box_under_fractured_and_desecrated_mods(self):
        """Canvas card: the word is a canvas text; a real click on it ticks it."""
        for name, word in (("rare_amulet_fractured", "Fractured only"), ("rare_belt_desecrated", "Desecrated only")):
            p, rec, _took = self.card(name)
            got = [i for i, t in self.texts(p) if t == word]
            self.assertEqual(len(got), 1, name)
            calls = []
            p.card_only = lambda r, m, on: (calls.append((norm(m["text"]), on)),
                                            r.setdefault("only", {}).__setitem__(norm(m["text"]), True))
            TY.click_item(p.pp_cv, got[0])
            self.root.update()
            self.assertEqual(len(calls), 1, name)
            self.assertTrue(calls[0][1])
            t = next(t for t in p.pp_ticks if t["tl"] == got[0])
            self.assertEqual(p.pp_cv.itemcget(t["cb"], "text"), "☑", f"{name}: the box shows ticked after the click")
            p.pcpop_close()

    def test_no_box_on_plain_mods(self):
        p, _rec, _took = self.card("rare_ring")
        self.assertFalse([t for _i, t in self.texts(p) if str(t).endswith(" only")])
        p.pcpop_close()

    def test_drag_across_mods(self):
        """3.0.6 (owner): hold the left button on a mod and drag across others - each one crossed takes the first
        one's new state; the search changes once, when the button comes up."""
        p, rec, _took = self.card("rare_ring")
        ticks = list(p.pp_ticks)
        self.assertGreaterEqual(len([t for t in ticks if "mod" in t]), 3)
        fills = []
        real_fill = p.pcpop_fill
        p.pcpop_fill = lambda r: (fills.append(1), real_fill(r))[-1]
        ticks = [t for t in ticks if "mod" in t]
        first = ticks[0]
        to = not first["on"]
        p._pcpop_drag_start(first)
        cv = p.pp_cv
        for t in ticks[1:3]:
            self.root.update()
            p._pcpop_drag_over(*TY.item_root_xy(cv, t["tl"]))     # the mouse over the row's text
            self.assertEqual(cv.itemcget(t["cb"], "text"), "☑" if to else "☐")
        self.assertEqual(fills, [])                                 # nothing searched while dragging
        p._pcpop_drag_end(rec)
        self.assertEqual(fills, [])                                 # no redraw on release: painted in place
        self.assertTrue(rec.get("changed"))                         # ...and the button / notice say Search
        self.assertIn("filters changed", p.pp_go.cget("text"))
        for t in ticks[:3]:
            for e in (t.get("boxes") or {}).values():
                self.assertEqual(str(e.cget("state")), "normal" if to else "disabled")
        on = {id(m) for m in p.pc_ticked(rec)}
        for t in ticks[:3]:
            self.assertEqual(id(t["mod"]) in on, to)
        p.pcpop_close()

    def test_drag_crosses_every_kind_of_box(self):
        """Base type, item level, a mod: one drag sets them all (owner: every box, not just the mods)."""
        p, rec, _took = self.card("normal_body_armour_base")
        ticks = p.pp_ticks
        kinds = [("mod" in t) for t in ticks]
        self.assertIn(False, kinds)                                 # (property boxes are in it)
        first = ticks[0]
        to = not first["on"]
        p._pcpop_drag_start(first)
        cv = p.pp_cv
        for t in ticks[1:]:
            p._pcpop_drag_over(*TY.item_root_xy(cv, t["cb"]))     # the mouse over the row's box
        crossed = [t for t in ticks if t["on"] != to]
        for t in crossed:
            self.assertEqual(cv.itemcget(t["cb"], "text"), "☑" if to else "☐")
        seen = []
        for t in crossed:
            t["drag"] = None                                       # (a flag's own way in a drag: test_card_design2_a153)
            t["apply"] = (lambda tt: (lambda v: seen.append((id(tt), v))))(t)
        p._pcpop_drag_end(rec)
        self.assertEqual(sorted(seen), sorted((id(t), to) for t in crossed))
        p.pcpop_close()

    def test_tick_does_not_redraw_through_the_app(self):
        """Round 17: a tick on the overlay told the app, whose Price Checks redraw drew the overlay card again."""
        p, rec, _took = self.card("rare_ring")
        fills = []
        real_fill = p.pcpop_fill
        p.pcpop_fill = lambda r: (fills.append(1), real_fill(r))[-1]
        p.card_changed = lambda r: p.pcpop_refresh(r)                # (the app's pc_show calls pcpop_refresh)
        t = [t for t in p.pp_ticks if "mod" in t][0]
        p._pcpop_drag_start(t)
        p._pcpop_drag_end(rec)
        self.root.update()
        self.assertEqual(fills, [])
        p.pcpop_close()


if __name__ == "__main__":
    unittest.main()
