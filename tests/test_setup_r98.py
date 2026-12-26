"""r98 (owner, Setup on Windows): Setup's last page is Settings › Privacy & community › Data sharing - the same rows,
order, lines and section line; every box starts at the current setting (a new install: all off);
Done sets exactly the picks; one community name line everywhere; the league badge opens Settings › General.

    python3.12 -m unittest tests.test_setup_r98"""
import glob
import os
import sys
import tkinter as tk
import unittest
from tkinter import ttk
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import communitymods as CM
from soe2 import privacy
from soe2.community_page import CommunityPage, share_now, share_rows
from soe2.config import SETTINGS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_TIP = ("Tip: choose a name", "not your game account", "harder for others with bad intentions")
FRESH = {"usage_ping": False, "usage_stats": False, "share_prices": False, "share_asked": False, "error_reports": False,
         "error_asked": False}
ALL_ON = {"usage_ping": True, "usage_stats": True, "share_prices": True, "share_asked": True, "error_reports": True, "error_asked": True,
          "lb_share": True}


class NameLine(unittest.TestCase):
    def test_the_owners_words(self):
        self.assertEqual(privacy.NAME_RULE,
                         "Choose a name that is not your in-game account or character name to prevent potential abuse.")

    def test_the_old_tip_is_gone_everywhere(self):
        """App code, docs and tests: the old tip can't come back (this file names it only to look for it)."""
        files = [os.path.join(ROOT, "stashofexile2.py")] + glob.glob(os.path.join(ROOT, "soe2", "*.py"))
        files += glob.glob(os.path.join(ROOT, "docs", "*.md")) + glob.glob(os.path.join(ROOT, "*.md"))
        files += [f for f in glob.glob(os.path.join(ROOT, "tests", "*.py")) if not f.endswith("test_setup_r98.py")]
        for f in files:
            src = open(f, encoding="utf-8", errors="replace").read()
            for old in OLD_TIP:
                self.assertNotIn(old, src, os.path.relpath(f, ROOT))

    def test_every_name_box_uses_the_one_line(self):
        """Each page that asks for a community name shows privacy.NAME_RULE, not a copy of its words."""
        for name in ("app.py", "community_page.py", "features_page.py"):
            src = open(os.path.join(ROOT, "soe2", name), encoding="utf-8").read()
            self.assertIn("NAME_RULE", src, name)
            self.assertNotIn(privacy.NAME_RULE[:30], src, name + ": a copy of the words")


class Rows(unittest.TestCase):
    def test_settings_order_and_lines(self):
        from soe2 import errorreports as ER, usage as US
        from soe2.online import usagestats_send as USS
        self.assertEqual([r[:3] for r in share_rows()],
                         [("usage", "Count me as a user", US.LINE),
                          ("stats", USS.NAME, USS.LINE),
                          ("share", "Community data sharing", CM.SHARE_LINE_HERE),
                          ("lb", "Leaderboard times",
                           "Your best map, boss, trial and act times, with the day but not the time, under your "
                           "community name. Needs Community data sharing and a community name."),
                          ("errors", ER.NAME, ER.LINE_HERE)])
        self.assertEqual(share_rows()[0][3], US.DETAIL)

    def test_the_setup_only_line_is_gone(self):
        self.assertFalse(hasattr(CM, "SHARE_SUB"))

    def test_now(self):
        with mock.patch.dict(SETTINGS, FRESH):
            SETTINGS.pop("lb_share", None)
            self.assertEqual(share_now(), {"usage": False, "stats": False, "share": False, "lb": False, "errors": False})
        with mock.patch.dict(SETTINGS, ALL_ON):
            self.assertEqual(share_now(), {"usage": True, "stats": True, "share": True, "lb": True, "errors": True})

    def test_the_owners_section_line(self):
        """Owner: every box, Leaderboard times included, is off until you tick it. Setup and Settings show this line:
        the first sentence, the whole line in its ⓘ."""
        from soe2.chrome import split_note
        self.assertEqual(CM.SHARE_SUB_SETTINGS, "Each box is off until you tick it. Nothing is sold or used for ads. "
                                                "You get shared ratings and map ranks either way.")
        self.assertEqual(split_note(CM.SHARE_SUB_SETTINGS)[0], "Each box is off until you tick it.")

    def test_leaderboard_times_starts_off(self):
        from soe2 import leaderboard as LB
        with mock.patch.dict(SETTINGS, dict(ALL_ON)):
            SETTINGS.pop("lb_share", None)
            self.assertFalse(LB.sharing_on())

    def test_leaderboard_times_sends_nothing_without_sharing(self):
        from soe2 import leaderboard as LB
        with mock.patch.dict(SETTINGS, dict(FRESH, lb_share=True)):
            self.assertFalse(LB.sharing_on())


class KeepLeaderboardTimes(unittest.TestCase):
    """migrations.lb_share_kept_340: an install from before keeps Leaderboard times on; a new install starts off."""
    def run_step(self, S):
        from soe2 import migrations
        S["migrations_done"] = [s[0] for s in migrations.STEPS if s[0] != "lb_share_kept_340"]
        self.assertEqual(migrations.run(S, "settings"), ["lb_share_kept_340"])
        self.assertEqual(migrations.run(S, "settings"), [], "once")
        return S

    def test_a_new_install_starts_off(self):
        S = self.run_step({})
        self.assertNotIn("lb_share", S)
        with mock.patch.dict(SETTINGS, dict(ALL_ON)):
            SETTINGS.pop("lb_share", None)
            self.assertEqual(share_now()["lb"], False)

    def test_an_existing_install_keeps_it_on(self):
        S = self.run_step({"seen_version": "3.3.2"})
        self.assertIs(S["lb_share"], True)

    def test_an_existing_choice_stays(self):
        self.assertIs(self.run_step({"seen_version": "3.3.2", "lb_share": False})["lb_share"], False)
        self.assertIs(self.run_step({"seen_version": "3.3.2", "lb_share": True})["lb_share"], True)

    def test_last_in_the_list(self):
        from soe2 import migrations
        last = [s for s in migrations.STEPS if s[1] == "3.4.0"][-1]      # (3.4.1's steps come after it)
        self.assertEqual(last[:3], ("lb_share_kept_340", "3.4.0", "settings"))


def make_app(root):
    from test_setup_340 import make_app as base
    from soe2.app import App
    a = base(root)
    cls = type(a)

    class B(cls, CommunityPage):
        cm_sharing, cm_set_sharing, er_set = App.cm_sharing, App.cm_set_sharing, App.er_set
        cm_share_changed = er_ask = cm_ask = rm_open = mm_join = lambda self, *a, **k: None        # noqa: E731
        cy_paint = lambda self: None                                                              # noqa: E731
        _say = lambda self, *a, **k: None                                                         # noqa: E731
        features_apply = lambda self: None                                                        # noqa: E731
        alerts_toggle = lambda self, k, v: None                                                   # noqa: E731
        ov_enabled = lambda self: True                                                            # noqa: E731
        ov_enable = drawer_setup_pick = lambda self, x: None                                      # noqa: E731
        setup_then_ask = er_tick_once = lambda self: None                                         # noqa: E731
    b = B.__new__(B)
    b.__dict__.update(a.__dict__)
    return b


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class SetupPage(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("200x100+0+0")
        import gc
        self.addCleanup(gc.collect)
        self.addCleanup(self.root.destroy)
        from soe2 import style
        style.apply_look()
        p = mock.patch.dict(SETTINGS, {"league": ""})
        p.start()
        self.addCleanup(p.stop)
        for q in (mock.patch("soe2.config.load_json", lambda *a, **k: {}),
                  mock.patch("soe2.config.save_json", lambda *a, **k: True),
                  mock.patch("soe2.features_page.save_json", lambda *a, **k: True),
                  mock.patch("soe2.community_page.save_json", lambda *a, **k: True),
                  mock.patch("soe2.app.save_json", lambda *a, **k: True),
                  mock.patch("soe2.usage.save_json", lambda *a, **k: True),
                  mock.patch("soe2.online.usagestats_send.save_json", lambda *a, **k: True),
                  mock.patch("soe2.errorreports.save_json", lambda *a, **k: True)):
            q.start()
            self.addCleanup(q.stop)
        self.app = make_app(self.root)
        self.app.league_list = []

    def open(self, settings, feats=lambda k: True):
        SETTINGS.update(settings)
        with mock.patch("soe2.features.on", feats), mock.patch("soe2.features.shown", feats), \
                mock.patch("soe2.features.page_on", feats), \
                mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            w = self.app.features_picker()
        self.root.update()
        return w

    def boxes(self, parent):
        out = []

        def walk(x):
            for c in x.winfo_children():
                if isinstance(c, ttk.Checkbutton):
                    out.append(c)
                walk(c)
        walk(parent)
        return out

    def test_a_new_install_starts_all_off(self):
        SETTINGS.pop("lb_share", None)
        w = self.open(FRESH)
        self.assertEqual({k: v.get() for k, v in w.setup_state["share"].items()},
                         {"usage": False, "stats": False, "share": False, "lb": False, "errors": False})

    def test_a_rerun_starts_at_the_current_settings(self):
        w = self.open(dict(ALL_ON, lb_share=False))
        self.assertEqual({k: v.get() for k, v in w.setup_state["share"].items()},
                         {"usage": True, "stats": True, "share": True, "lb": False, "errors": True})

    def test_a_rerun_done_changes_nothing(self):
        w = self.open(ALL_ON)
        w.setup_done()
        self.assertEqual(share_now(), {"usage": True, "stats": True, "share": True, "lb": True, "errors": True})

    def test_done_sets_exactly_the_picks(self):
        """r98 step 7: tick only Help improve Stash of Exile, Done -> only that is on."""
        w = self.open(ALL_ON)
        for k, v in w.setup_state["share"].items():
            v.set(k == "errors")
        w.setup_done()
        self.assertEqual(share_now(), {"usage": False, "stats": False, "share": False, "lb": False, "errors": True})

    def test_done_updates_an_open_settings_page(self):
        SETTINGS.update(ALL_ON)
        page = tk.Frame(self.root)
        self.app.build_privacy_community(lambda *a, **k: tk.Frame(page))
        w = self.open({})
        for k, v in w.setup_state["share"].items():
            v.set(k == "errors")
        w.setup_done()
        self.assertEqual((self.app.usage_var.get(), self.app.cm_share_var.get(), self.app.cy_lb_var.get(),
                          self.app.er_var.get()), (False, False, False, True))

    def test_setup_rows_match_settings(self):
        """The same names, order and lines as Settings › Privacy & community › Data sharing, and its section line."""
        SETTINGS.update(FRESH)
        page = tk.Frame(self.root)
        notes = []

        def section(pg, title, note="", more=""):
            notes.append((title, note))
            f = tk.Frame(page)
            f.pack()
            return f
        self.app.build_privacy_community(section)
        self.assertIn(("Data sharing", CM.SHARE_SUB_SETTINGS), notes)
        settings = [str(b.cget("text")) for b in self.boxes(page)][:len(share_rows())]
        w = self.open({})
        w.setup_go(7)
        self.root.update()
        setup = [str(b.cget("text")) for b in self.boxes(w)]
        self.assertEqual(setup[:2], ["Automatic updates", "Share info"], "A115: one switch over the 5")
        setup = setup[2:]
        self.assertEqual(setup, settings)
        self.assertEqual(setup, [r[1] for r in share_rows()])
        texts = []

        def labels(x):
            for c in x.winfo_children():
                if c.winfo_class() == "Label":
                    texts.append(str(c.cget("text")))
                labels(c)
        labels(w)
        for _k, _n, line, _m in share_rows():
            self.assertIn(line, texts)
        from soe2.core import setup_rules as SR
        self.assertIn(SR.SHARE_LINE + "  ⓘ", texts, "the Settings section line is on the ⓘ")
        self.assertEqual(str(w.setup_next.cget("text")), "Done")

    def test_the_same_switch_style_as_settings(self):
        """Setup's Card.TCheckbutton and Settings' TCheckbutton draw the one ON | OFF switch."""
        s = ttk.Style(self.root)
        self.assertEqual(s.layout("Card.TCheckbutton"), s.layout("TCheckbutton"))

    def test_leaderboard_times_on_setup_never_asks_for_a_name(self):
        SETTINGS.update(dict(FRESH, lb_share=False))
        asked = []
        self.app.lb_share_var = tk.BooleanVar(self.root, value=False)
        self.app.lb_share_switch = lambda ask=True: asked.append(ask)
        w = self.open({})
        w.setup_state["share"]["lb"].set(True)
        w.setup_done()
        self.assertEqual(asked, [False])

    def test_the_other_pages_start_at_the_current_settings(self):
        self.app.helper_switch_on = lambda k: k != "ritual"
        self.app.drawer_cfg = lambda: {"shape": "full"}
        self.app.merged_layout = lambda: "panel"
        w = self.open({}, feats=lambda k: k not in ("overlay", "wealth"))
        st = w.setup_state
        w.setup_go(0)
        self.root.update()
        feats = {k: v.get() for k, v in st["feats"].items()}
        self.assertTrue(feats, "the features page has its boxes")
        self.assertEqual({k for k, v in feats.items() if not v}, {"wealth"} & set(feats))
        self.assertEqual(st["overlay"].get(), "yes", "a helper is on: the Overlay too (3.4.0 owner)")
        self.assertEqual({k: v.get() for k, v in st["helpers"].items()}, {"breach": True, "ritual": False,
                                                                          "music": True})
        self.assertEqual((st["shape"].get(), st["layout"]), ("full", "panel"))


class LeagueBadge(unittest.TestCase):
    def test_it_opens_settings_general(self):
        from soe2.app import App
        got = []

        class F:
            settings_open = lambda self, page, anchor=None: got.append((page, anchor))     # noqa: E731
        App.league_chip_click(F())
        self.assertEqual(got, [("General", "league")])

    def test_the_badge_is_bound_to_it(self):
        src = open(os.path.join(ROOT, "soe2", "app.py"), encoding="utf-8").read()
        self.assertIn('self.league_chip.bind("<Button-1>", lambda e: self.league_chip_click())', src)


if __name__ == "__main__":
    unittest.main()
