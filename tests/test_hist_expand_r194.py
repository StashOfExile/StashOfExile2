"""Price Checks › History, r194 owner: "I want an item view or for the item view per each item to expand/collapse from
clicking the item itself, with a button for search if they want to search".

A click opens the row in place to the price card and the item card; a second click closes it. The card is built once
and kept, the Check page's card is left as it was, and Search prices the item again only when pressed."""
import os
import subprocess
import sys
import tempfile
import time
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-histexp-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import test_listing_cards as TLC                          # noqa: E402
import test_pricecheck_layout as PCL                      # noqa: E402


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


class History(TLC.Base):
    def make(self):
        for w in self.root.winfo_children():
            w.destroy()
        app = PCL.make_app(self.root)
        self.asked = []
        app.reprice = lambda ids: self.asked.append(list(ids))
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        app.build_pc(body)
        self.root.geometry("1400x1300+0+0")
        a = PCL.rec_of("rare_gloves_quality_sockets", 1)
        b = PCL.rec_of("rare_gloves_quality_sockets", 2)
        b["time"] = time.time() - 40 * 86400
        app.records.update({1: a, 2: b})
        app.pc_show(a)
        self.settle()
        app.pc_view.pick("History")
        app.pc_view_show()
        self.settle()
        return app, a, b

    def click_row(self, lst, rid):
        y = next(y0 for kind, _y1, y0, r in lst._at if kind == "rec" and r["id"] == rid)
        lst.cv.event_generate("<Button-1>", x=60, y=int(y + 10 - lst.cv.canvasy(0)))
        self.settle()

    def test_click_opens_the_item_and_closes_it(self):
        app, a, b = self.make()
        lst = app.pc_listcol
        before = app.detail_card
        heads = [x for kind, _1, _0, x in lst._at if kind == "head"]
        self.assertEqual(heads[0], "Today")
        self.assertEqual(len(heads), 2, "one heading per date group")
        self.click_row(lst, 1)
        self.assertIn(1, lst.opened)
        fr, win = lst._cards[1]
        self.assertEqual(lst.cv.itemcget(win, "state"), "normal")
        cards = [c for c in walk(fr) if isinstance(c, tk.Canvas) and hasattr(c, "_look")]
        self.assertEqual(len(cards), 1, "the item card")
        self.assertEqual(cards[0].cget("state"), "disabled", "read only")
        self.assertIs(app.detail_card, before, "the Check page's card is left as it was")
        y_b = next(y0 for kind, _1, y0, r in lst._at if kind == "rec" and r["id"] == 2)
        self.assertGreater(y_b, fr.winfo_reqheight(), "the rows under it move down")
        if os.environ.get("SOE2_SHOT"):
            subprocess.run(["import", "-window", "root", "-crop", "1400x1300+0+0", os.environ["SOE2_SHOT"]])
        self.assertEqual(self.asked, [], "opening never searches")
        self.click_row(lst, 1)
        self.assertNotIn(1, lst.opened)
        self.assertEqual(lst.cv.itemcget(win, "state"), "hidden")
        self.click_row(lst, 1)
        self.assertIs(lst._cards[1][0], fr, "opened again: the same card, not built again")

    def test_search_prices_it_again_on_the_press(self):
        app, a, b = self.make()
        lst = app.pc_listcol
        self.click_row(lst, 2)
        fr, _win = lst._cards[2]
        btn = next(c for c in walk(fr) if c.winfo_class() == "TButton" and c.cget("text") == "Search")
        self.assertEqual(self.asked, [])
        btn.invoke()
        self.settle()
        self.assertEqual(self.asked, [[2]])
        self.assertEqual(app.pc_rid, 2, "shown on Check")

    def test_league_start_sits_between_the_checks(self):
        from soe2 import calendar_data as CAL
        start = time.time() - 10 * 86400
        CAL.reset({"board": [{"id": "l1", "kind": "league", "name": "A league", "start": start}]})
        self.addCleanup(CAL.reset)
        app, a, b = self.make()
        kinds = [(k, x if k != "rec" else x["id"]) for k, _1, _0, x in app.pc_listcol._at]
        self.assertEqual([k for k, _x in kinds], ["head", "rec", "start", "head", "rec"])
        self.assertEqual(kinds[2][1], start)
        if os.environ.get("SOE2_SHOT"):
            subprocess.run(["import", "-window", "root", "-crop", "1400x500+0+0",
                            os.environ["SOE2_SHOT"].replace(".png", "-league.png")])


if __name__ == "__main__":
    unittest.main()
