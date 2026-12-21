"""Card C, the owner's pick for the price check card (A106): the only layout; implicit, prefixes and suffixes under
a strip each with Min and Max; each mod's tier range beside it; the mod count under the name; the item's flags and
whether it can be modified; the price at the bottom, above Listed within, Price in and Listings.

    DISPLAY=:88 python3.12 -m unittest tests.test_card_c"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_pcpop_typing as TY                          # noqa: E402  (fixture items, no network)
from soe2 import pcpop                                  # noqa: E402
from soe2.core import modifiable as MD                  # noqa: E402


def labels(w):
    out = []

    def walk(x):
        for c in x.winfo_children():
            if isinstance(c, tk.Label):
                out.append(c)
            walk(c)
    walk(w)
    return out


class Rules(unittest.TestCase):
    def test_verdicts(self):
        self.assertEqual(MD.verdict(set()), (True, "✓ Can be modified"))
        self.assertEqual(MD.verdict({"fractured"}), (True, "✓ Can be modified · 1 mod stays"))
        self.assertEqual(MD.verdict({"desecrated"}), (True, "✓ Can be modified"))
        self.assertEqual(MD.verdict({"corrupted"}, "ring"), (False, "✕ Can't be modified: no catalysts"))
        self.assertEqual(MD.verdict({"sanctified"}, "amulet"),
                         (False, "✕ Can't be modified: no catalysts; amulet: no new anoint"))
        self.assertEqual(MD.verdict({"corrupted"}, "helmet", "Raven-Touched"), (False, "✕ Its anoint can't change"))
        self.assertEqual(MD.verdict({"corrupted"}, "boots"), (False, "✕ Can't be modified"))
        self.assertEqual(MD.verdict({"mirrored"}), (False, "✕ Can't be modified"))

    def test_count_and_range(self):
        mods = [{"kind": "Prefix"}, {"kind": "Suffix", "flags": {"crafted"}}, {"kind": "Implicit"}]
        self.assertEqual(MD.mod_count(mods), "2 mods, 1 crafted")
        self.assertEqual(MD.value_range({"lo": 100, "hi": 119}), "100–119")
        self.assertEqual(MD.value_range({"lo": 5, "hi": 5}), "")

    def test_strips(self):
        self.assertEqual([pcpop.strip_of({"kind": k}) for k in ("Implicit", "Prefix", "Suffix", "Unique", "Total")],
                         [0, 1, 2, 3, 4])
        self.assertEqual(pcpop.strip_of({"kind": "Explicit", "skill": "Burning Effigy"}), 0,
                         "r214 owner: Grants Skill sits under Implicit, never Mods Searched")


class Card(unittest.TestCase):
    setUpClass = classmethod(TY.Typing.setUpClass.__func__)
    tearDownClass = classmethod(TY.Typing.tearDownClass.__func__)
    card = TY.Typing.card

    def test_strips_ranges_count_and_bottom(self):
        p, rec, _t = self.card("rare_ring")
        texts = [t for _i, t in TY.canvas_texts(p)] + [lb.cget("text") for lb in labels(p.pp_tail)]
        self.assertIn("PREFIXES", texts)
        self.assertIn("SUFFIXES", texts)
        self.assertTrue(any(t.endswith(" mods") or " mods, " in t for t in texts), "the mod count")
        rng = [t for t in texts if "–" in t and t.replace("–", "").replace(".", "").isdigit()]
        self.assertTrue(rng, "a tier range beside a value")
        self.assertTrue(any(t.startswith("✓ Can be modified") or t.startswith("✕ ") for t in texts))
        for w in ("Listed within", "Price in", "Listings"):
            self.assertIn(w, texts)
        self.assertIn(p.pp_card.refs["opts_slot"].master.master, (p.pp_tail,), "options fixed above the buttons")
        self.assertIn("▾ BASE AND PROPERTIES", texts)
        self.assertEqual(set(p.pp_opts), {"listed", "currency", "status"})

    def test_a_pick_marks_changed_without_a_rebuild(self):
        p, rec, _t = self.card("rare_ring")
        frame = p.pp_card.items()
        var = p.pp_opts["listed"]
        var.set("Up to a Week Ago")
        changed = []
        p._pcpop_changed = lambda r: changed.append(r["id"])
        cb = next(w for w in p.pp_card.refs["opts_slot"].winfo_children() if w.winfo_class() == "TCombobox")
        cb.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertEqual(changed, [rec["id"]])
        self.assertEqual((rec.get("opts") or {}).get("listed"), "1week")
        self.assertEqual(p.pp_card.items(), frame, "no rebuild for a pick")


class NoFlicker(unittest.TestCase):
    def test_a_price_arriving_redraws_the_price_box_only(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        self.addCleanup(root.destroy)
        root.withdraw()
        from soe2.overlaywin import pal
        from soe2.ovcard.canvascard import CanvasCard
        from soe2.ovcard.cardart import palette
        P = palette(pal())
        cvs, tail = tk.Canvas(root, bg=P["bg"]), tk.Frame(root, bg=P["bg"])
        cv = CanvasCard(cvs, P, tail_parent=tail)          # canvas card: the price changes in place
        item = {"id": 7, "name": "Gale Grip", "price": "Searching the trade site…", "basis": "", "msg": True,
                "type_line": "", "type_meta": "", "mods": [], "flags": (), "modifiable": (True, "✓ Can be modified")}
        cv.show(item, [], TY.bare_rows())
        frame, slot = cv.items(), cv.refs["opts_slot"]
        cv.show(dict(item, price="≈ 4 chaos", basis="5 cheapest of 6", msg=False), [], TY.bare_rows())
        self.assertEqual(cv.items(), frame, "the card isn't built again")
        self.assertIs(cv.refs["opts_slot"], slot, "the listing options stay")
        self.assertEqual(cvs.itemcget(cv.refs["price"], "text"), "≈ 4")
        self.assertEqual(cvs.itemcget(cv.refs["price_unit"], "text"), "chaos")
        self.assertEqual(cvs.itemcget(cv.refs["msg"], "state"), "hidden", "the message is hidden, kept")


if __name__ == "__main__":
    unittest.main()
