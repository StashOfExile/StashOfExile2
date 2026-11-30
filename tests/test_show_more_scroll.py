"""Show 10 more keeps the rows and the scroll position (INBOX, r86 step 2: the list jumped to the top)."""
import tkinter as tk
import unittest


class ShowMoreKeepsPlace(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.geometry("400x300")

    def tearDown(self):
        self.root.destroy()

    def _page(self):
        """A Price Checks page with a real scrolled list: a canvas holding a frame, rows drawn by pc_draw_list."""
        from soe2.pricecheck_page import PriceCheckPage
        page = PriceCheckPage.__new__(PriceCheckPage)
        page.root = self.root
        cv = tk.Canvas(self.root, height=300)
        cv.pack(fill="both", expand=True)
        lst = tk.Frame(cv)
        cv.create_window(0, 0, window=lst, anchor="nw")
        lst.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        v = type("V", (), {})()
        v.rcanvas, v.lst = cv, lst
        page.pcv = v
        page.rows = [f"listing {n}" for n in range(10)]
        page.seen_keep = []

        def draw(rec):                                   # like pcv_entries: every row destroyed and drawn again
            page.seen_keep.append(getattr(v, "keep_scroll", False))
            for w in lst.winfo_children():
                w.destroy()
            for t in page.rows:
                tk.Label(lst, text=t, height=2).pack(anchor="w")
            if not getattr(v, "keep_scroll", False):     # _pc_table: back to the top unless told to keep it
                cv.yview_moveto(0)
        page.pc_draw_list = draw
        draw(None)
        self.root.update()
        return page, v, cv

    def test_scroll_stays_after_more(self):
        page, v, cv = self._page()
        cv.yview_moveto(0.5)
        self.root.update()
        before = cv.canvasy(0)
        self.assertGreater(before, 0)
        page.rows += [f"listing {n}" for n in range(10, 20)]
        page.pc_redraw_keep_scroll({})
        self.root.update()
        self.assertAlmostEqual(cv.canvasy(0), before, delta=2)
        self.assertEqual(page.seen_keep[-1], True)               # the redraw was told to keep the scroll
        self.assertFalse(getattr(v, "keep_scroll", False))       # and the flag is back as it was

    def test_rows_stay_in_order_with_new_ones_below(self):
        page, v, cv = self._page()
        page.rows += [f"listing {n}" for n in range(10, 20)]
        page.pc_redraw_keep_scroll({})
        self.root.update()
        texts = [w.cget("text") for w in v.lst.winfo_children()]
        self.assertEqual(texts, [f"listing {n}" for n in range(20)])

    def test_at_the_top_stays_at_the_top(self):
        page, v, cv = self._page()
        before = cv.canvasy(0)                           # (the canvas border: -1, not 0)
        page.rows += [f"listing {n}" for n in range(10, 20)]
        page.pc_redraw_keep_scroll({})
        self.root.update()
        self.assertEqual(cv.canvasy(0), before)

    def test_more_click_uses_it(self):
        """pc_more's done() redraws through pc_redraw_keep_scroll, not a plain pc_draw_list."""
        from unittest import mock
        from soe2 import trade as T
        from soe2.pricecheck_page import PriceCheckPage
        page = PriceCheckPage.__new__(PriceCheckPage)
        rec, st = {}, {"qid": "q", "more_at": 0, "ids": ["a"]}
        page.records, page.pc_rid = {"r1": rec}, "r1"
        page._pc_stage = lambda r: st
        used = []
        page.pc_redraw_keep_scroll = lambda r: used.append("keep")
        page.pc_draw_list = lambda r: used.append("plain")
        page.run_bg = lambda work, done: done(work())
        with mock.patch.object(T, "more_ids", lambda q, at=0: ["b"]), \
                mock.patch.object(T, "fetch_rich", lambda q, ids: [{"id": "b"}]), \
                mock.patch.object(T, "collapse_sellers", lambda r: r):
            page.pc_more(rec)
        self.assertEqual(used, ["keep"])
        self.assertEqual(st["ids"], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
