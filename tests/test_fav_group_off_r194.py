"""Owner, 10 Dec: "one of my other saved searches somehow broke (see screenshot f0r 55/55+)".

The favorite "Breach Tablet 55/55+" had its "All of these" group switched off. The search left out every group that
was switched off, so it went out with no stats and the trade site sent 10,000 unrelated items.

A search never goes out with every stat dropped while the favorite still has ticked stats."""
import os
import sys
import tempfile
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-favgroup-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from soe2 import favorites as FV                          # noqa: E402
import test_bulk_layout as BKL                            # noqa: E402
import test_listing_cards as TLC                          # noqa: E402

HIVE = "explicit.stat_hive"
WOMB = "explicit.stat_womb"
USES = "pseudo.pseudo_uses"


def q_5555(group_off=True):
    g = {"type": "and", "filters": [{"id": HIVE, "value": {"min": 55}}, {"id": WOMB, "value": {"min": 55}},
                                    {"id": USES, "value": {"min": 10}}]}
    if group_off:
        g["disabled"] = True
    return {"status": {"option": "securable"}, "stats": [g]}


def stat_ids(q):
    return [f["id"] for g in q.get("stats") or [] for f in g.get("filters") or []]


class GroupOff(unittest.TestCase):
    def test_the_owners_favorite_still_searches_its_stats(self):
        out = FV.clean_query(q_5555())
        self.assertEqual(stat_ids(out), [HIVE, WOMB, USES], "the search went out with no stats")
        self.assertNotIn("disabled", out["stats"][0])

    def test_a_group_off_beside_one_on_is_still_left_out(self):
        q = q_5555()
        q["stats"].append({"type": "and", "filters": [{"id": "explicit.stat_other", "value": {"min": 1}}]})
        self.assertEqual(stat_ids(FV.clean_query(q)), ["explicit.stat_other"])

    def test_every_stat_unticked_sends_no_stats(self):
        q = q_5555(group_off=False)
        for f in q["stats"][0]["filters"]:
            f["disabled"] = True
        self.assertEqual(stat_ids(FV.clean_query(q)), [])

    def test_heal_turns_the_group_back_on_and_says_so(self):
        q = q_5555()
        self.assertTrue(FV.heal_stats(q))
        self.assertNotIn("disabled", q["stats"][0])
        self.assertFalse(FV.heal_stats(q), "nothing left to heal")

    def test_the_saved_query_is_left_as_it_was(self):
        q = q_5555()
        FV.clean_query(q)
        self.assertTrue(q["stats"][0].get("disabled"), "clean_query changed the saved favorite")


def boxes(w, out=None):
    out = [] if out is None else out
    for c in w.winfo_children():
        if isinstance(c, tk.Checkbutton):
            out.append(c)
        boxes(c, out)
    return out


class Card(TLC.Base):
    def make(self):
        import queue
        for w in self.root.winfo_children():
            w.destroy()
        app = BKL.make_app(self.root)
        app.favs = lambda: app.__class__.favs(app)
        app.ui_q = queue.Queue()
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        app.build_favorites(body)
        self.root.geometry("1900x1000+0+0")
        self.settle()
        f = app.favs().add_link("https://www.pathofexile.com/trade2/search/poe2/Standard/Ab3dE5fG",
                                {"league": "Standard", "query": q_5555(group_off=False)}, name="Breach Tablet 55/55+")
        app.fav_fill()
        self.pump()
        app.fav_tv.selection_set(f["id"])
        self.settle()
        grp = next(b for b in boxes(app.favv.left) if b.cget("text") == "All of these")
        return app, f, grp

    def test_a_click_beside_the_group_words_leaves_it_on(self):
        app, f, grp = self.make()
        row = grp.master
        self.assertLess(grp.winfo_width(), row.winfo_width() // 2, "the group's box takes the whole row")

    def test_the_last_group_with_stats_stays_on(self):
        app, f, grp = self.make()
        grp.invoke()
        self.pump()
        self.assertTrue(grp.var.get(), "the box shows off")
        self.assertNotIn("disabled", f["query"]["stats"][0], "the favorite lost its stats")

    def test_a_saved_favorite_with_its_group_off_shows_and_searches_its_stats(self):
        app, f, grp = self.make()
        f["query"]["stats"][0]["disabled"] = True
        app.fav_show()
        self.settle()
        grp = next(b for b in boxes(app.favv.left) if b.cget("text") == "All of these")
        self.assertTrue(grp.var.get())
        self.assertEqual(stat_ids(FV.clean_query(f["query"])), [HIVE, WOMB, USES])


if __name__ == "__main__":
    unittest.main()
