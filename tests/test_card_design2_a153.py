"""A153, owner, 24 Dec 2026, Design 2 of the price check Overlay: item flags inside Base, Properties, and Flags, folded
until opened; a mod added in the app; the socketed augment; Requires. A154, 25 Dec: no Rate, + Add mod or Clear here.

    DISPLAY=:88 python3.12 -m unittest tests.test_card_design2_a153"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_pcpop_typing as TY  # noqa: E402

from soe2 import pccard_feed as FEED  # noqa: E402
from soe2.ovcard import cardrows  # noqa: E402


class Rows(unittest.TestCase):
    KEYS = [("corrupted", "Corrupted"), ("cultivated", "Cultivated (0.4+)")]

    def test_a_flag_goes_any_only_none_and_any_again(self):
        it, rec = {"gear": True, "class": "Rings"}, {"opts": {}}
        said = []
        for _ in range(4):
            rows, n = cardrows.flag_rows(rec, it, self.KEYS)
            r = rows[0]
            said.append((r["text"], r["state"], n))
            rec["opts"]["corrupted"] = r["next"]
        self.assertEqual(said, [("Corrupted", "any", 0), ("Corrupted only", "yes", 1), ("Not corrupted", "no", 1),
                                ("Corrupted", "any", 0)])
        self.assertEqual(rows[1]["text"], "Cultivated")

    def test_requires(self):
        self.assertEqual(FEED.requires("Ring\n--------\nRequires: Level 75, 142 Int\r\n--------"), "Requires: Level 75")
        self.assertEqual(FEED.requires("Requirements:\nLevel: 60\nInt: 10"), "Requires: Level 60")
        self.assertEqual(FEED.requires("Requires: 142 Int"), "")
        self.assertEqual(FEED.requires(None), "")


class Card(unittest.TestCase):
    setUpClass = classmethod(TY.Typing.setUpClass.__func__)
    tearDownClass = classmethod(TY.Typing.tearDownClass.__func__)
    card = TY.Typing.card

    def texts(self, p):
        return {t: i for i, t in TY.canvas_texts(p)}

    def press(self, p, item):
        x, y = TY.item_xy(p.pp_cv, item)
        p.pp_cv.event_generate("<Motion>", x=x, y=y)
        p.pp_cv.event_generate("<ButtonPress-1>", x=x, y=y)
        p.pp_cv.event_generate("<ButtonRelease-1>", x=x, y=y)
        self.root.update()

    def test_the_flags_are_folded_until_opened(self):
        p, rec, _t = self.card("rare_ring")
        self.assertIn("Corrupted", self.texts(p))
        p._pcpop_fold(rec)
        self.root.update()
        got = self.texts(p)
        self.assertNotIn("Corrupted", got)
        self.assertIn("▸ BASE, PROPERTIES, AND FLAGS", got)

    def test_a_click_sets_the_search_and_changes_the_word(self):
        p, rec, _t = self.card("rare_ring")
        for word, state in (("Corrupted only", "yes"), ("Not corrupted", "no"), ("Corrupted", None)):
            now = next(i for t, i in self.texts(p).items() if t in ("Corrupted", "Corrupted only", "Not corrupted"))
            self.press(p, now)
            self.assertIn(word, self.texts(p))
            self.assertIn((rec.get("opts") or {}).get("corrupted"), (state,) if state else (None, "any"))

    def test_a_mod_added_in_the_app_comes_off_here(self):
        p, rec, _t = self.card("rare_ring")
        m = dict(next(x for x in rec["item"]["mods"] if x.get("kind") == "Prefix"), added=True, text="+# to Spirit", shown="+# to Spirit",
                 value=None)
        rec["item"]["mods"].append(m)
        off = []
        p.card_remove_added = lambda r, mm: off.append(mm)
        p.pcpop_fill(rec)
        self.root.update()
        self.assertIn("✕", self.texts(p))
        self.press(p, self.texts(p)["✕"])
        self.assertEqual(len(off), 1)
        self.assertIs(off[0], m)

    def test_a_drag_clears_a_flag_and_never_takes_a_mod_off(self):
        """Dragging over ticks to clear them: a flag would have turned to Not, and an added mod's ✕ would have searched."""
        p, rec, _t = self.card("rare_ring")
        rec["opts"] = dict(rec.get("opts") or {}, corrupted="yes")
        m = dict(next(x for x in rec["item"]["mods"] if x.get("kind") == "Prefix"), added=True, text="+# to Spirit", shown="+# to Spirit")
        rec["item"]["mods"].append(m)
        off = []
        p.card_remove_added = lambda r, mm: off.append(mm)
        p.pcpop_fill(rec)
        self.root.update()
        ticks = p.pp_card.shown_ticks()
        p._pcpop_drag_start(next(t for t in ticks if "mod" in t and not t.get("added") and t["on"]))
        for t in ticks:
            if t.get("flag") or t.get("added"):
                with mock.patch.object(p.pp_card, "tick_at", lambda x, y, t=t: t):
                    p._pcpop_drag_over(1, 1)
        p._pcpop_drag_end(rec)
        self.assertEqual((off, (rec.get("opts") or {}).get("corrupted") in (None, "any")), ([], True))

    def test_taking_a_mod_off_leaves_nothing_waiting_for_search(self):
        p, rec, _t = self.card("rare_ring")
        m = dict(next(x for x in rec["item"]["mods"] if x.get("kind") == "Prefix"), added=True, text="+# to Spirit", shown="+# to Spirit")
        rec["item"]["mods"].append(m)
        p.card_remove_added = lambda r, mm: r["item"]["mods"].remove(mm)
        said = []
        p.card_changed = lambda r: said.append(r)
        p.pcpop_fill(rec)
        self.root.update()
        self.press(p, self.texts(p)["✕"])
        self.assertEqual(said, [])
        self.assertNotIn("✕", self.texts(p))

    def test_the_augment_has_its_row(self):
        p, rec, _t = self.card("rare_ring")
        self.assertIn("IMPLICIT", self.texts(p))
        base = next(x for x in rec["item"]["mods"] if x.get("kind") == "Prefix")
        rec["item"]["mods"].append(dict(base, kind="Rune", text="+18% to Cold Resistance", shown="+18% to Cold Resistance", tier=None))
        p.pcpop_fill(rec)
        self.root.update()
        got = self.texts(p)
        self.assertIn("IMPLICIT AND AUGMENT", got)
        self.assertIn("Augment · +18% to Cold Resistance", got)

    def test_a_narrow_card_keeps_room_for_the_words(self):
        p, _rec, _t = self.card("rare_ring")
        cv, card = p.pp_cv, p.pp_card
        for w in (300, 430, 520, 700):
            card.relayout(w)
            for t in card.shown_ticks():
                if "mod" in t and w >= 430:
                    self.assertGreaterEqual(int(cv.itemcget(t["tl"], "width")), 110, w)


if __name__ == "__main__":
    unittest.main()
