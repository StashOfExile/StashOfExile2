"""3.0.6 (most players forget to read the inventory before a run): a map with no read before
it still counts - all you came back with except Top Up supplies, marked ≈."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import mapprofit as MP  # noqa: E402
from soe2 import topup as TU  # noqa: E402
from soe2.mapprofit_page import MapProfitPage  # noqa: E402

_TMP = None


def setUpModule():                         # (the map in progress is saved: never into the real data folder)
    import tempfile
    from soe2 import config
    global _TMP
    _TMP = (tempfile.TemporaryDirectory(), mock.patch.object(config, "DATA_DIR", None))
    _TMP[1].new = _TMP[0].name
    _TMP[1].start()


def tearDownModule():
    _TMP[1].stop()
    _TMP[0].cleanup()


PRICES = {"Exalted Orb": 0.002, "Divine Orb": 1.0, "Vaal Orb": 0.001}
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import artfixture  # noqa: E402
WAYSTONE = "waystone_cell.png"


def digit_cell(text, size=70):
    """An inventory cell (PIL) with a stack number drawn white with a dark outline at its top left, like the game."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (size, size), (14, 10, 30))
    d = ImageDraw.Draw(im)
    d.ellipse((22, 22, 60, 60), fill=(150, 90, 40))
    if text:
        try:
            f = ImageFont.truetype("DejaVuSans-Bold.ttf", 17)
        except OSError:
            f = ImageFont.load_default()
        x = 4
        for ch in text:                                   # (one shape a digit, as the game spaces them)
            d.text((x, 3), ch, font=f, fill=(240, 240, 240), stroke_width=1, stroke_fill=(0, 0, 0))
            x += 11
    return im


def grid_of(cell):
    """A 12 x 5 grid (PIL) whose top-left cell is this one, the rest empty."""
    from PIL import Image
    g = Image.new("RGB", (cell.width * TU.COLS, cell.height * TU.ROWS), (0, 0, 0))
    g.paste(cell, (0, 0))
    return g


class App(MapProfitPage):
    br_area = "hideout"
    _mp_restored = True                    # (no state from another test)

    def mp_on(self):
        return True

    def mp_price(self, n):
        return PRICES.get(n)

    def mp_refs(self):
        return None

    def mp_paint(self):
        pass

    def mp_map_name(self, where):
        return "Sun Temple"


class NoReadBefore(unittest.TestCase):
    def test_claims_no_loot_and_starts_from_the_read(self):
        a = App()
        logged = []
        inv = {"Exalted Orb": 20, "Divine Orb": 2, "Vaal Orb": 10}
        with mock.patch.object(MP, "identify", lambda *x, **k: (dict(inv), 0)), \
                mock.patch.object(MP, "log_add", logged.append), \
                mock.patch.object(TU, "learned", lambda: {}), \
                mock.patch.object(TU, "cfg", lambda: {"items": [{"name": "Exalted Orb"}, {"name": "Vaal Orb"}]}):
            a.mp_area("map", "hideout", ("MapSunTemple",), False)          # in, no read first
            self.assertIsNotNone(a.mp_run, "the map is still counted")
            a.mp_area("hideout", "map", None, True)                          # back home
            a.mp_seen({"cells": [1]})                                        # the Read Key press
            e = a.mp_done()
        # Player report, 21 Dec: what was already in the inventory is never loot. The read is the next map's start
        self.assertIsNone(e)
        self.assertEqual(logged, [])
        self.assertEqual(a.mp_home["counts"], {"Divine Orb": 2}, "Top Up supplies are left out")


class ReadCard(unittest.TestCase):
    def test_a_check_window_lists_what_was_counted(self):
        # 3.0.6 (a confirmation box for the currency and inventory items read, like Scan stash on Wealth)
        import tkinter as tk
        from PIL import Image
        a = App()
        a.root = tk.Tk()
        a.root.withdraw()
        a.mp_save = lambda: None
        seq = [{}, {"Divine Orb": 2}]                          # a read before the map, then the one after

        def ident(*x, **k):
            k["info"]["unknown_cells"] = [(Image.new("RGB", (70, 70)), 1)]
            return dict(seq.pop(0)), 1
        try:
            with mock.patch.object(MP, "identify", ident), \
                    mock.patch.object(TU, "learned", lambda: {}), \
                    mock.patch.object(TU, "cfg", lambda: {"items": []}), \
                    mock.patch("soe2.alerts_page.game_rect", lambda: (0, 0, 1920, 1080)):
                a.mp_seen({"cells": [1]})
                a.mp_area("map", "hideout", ("MapSunTemple",), False)
                a.mp_area("hideout", "map", None, True)
                a.mp_seen({"cells": [1]})
            dlg = a.mp_rev
            tv = next(w for w in dlg.winfo_children()[2].winfo_children() if w.winfo_class() == "Treeview")
            names = [tv.item(i, "text") for i in tv.get_children()]
            self.assertEqual(names, ["Divine Orb"])           # (no "? not known" rows: currency it knows only)
            save = [b for b in dlg.winfo_children()[-1].winfo_children() if b.cget("text") == "Save"][0]
            save.invoke()
            self.assertEqual(a.mp_pending["fix"], {"Divine Orb": 2})
        finally:
            a.root.destroy()


class LearnedItems(unittest.TestCase):
    """3.0.6 (things already learned for Scan stash were missing): no stack number = not currency,
    look-alikes count as the cheaper one."""

    def test_no_stack_number_is_skipped_not_unknown(self):
        from soe2 import mapprofit as MP
        info = {}
        got, unknown = MP.identify([{"sig": None, "count": 1, "shown": False, "img": object()}], {}, refs=None,
                                   info=info)
        self.assertEqual((got, unknown, info["skipped"]), ({}, 0, 1))

    def test_look_alikes_are_never_a_guess(self):
        # owner: an ambiguous "looks like another item" result is not acceptable
        from unittest import mock
        from soe2 import mapprofit as MP
        cells = [{"sig": None, "count": 1, "shown": True, "img": object()}]
        info = {}
        with mock.patch.object(MP, "fv_match", return_value=["Perfect Essence of Abrasion",
                                                             "Perfect Essence of Enhancement"]):
            got, unknown = MP.identify(cells, {}, refs=object(), info=info)
        self.assertEqual((got, unknown), ({}, 1))
        self.assertTrue(info["alike"])

    def test_a_III_keeps_only_perfect_ones(self):
        known = {"Greater Orb of Augmentation": 1, "Perfect Regal Orb": 1, "Regal Orb": 1}
        self.assertEqual(MP.grade(["Greater Orb of Augmentation", "Perfect Regal Orb"], "III", known),
                         ["Perfect Regal Orb"])

    def test_no_digit_ships(self):
        # 3.1 (GGG ToS 7a): the digits' shapes are learned on this PC (OCR teaches them), none ship
        from soe2 import topup as TU
        self.assertEqual(TU.digit_templates(), {})
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(TU.__file__), "templates")))


class Restart(unittest.TestCase):
    """3.0.6 (restarting the program mid-run broke the profit count for that map)."""

    def _page(self, tmp):
        from soe2 import config
        p = MapProfitPage()
        p.mp_on = lambda: True
        p.mp_price = lambda n: 1.0
        p.mp_paint = lambda: None
        p.mp_map_name = lambda w: "Grotto"
        return p

    def test_same_map_after_a_restart_goes_on(self):
        import tempfile
        from soe2 import config
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "DATA_DIR", tmp):
            a = self._page(tmp)
            a.mp_home = {"t": __import__("time").time(), "counts": {"Chaos Orb": 2}, "unknown": 0}
            a.mp_area("map", "hideout", ("Grotto", 7), False)
            run = a.mp_run
            b = self._page(tmp)                               # the app restarted
            b.mp_area("map", None, ("Grotto", 7), False)
            self.assertEqual(b.mp_run["run"], run["run"])
            self.assertEqual(b.mp_run["before"]["counts"], {"Chaos Orb": 2})
            self.assertFalse(b.mp_run.get("est"))

    def test_restart_at_home_keeps_the_map_to_count(self):
        import tempfile
        from soe2 import config
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "DATA_DIR", tmp):
            a = self._page(tmp)
            a.mp_home = {"t": __import__("time").time(), "counts": {"Chaos Orb": 2}, "unknown": 0}
            a.mp_area("map", "hideout", ("Grotto", 7), False)
            b = self._page(tmp)                               # closed in the map, opened at home
            b.mp_area("hideout", None, ("Hideout", 1), False)
            self.assertIsNone(b.mp_run)
            self.assertEqual(b.mp_pending["where"], ("Grotto", 7))


if __name__ == "__main__":
    unittest.main()


class Waystones(unittest.TestCase):
    """3.0.6 (show waystones by tier without a price, to show they were read)."""

    def test_roman(self):
        self.assertEqual([MP.roman(x) for x in ("XV", "XIV", "IX", "XVI", "", "Q")], [15, 14, 9, 16, None, None])

    def test_a_waystone_is_tier_15(self):
        # (a real T15 cell; first by its red tier letters alone, then by the trade site's picture once downloaded)
        from PIL import Image
        from soe2 import config
        MP._WAY.clear()
        self.assertEqual(MP.waystone_tier(Image.open(artfixture.screen(WAYSTONE))), 15)
        artfixture.download_waystone(config.P("art"))
        MP._WAY.clear()
        self.assertIsNotNone(MP._waystone_ref())
        self.assertEqual(MP.waystone_tier(Image.open(artfixture.screen(WAYSTONE))), 15)
        self.assertIsNone(MP.waystone_tier(digit_cell("")), "not a waystone")

    def test_counted_by_tier_with_no_number(self):
        from PIL import Image
        cell = {"sig": None, "count": 1, "shown": False, "img": Image.open(artfixture.screen(WAYSTONE))}
        self.assertEqual(MP.identify([cell], {}, refs=None)[0], {"Waystone (Tier 15)": 1})


class FavoursLookAlikes(unittest.TestCase):
    """3.0.6 (owner: a 22 div Omen of Sinistral Erasure tagged as a cheap omen - a costly miss)."""

    def test_maybe_names_close_ones_only(self):
        from soe2 import favours as FV
        top = [(0.82, "Omen of Resurgence", "learned"), (0.71, "Omen of Sinistral Erasure", "shipped"),
               (0.60, "Omen of Light", "learned")]
        self.assertEqual(FV.maybe_names(top), ["Omen of Resurgence", "Omen of Sinistral Erasure"])
        self.assertEqual(FV.maybe_names([(0.5, "X", "learned")]), [])

    def test_no_pictures_ship(self):
        # 3.1 (GGG ToS 7a): Favours reads with pictures learned on this PC and poe.ninja's (art cache) only
        from soe2 import favours as FV
        for n in ("shipped_learned", "shipped_omens", "shipped_cells", "shipped_icons", "shipped_exchange"):
            self.assertFalse(hasattr(FV, n), n)


class SuppliesAboveKeep(unittest.TestCase):
    def test_picked_up_supplies_count_above_their_amount(self):
        a = App()
        logged = []
        seq = [{"Vaal Orb": 20}, {"Vaal Orb": 22}]
        with mock.patch.object(MP, "identify", lambda *x, **k: (dict(seq.pop(0)), 0)), \
                mock.patch.object(MP, "log_add", logged.append), \
                mock.patch.object(TU, "learned", lambda: {}), \
                mock.patch.object(TU, "cfg", lambda: {"items": [{"name": "Vaal Orb", "keep": 20}]}):
            a.mp_seen({"cells": [1]})                                        # before
            a.mp_area("map", "hideout", ("MapSunTemple", 1), False)
            a.mp_area("hideout", "map", None, True)
            a.mp_seen({"cells": [1]})                                        # after
            e = a.mp_done()
        self.assertEqual([(r[0], r[2] - r[1]) for r in e["rows"]], [("Vaal Orb", 2)])

    def test_greater_mark(self):
        known = {"Exalted Orb": 1, "Greater Exalted Orb": 1, "Perfect Exalted Orb": 1}
        self.assertEqual(MP.grade(["Exalted Orb"], "II", known), ["Greater Exalted Orb"])
        self.assertEqual(MP.grade(["Greater Exalted Orb"], "", known), ["Greater Exalted Orb"])
        self.assertEqual(MP.grade(["Exalted Orb"], "III", known), ["Perfect Exalted Orb"])
        self.assertEqual(MP.grade(["Divine Orb"], "II", {"Divine Orb": 1}), ["Divine Orb"])


class StashedAfterRead(unittest.TestCase):
    """Owner, 21 Dec, Map count new: yes. The next map counts from the last read: a read after stashing is the
    start, so an item picked up again counts."""

    def test_an_item_picked_up_again_counts(self):
        a = App()
        logged = []
        seq = [{"Divine Orb": 1}, {"Divine Orb": 1}, {}, {"Divine Orb": 1}]
        with mock.patch.object(MP, "identify", lambda *x, **k: (dict(seq.pop(0)), 0)), \
                mock.patch.object(MP, "log_add", logged.append), \
                mock.patch.object(TU, "learned", lambda: {}), \
                mock.patch.object(TU, "cfg", lambda: {"items": []}), \
                mock.patch.object(MapProfitPage, "mp_review", lambda *x: None):
            a.mp_seen({"cells": [1]})                                        # before map 1
            a.mp_area("map", "hideout", ("A", 1), False)
            a.mp_area("hideout", "map", None, True)
            a.mp_seen({"cells": [1]})                                        # map 1's read - then stashed
            a.mp_seen({"cells": [1]})                                        # a read after stashing
            a.mp_area("map", "hideout", ("B", 2), False)                     # map 2 (map 1 done)
            a.mp_area("hideout", "map", None, True)
            a.mp_seen({"cells": [1]})                                        # a Scrap again
            e = a.mp_done()
        self.assertEqual([(r[0], r[2] - r[1]) for r in e["rows"]], [("Divine Orb", 1)])


class FavoursJunk(unittest.TestCase):
    def test_no_stack_number_no_question_tag(self):
        # owner: junk uniques need no identifying
        import numpy as np
        from PIL import Image
        from soe2 import favours as FV
        way = np.asarray(Image.open(artfixture.screen(WAYSTONE)).convert("RGB"))[:, :, ::-1].copy()
        img = np.zeros((200, 200, 3), np.uint8)
        img[10:80, 10:80] = way
        grid = (10, 10, 70, 70)
        with mock.patch.object(FV, "cell_rect", lambda g, r, c: (10, 10, 70, 70)):
            self.assertFalse(FV.has_stack_number(img, grid, 0, 0))


class EscHides(unittest.TestCase):
    def test_esc_hides_expedition_and_favours_tags(self):
        from soe2.app import App as RealApp
        hid = []

        class Fake:
            rm_win, fv_wins = [1], [1]
            remnant_hide = lambda self: hid.append("rm")
            favours_hide = lambda self: hid.append("fv")
        f = Fake()
        RealApp.esc_hide_tags(f)
        self.assertEqual(hid, ["rm", "fv"])


class CoveredReads(unittest.TestCase):
    """Owner's run: every read with the mouse over the inventory, covered. The read that counts a map is the next
    map's start, covered or not, so a new one picked up in map 2 counts."""

    def test_covered_reads_only(self):
        a = App()
        logged = []
        seq = [{"Divine Orb": 2}, {"Divine Orb": 2}, {"Divine Orb": 3}]
        with mock.patch.object(MP, "identify", lambda *x, **k: (dict(seq.pop(0)), 0)), \
                mock.patch.object(MP, "log_add", logged.append), \
                mock.patch.object(TU, "learned", lambda: {}), \
                mock.patch.object(TU, "cfg", lambda: {"items": []}), \
                mock.patch.object(MapProfitPage, "mp_review", lambda *x: None):
            a.mp_seen({"cells": [1], "covered": True})                       # before map 1 (covered)
            a.mp_area("map", "hideout", ("A", 1), False)
            a.mp_area("hideout", "map", None, True)
            a.mp_seen({"cells": [1], "covered": True})                       # map 1's read, kept
            a.mp_area("map", "hideout", ("B", 2), False)
            a.mp_area("hideout", "map", None, True)
            a.mp_seen({"cells": [1], "covered": True})                       # one picked up in map 2
            e = a.mp_done()
        self.assertEqual([(r[0], r[2] - r[1]) for r in e["rows"]], [("Divine Orb", 1)])


class EssenceAndTopUp(unittest.TestCase):
    def test_essence_family(self):
        self.assertEqual(MP.family("Perfect Essence of Flames"), "Perfect Essence of")
        self.assertEqual(MP.family("Essence of the Body"), "Essence of")
        self.assertIsNone(MP.family("Divine Orb"))

    def test_ocr_teaches_the_digits(self):
        """A count OCR read keeps its digits' shapes: the next read of it needs no OCR."""
        from soe2.config import P
        self.addCleanup(lambda: os.path.exists(P(TU.LEARN_FILE)) and os.remove(P(TU.LEARN_FILE)))
        cell = digit_cell("38")
        self.assertEqual(TU.read_count(cell, {}), (None, False), "no shapes yet: not sure")
        calls = []
        got = TU.scan(grid_of(cell), ocr=lambda c: calls.append(1) or 38)
        self.assertEqual([(g["count"], g["sure"]) for g in got], [(38, True)])
        self.assertEqual(sorted(TU.digit_templates()), ["3", "8"])
        self.assertEqual(TU.read_count(cell), (38, True), "learned: read without OCR")
        got = TU.scan(grid_of(digit_cell("83")), ocr=lambda c: calls.append(1) or None)
        self.assertEqual([(g["count"], g["sure"]) for g in got], [(83, True)])
        self.assertEqual(len(calls), 1, "OCR only for the first")

    def test_covered_look_reminds_about_seen_stacks_only(self):
        from soe2.topup_page import TopUpPage
        p = TopUpPage()
        p.br_area = "hideout"
        p.topup_totals = lambda: {"Orb of Alchemy": (4, True), "Exalted Orb": (0, True)}
        shown = []
        with mock.patch.object(TU, "cfg", lambda: {"items": [{"name": "Orb of Alchemy", "keep": 20},
                                                            {"name": "Exalted Orb", "keep": 20}], "below": 0.3}), \
                mock.patch("soe2.alertcard.show", lambda *a, **k: shown.append(a[2]) or None), \
                mock.patch("soe2.alerts_page.game_rect", lambda: (0, 0, 1920, 1080)):
            p.root = None
            lows = p.topup_remind(seen_only=True)
        self.assertEqual([lw[0] for lw in lows], ["Orb of Alchemy"])


class SpaceHides(unittest.TestCase):
    def test_space_press_is_timed_once(self):
        from soe2 import winsys
        k = winsys.KeyWatch.__new__(winsys.KeyWatch)
        winsys.KeyWatch.__init__(k)
        k.feed(0x20, True, False)
        t = k.space_last
        self.assertGreater(t, 0)
        k.feed(0x20, True, False)                       # (held: a repeat)
        self.assertEqual(k.space_last, t)
        k.feed(0x20, False, True)
        self.assertFalse(k.space_down)

    def test_space_hides_expedition_only(self):
        from soe2.app import App as RealApp
        hid = []

        class Fake:
            rm_win, fv_wins = [1], [1]
            remnant_hide = lambda self: hid.append("rm")
            favours_hide = lambda self: hid.append("fv")
        RealApp.esc_hide_tags(Fake(), only=("remnant_hide",))
        self.assertEqual(hid, ["rm"])
