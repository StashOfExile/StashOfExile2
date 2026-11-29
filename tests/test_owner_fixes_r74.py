"""r74: the number pad types into the Calculator, even when the key carries no character."""
import tkinter as tk
import unittest

from soe2.calc import CalcOverlay


class Fake(CalcOverlay):
    def __init__(self, root):
        self.calc_entry = tk.Entry(root)
        self.calc_win = None

    def calc_keyboard(self):
        pass


class E:
    def __init__(self, keysym, widget):
        self.keysym, self.widget = keysym, widget


class Keypad(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")

    def tearDown(self):
        self.root.destroy()

    def test_keys(self):
        f = Fake(self.root)
        for k in ("KP_1", "KP_2", "KP_Add", "KP_End", "KP_Decimal", "KP_5"):
            self.assertEqual(f.calc_keypad(E(k, f.calc_entry)), "break")
        self.assertEqual(f.calc_entry.get(), "12+1.5")

    def test_other_keys_pass(self):
        f = Fake(self.root)
        self.assertIsNone(f.calc_keypad(E("a", f.calc_entry)))


if __name__ == "__main__":
    unittest.main()


class AlertClear(unittest.TestCase):
    def test_below(self):
        from soe2.alertcard import below
        self.assertEqual(below((100, 50, 400, 80), 150, 60, 420), 138)      # overlaps: under it
        self.assertEqual(below((100, 50, 400, 80), 900, 60, 420), 60)       # beside it: stays
        self.assertEqual(below(None, 150, 60, 420), 60)


class BossColors(unittest.TestCase):
    def test_spans(self):
        from soe2.alertcard import spans, ELEMENT_COL
        got = spans("Fire 40% · cold 20%")
        self.assertEqual([t for t, _c in got], ["Fire", " 40% · ", "cold", " 20%"])
        self.assertEqual(got[0][1], ELEMENT_COL["Fire"])
        self.assertIsNone(got[1][1])


class SellerGroups(unittest.TestCase):
    def test_groups(self):
        from soe2.listingcard import seller_groups, SELLER_COLS
        g = seller_groups([{"seller": "a"}, {"seller": "b"}, {"seller": "a"}, {"seller": "c"}, {"seller": "c"}, {}])
        self.assertEqual(g, {"a": SELLER_COLS[0], "c": SELLER_COLS[1]})


class BuildTag(unittest.TestCase):
    def test_tag(self):
        import os, tempfile
        from unittest import mock
        from soe2 import buildtag
        d = tempfile.mkdtemp()
        with mock.patch.object(buildtag, "RESOURCE_DIR", d):
            self.assertEqual(buildtag.tag(), "")                       # releases and source: nothing shows
            with open(os.path.join(d, buildtag.FILE), "w") as f:
                f.write("r75 \n Nov 28 01:12\r\n")
            self.assertEqual(buildtag.tag(), "r75 Nov 28 01:12")
            self.assertEqual(buildtag.round_of(buildtag.tag()), "r75")


class OneChange(unittest.TestCase):
    """r75 owner: Dashboard and Wealth show the same change, for the same period."""

    def test_periods(self):
        from soe2 import wealth as W
        now = 1_800_000_000
        mid = W._day_start(now)
        snaps = [{"ts": now - 9 * 86400, "total": 100, "league": "L"},
                 {"ts": now - 3 * 86400, "total": 300, "league": "L"},
                 {"ts": mid - 60, "total": 900, "league": "L"},
                 {"ts": now - 10, "total": 1000, "league": "L"}]
        self.assertEqual(W.change(1100, "L", "Today", now, snaps), (200, "today"))
        self.assertEqual(W.change(1100, "L", "7 days", now, snaps), (1000, "in 7 days"))
        self.assertEqual(W.change(1100, "L", "League", now, snaps), (1000, "this league"))
        self.assertEqual(W.change(1100, "X", "Today", now, snaps), (None, ""))


class FavLinkRegex(unittest.TestCase):
    """r75 owner: Breach Tablets ANY copied only "fou"."""

    def test_tablet_groups(self):
        from unittest import mock
        from soe2 import favorites_page as FP
        t2s = {"#% increased Quantity of Hiveblood found in Map": "s1",
               "#% increased Quantity of Wombgifts found in Map": "s2",
               "#% increased Rarity of Items found": "s3", "#% increased Pack size in Map": "s4",
               "#% increased Gold found in Map (Gold Piles)": "s5"}
        fav = {"query": {"stats": [
            {"type": "and", "filters": [{"id": "s1"}, {"id": "s2"}, {"id": "pseudo.x"}]},
            {"type": "count", "filters": [{"id": "s3"}, {"id": "s4"}]},
            {"type": "not", "filters": [{"id": "s5"}]}]}}
        with mock.patch("soe2.mods.TEXT2SID", t2s):
            rx = FP.FavoritesPage._fav_link_regex(None, fav)
        self.assertNotEqual(rx, '"fou"')
        terms = rx.split(" ")
        self.assertGreaterEqual(len(terms), 4, rx)        # two must-haves, one any-of, one not
        self.assertTrue(any(t.startswith('"!') for t in terms), rx)
        self.assertTrue(any("|" in t for t in terms), rx)


class ShowMore(unittest.TestCase):
    def test_more_ids_pages(self):
        from soe2 import trade as T
        T.MORE_IDS["q"] = [f"i{n}" for n in range(25)]
        self.assertEqual(T.more_ids("q"), [f"i{n}" for n in range(10)])
        self.assertEqual(T.more_ids("q", 20), [f"i{n}" for n in range(20, 25)])
        self.assertEqual(T.more_ids("none"), [])

    def _page(self, fetch):
        """A Price Checks page with just what pc_more needs; run_bg runs work() on a real thread, done() here."""
        import threading
        from soe2.pricecheck_page import PriceCheckPage
        main = threading.current_thread()
        page = PriceCheckPage.__new__(PriceCheckPage)
        rec, st = {}, {"qid": "q", "more_at": 0, "ids": ["a"]}
        page.records, page.pc_rid = {"r1": rec}, "r1"
        page._pc_stage = lambda r: st
        page.drawn = []
        page.pc_draw_list = lambda r: page.drawn.append(threading.current_thread() is main)

        def run_bg(work, done):
            box = []
            t = threading.Thread(target=lambda: box.append(work()))
            t.start()
            t.join()
            done(box[0])
        page.run_bg = run_bg
        return page, rec, st

    def test_more_runs_on_the_window_thread(self):
        """check_threads: Show 10 more fetched on a thread and redrew from it. Now the redraw is on the window's
        thread, and one click is one fetch."""
        from unittest import mock
        from soe2 import trade as T
        calls = []

        def fetch(qid, ids):
            calls.append(list(ids))
            return [{"id": "b"}, {"id": "c"}]
        page, rec, st = self._page(fetch)
        with mock.patch.object(T, "more_ids", lambda q, at=0: ["b", "c"]), \
                mock.patch.object(T, "fetch_rich", fetch), mock.patch.object(T, "collapse_sellers", lambda r: r):
            page.pc_more(rec)
        self.assertEqual(calls, [["b", "c"]])
        self.assertEqual(st["ids"], ["a", "b", "c"])
        self.assertEqual(page.drawn, [True])

    def test_failed_more_keeps_the_list(self):
        from unittest import mock
        from soe2 import trade as T

        def fetch(qid, ids):
            raise OSError("no network")
        page, rec, st = self._page(fetch)
        with mock.patch.object(T, "more_ids", lambda q, at=0: ["b"]), mock.patch.object(T, "fetch_rich", fetch), \
                mock.patch.object(T, "collapse_sellers", lambda r: r), mock.patch("soe2.buglog.caught"):
            page.pc_more(rec)
        self.assertEqual(st["ids"], ["a"])
        self.assertEqual(page.drawn, [True])

    def _click(self, page, rec, fetch):
        from unittest import mock
        from soe2 import trade as T
        st = page._pc_stage(rec)
        with mock.patch.object(T, "more_ids", lambda q, at=0: ["x%d" % (at + i) for i in range(2)]), \
                mock.patch.object(T, "fetch_rich", fetch), mock.patch.object(T, "collapse_sellers", lambda r: r), \
                mock.patch("soe2.buglog.caught"):
            page.pc_more(rec)
        return st

    def test_failure_messages_and_reset(self):
        """Owner 2026-11-29: first failure Try again, a second in a row offers Report a bug; a success resets."""
        from soe2.net import RateLimited

        def fail(qid, ids):
            raise OSError("no network")

        def slow(qid, ids):
            raise RateLimited("429")
        page, rec, st = self._page(fail)
        self._click(page, rec, fail)
        self.assertEqual((st.get("more_err"), st.get("more_fails"), st["more_at"]), (1, 1, 0))
        self._click(page, rec, fail)
        self.assertEqual((st.get("more_err"), st.get("more_fails")), (2, 2))
        self._click(page, rec, lambda q, ids: [{"id": "z"}])
        self.assertNotIn("more_err", st)
        self.assertEqual((st["more_fails"], st["more_at"]), (0, 2))
        self._click(page, rec, slow)                      # a 429: the first message only, never counted
        self._click(page, rec, slow)
        self.assertEqual((st.get("more_err"), st.get("more_fails")), (1, 0))
        self._click(page, rec, fail)
        self.assertEqual(st.get("more_err"), 1)          # a 429 in between is not a failure in a row

    def test_new_search_starts_clean(self):
        page, rec, st = self._page(None)
        st.update(more_err=2, more_fails=2)
        fresh = {"qid": "q2", "more_at": 0}
        page._pc_stage = lambda r: fresh
        self.assertNotIn("more_err", fresh)

    def test_message_text_and_link(self):
        import tkinter as tk
        from soe2.pricecheck_page import PriceCheckPage
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        try:
            page = PriceCheckPage.__new__(PriceCheckPage)
            opened = []
            page.bug_report_open = lambda *a, **k: opened.append(1)
            v = type("V", (), {})()
            v.lst = tk.Frame(root)
            v.lst.pack()

            def texts():
                return "".join(w.cget("text") for r in v.lst.winfo_children() for w in r.winfo_children())
            page._pc_more_err(v, 1)
            self.assertEqual(texts(), "Unable to load more. Try again.")
            for w in v.lst.winfo_children():
                w.destroy()
            page._pc_more_err(v, 2)
            self.assertEqual(texts(), "Unable to load more. Report a bug?")
            self.assertEqual(opened, [])                  # never opens by itself
            link = [w for r in v.lst.winfo_children() for w in r.winfo_children() if w.cget("text") == "Report a bug"][0]
            root.update()
            link.event_generate("<Button-1>", x=2, y=2)
            root.update()
            self.assertEqual(opened, [1])
        finally:
            root.destroy()


class NoFlicker(unittest.TestCase):
    """r75 owner: opening a tool from the bar recolors its icon only - the bar isn't drawn again."""

    def test_icon_only(self):
        from soe2 import merged_page as MP
        cls = next(c for c in vars(MP).values() if isinstance(c, type) and hasattr(c, "merged_tool_mark"))
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        try:
            cv = tk.Canvas(root)
            cv.pack()
            it = cv.create_text(10, 10, text="x", fill="#000000", tags=("mg", "mg_calc"))
            built = []
            fake = type("F", (), {"root": root, "calc_ov_shown": lambda self: True,
                                  "merged_build": lambda self: built.append(1)})()
            cls.merged_tool_mark(fake, "calc")
            self.assertEqual(built, [])
            self.assertNotEqual(cv.itemcget(it, "fill"), "#000000")
        finally:
            root.destroy()


class PatchLabels(unittest.TestCase):
    """r75 owner: Old vs New by league and patch, side by side off by default."""

    def test_label(self):
        from soe2 import gamesnap as GS
        self.assertEqual(GS.label("0.5.5.10"), "Forbidden Rites · 0.5.5.10")
        self.assertEqual(GS.label("0.5.2"), "Runes of Aldur · 0.5.2")
        self.assertEqual(GS.label("0.4.0.3"), "Fate of the Vaal · 0.4.0.3")
        self.assertEqual(GS.label("9.9"), "9.9")

    def test_change_card_has_columns(self):
        from soe2 import gamecards as GC
        it = {"n": "X", "g": "Changed in 1.0", "c": "Unique Ring", "chg": [("changed", "+20 to Str", "+10 to Str")],
              "chg_status": "Changed", "vs": ("0.5.5.10", "1.0.0"), "labels": ("Forbidden Rites · 0.5.5.10", "1.0.0")}
        c = GC.card(it)
        self.assertEqual(c["cols"], ("Forbidden Rites · 0.5.5.10", ["+10 to Str"], "1.0.0", ["+20 to Str"]))
        from soe2.cardlist import side_by_side
        from soe2.config import SETTINGS
        SETTINGS.pop("gs_side_by_side", None)
        self.assertFalse(side_by_side())



class RegexPaste(unittest.TestCase):
    """r77 owner: a Regex key pastes (Ctrl+V only - the game has no Ctrl+F)."""

    def test_keys(self):
        from soe2 import overlay as OV
        sent = []
        OV.paste_text(sender=sent.extend, sleep=lambda s: None)
        downs = [vk for vk, _c, up in sent if not up]
        self.assertEqual(downs, [0x11, 0x56])                 # Ctrl, V - nothing else pressed
        self.assertNotIn(0x0D, [vk for vk, _c, _u in sent])   # no Enter
        self.assertNotIn(0x46, [vk for vk, _c, _u in sent])   # no F


class GameColorsKeep(unittest.TestCase):
    """r78 owner: crafted and enchant text turned grey under a theme - the game's item colors never re-tone."""

    def test_every_theme(self):
        from soe2 import themes as T
        from soe2 import style
        from soe2.style import MOD_COL
        if not T.ST.base:
            T.init(style.C, style._BASE)
        was = T.ST.theme
        packs = T.packs()
        self.assertGreater(len(packs), 3)
        try:
            for tid, t in packs.items():
                T.set_theme(t)
                for k in ("crafted", "enchant", "fractured", "desecrated", "explicit"):
                    self.assertEqual(T.from_base(MOD_COL[k]), MOD_COL[k].lower(), (tid, k))
        finally:
            if was is not None:
                T.set_theme(was)
