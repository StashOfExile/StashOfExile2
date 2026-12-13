"""Settings › Features (owner, 8 Dec 2026): one switch per page, grouped like the sidebar. Off hides the page and
stops it listening."""
import unittest
from unittest import mock

from soe2 import features as F
from soe2 import names, sidebar


class Model(unittest.TestCase):
    def setUp(self):
        self.s = {}
        p = mock.patch.object(F, "SETTINGS", self.s)
        p.start()
        self.addCleanup(p.stop)

    def test_every_sidebar_page_has_a_row_and_a_real_name(self):
        keys = F.page_keys()
        self.assertEqual(len(keys), len(set(keys)))
        for k in keys:
            self.assertIn(k, names.PAGES, k)
        side = [k for _g, ks in sidebar.GROUPS for k in ks if k != "library"]
        self.assertEqual(sorted(keys), sorted(side), "the tab lists what the sidebar lists")

    def test_off_hides_the_page_and_stops_its_key(self):
        self.assertTrue(F.page_on("pricecheck") and F.on("price"))
        F.set_page("pricecheck", False)
        self.assertFalse(F.module_on("pricecheck"))
        self.assertFalse(F.on("price"), "the price check key stops listening")
        self.assertTrue(F.module_on("ratemods"), "Mod Lab is its own switch")
        F.set_page("pricecheck", True)
        self.assertTrue(F.module_on("pricecheck") and F.on("price"))

    def test_a_page_with_no_feature_of_its_own(self):
        self.assertTrue(F.page_on("regex"))
        F.set_page("regex", False)
        self.assertFalse(F.module_on("regex"))
        F.set_page("regex", True)
        self.assertTrue(F.module_on("regex"))

    def test_turning_one_page_on_leaves_its_hidden_siblings_hidden(self):
        F.set_on("planning", False)
        self.assertFalse(F.page_on("plan") or F.page_on("maps") or F.page_on("stats"))
        F.set_page("maps", True)
        self.assertTrue(F.page_on("maps"))
        self.assertFalse(F.page_on("plan") or F.page_on("leaderboards") or F.page_on("stats"))

    def test_setup_and_the_tab_agree(self):
        F.set_page("pricecheck", False)
        self.assertTrue(F.shown("price"), "Setup still shows Price checking on: Mod Lab is on")
        F.set_on("price", F.shown("price"))                      # Setup run and left untouched
        self.assertTrue(F.module_on("ratemods") and F.module_on("modbook") and F.module_on("library"))
        self.assertFalse(F.module_on("pricecheck"), "an untouched Setup changes nothing")
        F.set_page("wealth", False)
        self.assertFalse(F.shown("wealth"))
        F.set_on("wealth", True)                                 # ticked on in Setup
        self.assertTrue(F.module_on("wealth") and F.on("wealth"), "Setup can always turn a feature back on")

    def test_pages_with_no_row_are_never_stranded(self):
        F.set_on("price", False)
        F.set_page("ratemods", True)
        self.assertTrue(F.module_on("modbook") and F.module_on("library"), "they follow their feature")
        self.assertFalse(F.module_on("pricecheck"))
        self.assertTrue(all(k in F.page_keys() for k in self.s.get("pages_off", [])))

    def test_overlay_row_is_the_overlay_feature(self):
        F.set_page("tracker", False)
        self.assertFalse(F.on("overlay") or F.page_on("tracker"))
        F.set_page("tracker", True)
        self.assertTrue(F.on("overlay"))

    def test_dashboard_is_always_on(self):
        F.set_page("dashboard", False)
        self.assertTrue(F.page_on("dashboard"))
        self.assertEqual(self.s.get("pages_off", []), [])

    def test_old_settings_keep_working(self):
        self.s["features"] = {"wealth": False}
        self.assertFalse(F.page_on("wealth"))
        self.assertTrue(F.page_on("rates"))


class NewFeatureAsk(unittest.TestCase):
    """Dashboard, top of the page: one line, once per new feature."""
    def setUp(self):
        self.s = {}
        p = mock.patch.object(F, "SETTINGS", self.s)
        p.start()
        self.addCleanup(p.stop)
        F.set_page("bossledger", False)
        F.set_page("maps", False)

    def test_a_page_already_on_is_never_asked(self):
        F.set_page("bossledger", True)                    # a fresh install: new pages start on
        self.assertEqual(F.new_asks({"bossledger"}), [])
        F.set_page("bossledger", False)
        self.assertEqual(F.new_asks({"bossledger"}), [("bossledger", "Runs and chase drops per boss")])
        F.new_answered(["bossledger"])
        self.assertEqual(F.new_asks({"bossledger"}), [], "Not now: never again")

    def test_asked_once(self):
        F.set_page("stats", False)                        # 3.4.8: a page that's already on is never asked
        self.assertEqual(F.new_asks({"stats"}), [("stats", "Your time, maps and profit this league")])
        F.new_answered(["stats"])
        self.assertEqual(F.new_asks({"stats"}), [], "Turn on or Not now: not asked again")
        self.assertEqual(F.new_asks({"stats", "maps"}), [("maps", "Rank every map")])

    def test_never(self):
        F.new_never()
        self.assertEqual(F.new_asks({"bossledger", "maps"}), [], "×: never again")

    def test_only_pages_on_the_features_tab(self):
        self.assertEqual(F.new_asks({"settings", "nothing"}), [])
        self.assertEqual(F.new_asks(set()), [])

    def test_the_line_on_the_dashboard(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2 import dashboard_page as D
        from soe2 import themes as TH
        from soe2 import style
        style.apply_look()
        TH.load_packs()
        was = TH.ST.theme
        if was is None:
            root.destroy()
            self.skipTest("no theme loaded")
        try:
            opened, s = [], self.s

            class Shell:
                def open(self, key):
                    opened.append(key)

            class App:
                shell = Shell()

                def features_apply(self):
                    pass

                def settings_open(self, page):
                    opened.append(page)
            with mock.patch.object(D, "SETTINGS", s), mock.patch("soe2.config.save_json", lambda *a: None):
                d = D.Dashboard.__new__(D.Dashboard)
                tk.Canvas.__init__(d, root, width=1200, height=200)
                d.app, d.acts, d.tips, d.hover = App(), {}, {}, None
                d.later = lambda: None
                with mock.patch.object(d, "_new_pages", lambda: [("bossledger", "Runs and chase drops per boss")]):
                    y = d._new_feature(32, 32, 1168)
                self.assertGreater(y, 32)
                texts = [d.itemcget(i, "text") for i in d.find_all() if d.type(i) == "text"]
                for want in ("NEW", "Boss Ledger", "Runs and chase drops per boss.", "Turn on", "Not now", "×"):
                    self.assertIn(want, texts, want)
                d.acts["nf_on"]()
                self.assertEqual((opened, s["new_asked"]), (["bossledger"], ["bossledger"]))
                d.delete("all")
                d.delete("all")
                d.acts, d.tips = {}, {}
                with mock.patch.object(d, "_new_pages", lambda: [("search", "Any skill, item or mod in the game's data")]):
                    d._new_feature(24, 24, 576)                  # the Drawer's width
                boxes = [d.bbox(i) for i in d.find_all() if d.type(i) == "text"]
                for a_ in boxes:
                    for b_ in boxes:
                        if a_ is not b_ and abs((a_[1] + a_[3]) - (b_[1] + b_[3])) < 20:
                            self.assertTrue(a_[2] <= b_[0] or b_[2] <= a_[0] or
                                            (a_[0] >= b_[0] and a_[2] <= b_[2]) or (b_[0] >= a_[0] and b_[2] <= a_[2]),
                                            f"text overlaps at a narrow width: {a_} {b_}")
                d.delete("all")
                with mock.patch.object(d, "_new_pages", lambda: [("bossledger", "a"), ("maps", "b"), ("plan", "c")]):
                    d._new_feature(32, 32, 1168)
                texts = [d.itemcget(i, "text") for i in d.find_all() if d.type(i) == "text"]
                self.assertIn("3 new features", texts)
                self.assertNotIn("Turn on", texts)
                d.acts["nf_many"]()
                self.assertEqual(opened[-1], "Features")
                d.acts["nf_never"]()
                self.assertTrue(s["new_ask_never"])
                with mock.patch.object(d, "_new_pages", lambda: []):
                    self.assertEqual(d._new_feature(32, 32, 1168), 32, "nothing to ask: no line, no gap")
        finally:
            root.destroy()


class Tab(unittest.TestCase):
    """The tab keeps its widgets: a switch changes one page, in place."""
    def test_tab(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2 import features_page as FP
        s = {}
        try:
            with mock.patch.object(F, "SETTINGS", s), mock.patch.object(FP, "SETTINGS", s), \
                    mock.patch.object(FP, "save_json", lambda *a: None):
                class P(FP.FeaturesPage):
                    applied = 0

                    def features_apply(self):
                        P.applied += 1
                        self.features_paint()

                    def features_picker(self, first=False):
                        pass
                p = P()
                from soe2.tracker_page import TrackerPage
                P._ov_rows = TrackerPage._ov_rows
                box = tk.Frame(root)
                pvars = p.features_tab(box, "#101010")
                self.assertEqual(sorted(pvars), sorted(F.page_keys()))

                def walk(w):
                    yield w
                    for c in w.winfo_children():
                        yield from walk(c)
                kinds = [w.winfo_class() for w in walk(box)]
                self.assertEqual(kinds.count("TCheckbutton"), len(F.page_keys()), "the app's tick box, one a page")
                words = [str(w.cget("text")) for w in walk(box) if w.winfo_class() in ("Label", "TCheckbutton")]
                for want in ("Off hides the page and stops it listening.", "Always on", "The Forge", "Boss Ledger",
                             "The Overlay's helpers are switched in Overlay › Helpers."):
                    self.assertIn(want, words, want)
                self.assertTrue(any(w.startswith("Beta · ") for w in words))
                self.assertIn("disabled", p.tk_ov_switches["feat:Dashboard"].state())
                pvars["wealth"].set(False)
                p.features_page_set("wealth", False)
                self.assertEqual((s["pages_off"], P.applied), (["wealth"], 1))
                self.assertFalse(F.page_on("wealth"))
                F.set_page("wealth", True)
                p.features_paint()
                self.assertTrue(pvars["wealth"].get(), "repainted in place")
                self.assertIs(p.feat_pages, pvars)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
