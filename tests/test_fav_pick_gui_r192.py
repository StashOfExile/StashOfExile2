"""Owner, 9 Dec: "Clicking a favorite shows it, user must click search if they want to request trade site
information as per GGG rules."

The real Favorites page: a click or an arrow key on an item favorite shows its card with "– Not priced" and its last
price, and asks the trade site nothing. Search asks it once."""
import os
import sys
import tempfile
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-favpick-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import test_bulk_layout as BKL                            # noqa: E402
import test_listing_cards as TLC                          # noqa: E402
import test_pricecheck_layout as PCL                      # noqa: E402


class Pick(TLC.Base):
    def test_click_and_arrow_show_without_searching(self):
        import queue
        for w in self.root.winfo_children():
            w.destroy()
        app = BKL.make_app(self.root)
        app.favs = lambda: app.__class__.favs(app)
        app.ui_q = queue.Queue()
        asked = []
        app.reprice = lambda ids: asked.append(list(ids))
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        app.build_favorites(body)
        self.root.geometry("1900x1000+0+0")
        self.settle()
        a = PCL.rec_of("rare_gloves_quality_sockets", 1)
        b = PCL.rec_of("rare_gloves_quality_sockets", 2)
        fa, fb = app.favs().add_item(a), app.favs().add_item(b)
        fa["last"] = {"price": "≈ 3 div", "ts": 1.0}
        app.fav_fill()
        self.pump()
        app.fav_tv.selection_set(fa["id"])                  # a click
        self.pump()
        app.fav_tv.focus(fa["id"])
        app.fav_tv.event_generate("<Down>")                 # an arrow key
        self.pump()
        app.fav_tv.selection_set(fb["id"])
        self.pump()
        app.fav_tv.selection_set(fa["id"])
        self.settle()
        self.assertEqual(asked, [], "a pick asked the trade site")
        ns = app.favv.price_ns
        self.assertEqual(ns.big.cget("text"), "– Not priced")
        self.assertIsNotNone(app.favv.search_btn, "the Search button is there to press")
        app.favv.search_btn.invoke()
        self.assertEqual(len(asked), 1, "Search asks once")
        if os.environ.get("SOE2_SHOT"):
            import subprocess
            subprocess.run(["import", "-window", "root", "-crop", "1900x1000+0+0", os.environ["SOE2_SHOT"]])


if __name__ == "__main__":
    unittest.main()
