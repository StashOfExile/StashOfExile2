"""3.3.0 owner: Dashboard ↳ Calendar - the page."""
import datetime as dt
import os
import sys
import tkinter as tk
from tkinter import ttk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import calendar_data as CD  # noqa: E402
from soe2.core import linkscan as _LS  # noqa: E402
from soe2 import calendar_page, names, sidebar as SB  # noqa: E402
from soe2.modules.calendar import Calendar  # noqa: E402


class Where(unittest.TestCase):
    def test_it_is_a_child_of_dashboard_with_one_name(self):
        self.assertEqual(Calendar.parent, "dashboard")
        self.assertEqual(names.PAGES["calendar"], "Calendar")
        self.assertEqual(Calendar.title, "Calendar")
        self.assertNotIn("calendar", [k for _g, keys in SB.GROUPS for k in keys], "listed under its parent only")

    def test_it_is_in_the_page_list(self):
        from soe2 import modules
        import inspect
        self.assertIn("Calendar", inspect.getsource(modules.load))


def all_widgets(w):
    out = [w]
    for c in w.winfo_children():
        out += all_widgets(c)
    return out


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        from soe2 import style
        style.apply_look()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        CD.reset({})
        for target, repl in ((CD, ("save", lambda: True)), (calendar_page, ("save_json", lambda *a: True))):
            p = mock.patch.object(target, *repl)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(CD.reset)
        self.day = dt.date.today() + dt.timedelta(days=3)
        CD.set_board([{"id": "b1", "kind": "league", "name": "Start", "start": CD.at(self.day, 20), "end": 0,
                       "link": "https://example.com/x"}])

        class H(calendar_page.CalendarPage):
            def list_register(self, key, tree, delete=None, multi=True):
                self.reg = (key, delete)

            def dlg_parent(self):
                return self.root

            def share_is_admin(self):
                return self.admin

            def cal_plan_shown(self):
                return True

            def run_bg(self, work, done):
                return done(work())
        H.admin = getattr(self, "ADMIN", False)
        self.h = H()
        self.h.root = self.root
        self.body = tk.Frame(self.root)
        self.body.pack(fill="both", expand=True)
        self.addCleanup(self.body.destroy)
        with mock.patch.object(self.root, "after", lambda *a, **k: None):
            self.h.build_calendar(self.body)
        self.h.cal_day = self.day
        self.h.cal_ym = (self.day.year, self.day.month)
        self.h.cal_refresh()
        self.root.update()

    def buttons(self, frame=None):
        return {str(b.cget("text")): b for b in all_widgets(frame or self.body) if isinstance(b, ttk.Button)}

    def test_search_is_first_and_at_most_one_orange_button(self):
        bar = self.body.winfo_children()[0]
        kids = [w for w in bar.winfo_children() if w.winfo_manager()]
        entries = [w for w in kids if isinstance(w, ttk.Entry)]
        self.assertTrue(entries and kids.index(entries[0]) <= 1, "search box first, after its magnifier")
        orange = [str(b.cget("text")) for b in all_widgets(self.body)
                  if isinstance(b, ttk.Button) and str(b.cget("style")) == "Primary.TButton"]
        self.assertEqual(orange, [], "3.4.0: Add Reminder is gone; the page has no orange button")

    def test_every_kind_filter_says_a_mark_a_tick_and_a_word(self):
        for kind, lab in self.h.cal_kind_lbls.items():
            self.assertEqual(lab.cget("text"), f"✓ {CD.mark(kind)} {CD.FILTER_WORDS[kind]}")
        self.h.cal_kind_flip("league")
        self.assertTrue(self.h.cal_kind_lbls["league"].cget("text").startswith("– "), "hidden is said, not only dimmed")
        self.assertEqual(self.h.cal_events(), [])
        self.h.cal_kind_flip("league")

    def test_buttons_that_cannot_work_are_grey(self):
        b = self.buttons(self.h.cal_day_box)
        self.assertFalse(b["Open Link"].instate(["disabled"]))
        CD.set_board([{"id": "b2", "kind": "race", "name": "Race", "start": CD.at(self.day, 9), "end": 0}])
        self.h.cal_pick = "b2"
        self.h.cal_refresh()
        b = self.buttons(self.h.cal_day_box)
        self.assertTrue(b["Open Link"].instate(["disabled"]), "no link, so nothing to open")

    def test_no_reminder_parts_are_left(self):
        """3.4.0 owner: reminders only worked while the app was open, so they are gone."""
        said = []
        for w in all_widgets(self.body):
            try:
                said.append(str(w.cget("text")))
            except tk.TclError:
                pass
        for gone in ("Add Reminder", "Change Reminder", "Only with a reminder", "Delete", "Undo"):
            self.assertNotIn(gone, said)
        self.assertNotIn("Reminder", [self.h.cal_tv.heading(c, "text") for c in self.h.cal_tv["columns"]])
        self.assertEqual(self.h.reg, ("calendar", None), "no Delete for the list")
        for gone in ("cal_add", "cal_change_reminder", "cal_delete", "cal_fire", "cal_remind_me", "_cal_lead_boxes"):
            self.assertFalse(hasattr(self.h, gone), gone)
        for gone in ("remind_set_words", "DEFAULT_LEADS"):
            self.assertFalse(hasattr(calendar_page, gone), gone)

    def test_the_list_and_the_day_show_the_countdown(self):
        """The countdown stays: 'in 11 days' in the list's When column and on the day's Starts line."""
        day = dt.date.today() + dt.timedelta(days=11)
        CD.set_board([{"id": "b5", "kind": "league", "name": "Launch", "start": CD.at(day, 20), "end": 0}])
        self.h.cal_view.pick("List", notify=False)
        self.h.cal_view_changed(save=False)
        self.assertEqual(self.h.cal_tv.item("b5", "values")[2], "in 11 days")
        self.h.cal_day, self.h.cal_ym, self.h.cal_pick = day, (day.year, day.month), None
        self.h.cal_refresh()
        said = [str(w.cget("text")) for w in all_widgets(self.h.cal_day_box) if isinstance(w, tk.Label)]
        self.assertTrue(any(t.endswith("· in 11 days") for t in said), said)
        self.assertNotIn("Reminder", said)

    def test_a_day_with_nothing_says_so(self):
        self.h.cal_day = self.day + dt.timedelta(days=40)
        self.h.cal_refresh()
        self.assertTrue(self.h.cal_empty.winfo_manager())
        self.assertIn("Nothing on this day", self.h.cal_empty.cget("text"))
        self.assertEqual(self.buttons(self.h.cal_day_box), {})

    def test_the_month_grid_draws_each_event_with_its_mark(self):
        self.h.cal_grid.config(width=700, height=500)
        self.root.update()
        self.h.cal_draw()
        texts = [self.h.cal_grid.itemcget(i, "text") for i in self.h.cal_grid.find_all()
                 if self.h.cal_grid.type(i) == "text"]
        self.assertTrue(any(t.startswith("◆ League") for t in texts), texts)
        self.assertEqual(len(self.h.cal_cells) % 7, 0)
        self.assertTrue(any(str(self.day.day) == t.split(" ")[0] for t in texts))

    def test_right_click_on_a_day_offers_what_its_event_takes(self):
        self.h.cal_grid.config(width=700, height=500)
        self.root.update()
        self.h.cal_draw()
        x0, y0, x1, y1, day = next(c for c in self.h.cal_cells if c[4] == self.day)

        class E:
            x, y, x_root, y_root = (x0 + x1) / 2, (y0 + y1) / 2, 0, 0
        with mock.patch("tkinter.Menu.tk_popup", lambda *a, **k: None):
            self.h.cal_day = self.day + dt.timedelta(days=30)
            self.h.cal_grid_menu(E)
        self.assertEqual(self.h.cal_day, self.day, "the day under the mouse is picked")
        m = self.h.cal_day_menu
        labels = [m.entrycget(i, "label") for i in range(m.index("end") + 1) if m.type(i) == "command"]
        self.assertEqual(labels[:1] if self.h.admin else labels, ["Open Link"])
        self.assertEqual(str(m.entrycget(0, "state")), "normal", "the event has a link")

    def test_the_month_waits_for_its_real_size(self):
        """3.3.0 owner: the first open drew one tiny square. No size yet means nothing is drawn, and it tries again."""
        again = []
        self.h.cal_grid.config(width=1, height=1)
        self.h.cal_grid.pack_propagate(False)
        with mock.patch.object(self.h.cal_grid, "winfo_width", lambda: 1), \
                mock.patch.object(self.h, "cal_draw_soon", lambda tries=0: again.append(tries)):
            self.h.cal_draw()
        self.assertEqual(self.h.cal_cells, [], "no squashed grid")
        self.assertEqual(self.h.cal_grid.find_all(), ())
        self.assertEqual(again, [1], "it draws again once it has a size")
        with mock.patch.object(self.h.cal_grid, "winfo_width", lambda: 1), \
                mock.patch.object(self.h, "cal_draw_soon", lambda tries=0: again.append(tries)):
            self.h.cal_draw(tries=40)
        self.assertEqual(again, [1], "and gives up quietly, never a loop")

    def test_add_to_league_plan_makes_one_goal_you_tick(self):
        from soe2 import focus as F
        goals = []
        with mock.patch.object(F, "cfg", lambda: {"goals": goals}), mock.patch.object(F, "save", lambda: True):
            b = self.buttons(self.h.cal_day_box)["Add to League Plan"]
            self.assertFalse(b.instate(["disabled"]))
            g = self.h.cal_to_plan()
            self.assertEqual(g["text"], f"Be ready for Start · {CD.day_words(self.day)}")
            self.assertIsNone(g["target_kind"], "a goal you tick: the app cannot see a league start")
            self.assertIsNone(self.h.cal_to_plan(), "not twice")
            self.assertEqual(len(goals), 1)
            b = self.buttons(self.h.cal_day_box)
            self.assertTrue(b["✓ In League Plan"].instate(["disabled"]), "said in words, and grey")
            goals[0]["done"] = True
            self.h.cal_refresh()
            self.assertIn("Add to League Plan", self.buttons(self.h.cal_day_box), "ticked off: it can be added again")

    def click(self, day, shift=False):
        self.h.cal_grid.config(width=700, height=500)
        self.root.update()
        self.h.cal_draw()
        x0, y0, x1, y1, _d = next(c for c in self.h.cal_cells if c[4] == day)

        class E:
            x, y, x_root, y_root, state = (x0 + x1) / 2, (y0 + y1) / 2, 0, 0, 1 if shift else 0
        return E

    def month_days(self, a, b):
        """Two days of the shown month, a and b days after its 10th: always on the grid together."""
        y, m = self.h.cal_ym
        return dt.date(y, m, 10 + a), dt.date(y, m, 10 + b)

    def test_shift_click_picks_a_range(self):
        d1, d2 = self.month_days(0, 3)
        self.h.cal_grid_click(self.click(d1))
        self.assertEqual(self.h.cal_range(), (d1, d1))
        self.h.cal_grid_click(self.click(d2, shift=True))
        self.assertEqual(self.h.cal_range(), (d1, d2))
        self.assertEqual(self.h.cal_range_words(), f"{CD.day_words(d1)} to {CD.day_words(d2)}")
        self.h.cal_draw()
        lit = [i for i in self.h.cal_grid.find_all() if self.h.cal_grid.type(i) == "rectangle"]
        self.assertGreaterEqual(len(lit), 4, "every day in the range is lit")

    def test_shift_click_backwards_and_a_plain_click_ends_the_range(self):
        d1, d2 = self.month_days(5, 1)
        self.h.cal_grid_click(self.click(d1))
        self.h.cal_grid_click(self.click(d2, shift=True))
        self.assertEqual(self.h.cal_range(), (d2, d1), "first and last, whichever was clicked first")
        self.h.cal_grid_click(self.click(d2))
        self.assertEqual(self.h.cal_range(), (d2, d2))

    def test_right_click_inside_a_range_keeps_it(self):
        d1, d2 = self.month_days(0, 3)
        self.h.cal_grid_click(self.click(d1))
        self.h.cal_grid_click(self.click(d2, shift=True))
        with mock.patch("tkinter.Menu.tk_popup", lambda *a, **k: None):
            self.h.cal_grid_menu(self.click(d1 + dt.timedelta(days=1)))
            self.assertEqual(self.h.cal_range(), (d1, d2))
            self.h.cal_grid_menu(self.click(d2 + dt.timedelta(days=2)))
        self.assertEqual(self.h.cal_range(), (d2 + dt.timedelta(days=2),) * 2, "outside it: that day alone")

    def big(self):
        """A window with room for several lines a day."""
        self.root.geometry("1200x900")
        self.addCleanup(self.root.geometry, "")
        self.root.update()

    def bars(self):
        cv = self.h.cal_grid
        return [cv.coords(i) for i in cv.find_withtag("calbar") if cv.type(i) == "rectangle"]

    def test_an_event_of_several_days_is_one_bar_across_them(self):
        self.big()
        y, m = self.h.cal_ym
        mon = next(w[0] for w in CD.weeks(y, m) if w[0].month == m and w[6].month == m)
        CD.set_board([
            {"id": "b1", "kind": "drops", "name": "Long", "start": CD.at(mon, 11), "end": CD.at(mon + dt.timedelta(days=4), 3)},
            {"id": "b2", "kind": "sale", "name": "Sale", "start": CD.at(mon + dt.timedelta(days=1), 1),
             "end": CD.at(mon + dt.timedelta(days=2), 9)},
            {"id": "b3", "kind": "league", "name": "One day", "start": CD.at(mon, 20), "end": 0}])
        self.h.cal_draw()
        cell = {c[4]: c for c in self.h.cal_cells}
        got = sorted(self.bars())
        self.assertEqual(len(got), 2, "one bar each, never one per day")
        self.assertAlmostEqual(got[0][0], cell[mon][0] + 1, delta=1)
        self.assertAlmostEqual(got[0][2], cell[mon + dt.timedelta(days=4)][2], delta=1)
        self.assertGreaterEqual(got[1][1], got[0][3], "two on the same day, one under the other")
        cv = self.h.cal_grid
        words = [cv.itemcget(i, "text") for i in cv.find_all() if cv.type(i) == "text"]
        self.assertEqual(sum("Long" in w for w in words), 1, "its words once a week")
        self.assertTrue(any(w.startswith(CD.mark("drops")) for w in words), "the kind's mark, not color alone")
        self.assertTrue(any("One day" in w or w.startswith(CD.mark("league")) for w in words))

    def test_a_bar_runs_on_in_the_next_week_and_stops_at_the_month(self):
        y, m = self.h.cal_ym
        weeks = [[d for d in w if d.month == m] for w in CD.weeks(y, m)]
        CD.set_board([{"id": "b1", "kind": "drops", "name": "Long", "start": CD.at(weeks[0][0] - dt.timedelta(days=9), 11),
                       "end": CD.at(weeks[2][1], 3)}])
        self.h.cal_draw()
        self.assertEqual(len(self.bars()), 3)

    def test_the_words_on_a_bar_read_in_every_theme(self):
        from soe2 import themes
        from soe2.style import contrast
        for pack in themes.load_packs().values():
            C = pack.legacy()
            with mock.patch.dict(calendar_page.C, C):
                for kind in CD.KINDS:
                    self.assertGreaterEqual(contrast(*calendar_page.bar_colors(kind)), 4.5, (pack, kind))

    def test_a_full_day_says_how_many_more(self):
        y, m = self.h.cal_ym
        mon = next(w[0] for w in CD.weeks(y, m) if w[0].month == m and w[6].month == m)
        CD.set_board([{"id": f"b{i}", "kind": "event", "name": f"E{i}", "start": CD.at(mon, 1),
                       "end": CD.at(mon + dt.timedelta(days=1), 9)} for i in range(30)])
        self.h.cal_draw()
        cv, cell = self.h.cal_grid, {c[4]: c for c in self.h.cal_cells}
        shown = len(self.bars())
        words = [cv.itemcget(i, "text") for i in cv.find_all() if cv.type(i) == "text"]
        self.assertEqual(words.count(f"+ {30 - shown} more"), 2, "on both of its days")
        self.assertLessEqual(max(b[3] for b in self.bars()), cell[mon][3], "never past the day's box")

    def test_the_overlay_line_has_one_switch_and_is_off_until_turned_on(self):
        from soe2.config import SETTINGS
        self.addCleanup(SETTINGS.pop, "cal_overlay", None)
        SETTINGS.pop("cal_overlay", None)
        CD.set_board([{"id": "b1", "kind": "league", "name": "Start", "start": CD.at(self.day, 20), "end": 0}])
        self.assertEqual(self.h.cal_overlay_text(), "", "off as the app comes")
        switches = [w for w in all_widgets(self.body) if isinstance(w, ttk.Checkbutton)]
        self.assertTrue(switches)
        self.assertEqual([str(w.cget("text")) for w in switches], ["Next event on the overlay", "Happening Now popups"],
                         "A47: one overlay switch; the popups have their own")
        built = []
        self.h.mg_win, self.h.goal_rows, self.h.tk_ov_lbls = object(), [], {}
        self.h.goalbar_rows = lambda: ["calendar"] if self.h.cal_overlay_text() else []
        self.h.goalbar_build = lambda: (built.append(1), setattr(self.h, "goal_rows", self.h.goalbar_rows()))
        self.h.cal_ov_var.set(True)
        self.h.cal_overlay_switch()
        self.assertTrue(SETTINGS["cal_overlay"])
        self.assertEqual(self.h.cal_overlay_text(), "◆ League: Start · in 3 days")
        self.assertEqual(built, [1], "the line appears: the overlay's lines are built once")
        self.h.cal_overlay_sync()
        self.h.cal_overlay_sync()
        self.assertEqual(built, [1], "no rebuild while nothing comes or goes: no flicker")
        self.h.cal_ov_var.set(False)
        self.h.cal_overlay_switch()
        self.assertEqual(built, [1, 1], "and once more when it goes")
        self.assertEqual(self.h.cal_overlay_text(), "")
        self.h.mg_win = None

    def test_no_parenthesis_in_what_the_page_says(self):
        for w in all_widgets(self.body):
            try:
                t = str(w.cget("text"))
            except tk.TclError:
                continue
            self.assertNotIn("(", t, t)


class AdminPage(Page):
    ADMIN = True

    def test_buttons_that_cannot_work_are_grey(self):
        b = self.buttons(self.h.cal_day_box)
        self.assertFalse(b["Edit Event"].instate(["disabled"]))
        self.assertFalse(b["Delete Event"].instate(["disabled"]))
        self.assertFalse(b["Open Link"].instate(["disabled"]))

    def test_time_is_picked_never_typed(self):
        """3.3.0 owner: the time box took any typing. Pickers in the app clock's own format, for Starts and Ends."""
        for h24, per_time in ((True, 2), (False, 3)):
            with mock.patch.object(CD, "h24", lambda v=h24: v):
                dlg = self.h.cal_post()
                boxes = [w for w in all_widgets(dlg) if isinstance(w, ttk.Combobox)]
                self.assertEqual(len(boxes), 1 + 2 * per_time, "Kind, then a time for Starts and Ends")
                self.assertTrue(all(str(b.cget("state")) == "readonly" for b in boxes), "nothing can be typed")
                typed = [w for w in all_widgets(dlg) if isinstance(w, ttk.Entry) and not isinstance(w, ttk.Combobox)]
                self.assertEqual(len(typed), 3, "only Name, Link and Note are typed")
                dlg.destroy()

    def test_right_click_on_a_day_offers_open_link_then_admin(self):
        self.h.cal_grid.config(width=700, height=500)
        self.root.update()
        self.h.cal_draw()
        x0, y0, x1, y1, _d = next(c for c in self.h.cal_cells if c[4] == self.day)

        class E:
            x, y, x_root, y_root = (x0 + x1) / 2, (y0 + y1) / 2, 0, 0
        with mock.patch("tkinter.Menu.tk_popup", lambda *a, **k: None):
            self.h.cal_grid_menu(E)
        m = self.h.cal_day_menu
        labels = [m.entrycget(i, "label") for i in range(m.index("end") + 1) if m.type(i) == "command"]
        self.assertEqual(labels[0], "Open Link")
        self.assertEqual(labels[-3:], ["Admin: Post Event…", "Admin: Edit Event…", "Admin: Delete Event"])

    def test_post_event_is_there_and_still_one_orange_button(self):
        self.assertTrue(self.h.cal_post_btn.winfo_manager())
        self.assertNotEqual(str(self.h.cal_post_btn.cget("style")), "Primary.TButton")

    def test_posting_sends_one_checked_event_and_reads_the_list_again(self):
        sent, pulls = [], []
        new = {"id": "b9", "kind": "race", "name": "Launch race", "start": CD.at(self.day, 20), "end": 0}
        with mock.patch("soe2.board.event_save", lambda body, eid=None: (sent.append((body, eid)), (True, {}))[1]), \
                mock.patch.object(CD, "pull", lambda call=None: (pulls.append(1), CD.clean_board_rows([new]))[1]), \
                mock.patch.object(CD, "h24", lambda: True):
            dlg = self.h.cal_post()
            v = dlg.cal_vars
            dlg.cal_save()
            self.assertEqual(v["msg"].cget("text"), "Pick what kind of event it is.")
            self.assertEqual(sent, [], "nothing is sent until it is right")
            v["kind"].set("⚑ Race")
            v["name"].set("Launch race")
            v["link"].set("http://not-secure.example")
            dlg.cal_save()
            self.assertEqual(v["msg"].cget("text"), "The link must start with https://")
            v["link"].set("")
            dlg.cal_save()
        self.assertEqual(sent, [({"kind": "race", "name": "Launch race", "start": int(CD.at(self.day, 20)), "end": 0,
                                  "link": "", "note": ""}, None)])
        self.assertFalse(dlg.winfo_exists(), "the box closes once the board said yes")
        self.assertEqual(pulls, [1])
        self.assertEqual([e["id"] for e in CD.events()], ["b9"], "the Calendar shows what the board now has")

    def test_a_new_link_is_held_while_the_link_scan_is_off(self):
        from soe2.core import linkscan as LS
        sent, held = [], []
        with mock.patch("soe2.board.event_save", lambda body, eid=None: (sent.append((body, eid)), (True, {}))[1]), \
                mock.patch.object(LS, "_save", lambda d: held.append(list(d["held"]))), \
                mock.patch.object(LS, "ON", False), mock.patch.object(CD, "h24", lambda: True):
            LS.forget()
            dlg = self.h.cal_post()
            v = dlg.cal_vars
            v["kind"].set("⚑ Race")
            v["name"].set("Launch race")
            v["link"].set("https://1.2.3.4/x")
            dlg.cal_save()
            self.assertEqual(v["msg"].cget("text"), "The link: No IP address.")
            v["link"].set("https://example.com/race")
            dlg.cal_save()
            self.assertEqual(v["msg"].cget("text"), "Links can't be posted yet. Leave it empty.")
            dlg.destroy()
        LS.forget()
        self.assertEqual(sent, [], "a held link is not posted")
        self.assertEqual(held, [["https://example.com/race"]], "it is saved as not checked yet")

    def test_post_event_takes_a_picked_range(self):
        d1, d2 = self.month_days(0, 4)
        self.h.cal_grid_click(self.click(d1))
        self.h.cal_grid_click(self.click(d2, shift=True))
        sent = []
        with mock.patch("soe2.board.event_save", lambda body, eid=None: (sent.append(body), (True, {}))[1]), \
                mock.patch.object(CD, "pull", lambda call=None: None), mock.patch.object(CD, "h24", lambda: True):
            dlg = self.h.cal_post()
            self.assertTrue(dlg.cal_vars["has_end"].get(), "a range: It has an end is ticked")
            dlg.cal_vars["kind"].set("▶ Twitch Drops")
            dlg.cal_vars["name"].set("Launch drops")
            dlg.cal_save()
        self.assertEqual((CD.local_day(sent[0]["start"]), CD.local_day(sent[0]["end"])), (d1, d2))

    def ends_shows(self, dlg):
        """The word Ends, its day and its time are on screen."""
        dlg.update()
        return bool(dlg.cal_vars["ends"].winfo_ismapped())

    def test_it_has_an_end_off_hides_the_ends_part(self):
        """A146, owner: the word Ends, the date and the time stayed with It has an end off."""
        start = CD.at(self.day, 12)
        for end in (0, start + 3 * 86400):
            ev = {"id": "b7", "kind": "drops", "name": "Drops", "start": start, "end": end, "link": "", "note": ""}
            dlg = self.h.cal_post(ev)
            self.assertEqual(self.ends_shows(dlg), bool(end), "as the event has it")
            self.assertIn("Ends", [w.cget("text") for w in all_widgets(dlg.cal_vars["ends"]) if isinstance(w, tk.Label)])
            order = [str(w) for w in dlg.pack_slaves()]
            dlg.cal_vars["has_end"].set(not end)
            self.assertEqual(self.ends_shows(dlg), not end)
            dlg.cal_vars["has_end"].set(bool(end))
            self.assertEqual(self.ends_shows(dlg), bool(end))
            self.assertEqual([str(w) for w in dlg.pack_slaves()], order, "back in the same place")
            dlg.destroy()

    def test_the_board_s_no_is_shown_in_the_box(self):
        with mock.patch("soe2.board.event_save", lambda body, eid=None: (False, "admins only")), \
                mock.patch.object(CD, "h24", lambda: True):
            dlg = self.h.cal_post()
            dlg.cal_vars["kind"].set("◆ League")
            dlg.cal_vars["name"].set("x")
            dlg.cal_save()
            self.assertEqual(dlg.cal_vars["msg"].cget("text"), "admins only")
            self.assertTrue(dlg.winfo_exists())
        for said in ("The board answered 404.", "not found"):   # the live board's own words, from the owner's test
            with mock.patch("soe2.board.event_save", lambda body, eid=None, s=said: (False, s)):
                dlg.cal_vars["msg"].config(text="")
                dlg.cal_save()
                self.assertIn("does not have the Calendar yet", dlg.cal_vars["msg"].cget("text"), said)
        dlg.destroy()

    def test_edit_sends_the_board_number_and_delete_asks_first(self):
        sent, gone = [], []
        with mock.patch("soe2.board.event_save", lambda body, eid=None: (sent.append(eid), (True, {}))[1]), \
                mock.patch("soe2.board.event_delete", lambda eid: (gone.append(eid), (True, {}))[1]), \
                mock.patch.object(CD, "pull", lambda call=None: None), mock.patch.object(CD, "h24", lambda: True):
            CD.set_board([{"id": "b4", "kind": "league", "name": "Start", "start": CD.at(self.day, 20), "end": 0}])
            self.h.cal_pick = None
            self.h.cal_refresh()
            self.h.cal_edit_event()
            box = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
            self.assertEqual(box.cal_vars["name"].get(), "Start")
            box.cal_save()
            self.assertEqual(sent, [4])
            with mock.patch("tkinter.messagebox.askyesno", lambda *a, **k: False):
                self.assertFalse(self.h.cal_delete_event())
            self.assertEqual(gone, [])
            with mock.patch("tkinter.messagebox.askyesno", lambda *a, **k: True):
                self.assertTrue(self.h.cal_delete_event())
            self.assertEqual(gone, [4])


    def test_drafts_review_makes_it_live_and_dismiss_drops_it(self):
        drafts = [{"id": "b20", "kind": "drops", "name": "Covens Twitch Drops", "start": CD.at(self.day, 12), "end": 0,
                   "link": "https://store.steampowered.com/news/app/238960", "note": "Drafted from Steam news."},
                  {"id": "b21", "kind": "league", "name": "Play on December 11", "start": CD.at(self.day, 12), "end": 0}]
        saved, gone, checks = [], [], []

        def save(body, eid=None):
            saved.append((body["name"], eid))
            drafts[:] = [d for d in drafts if d["id"] != f"b{eid}"]
            return True, {}

        def delete(eid):
            gone.append(eid)
            drafts[:] = [d for d in drafts if d["id"] != f"b{eid}"]
            return True, {}
        with mock.patch("soe2.board.event_drafts", lambda: (True, {"events": list(drafts)})), \
                mock.patch("soe2.board.event_save", save), mock.patch("soe2.board.event_delete", delete), \
                mock.patch("soe2.board.event_check", lambda: (checks.append(1), (True, {"added": 0}))[1]), \
                mock.patch.object(CD, "pull", lambda call=None: None), mock.patch.object(CD, "h24", lambda: True):
            dlg = self.h.cal_drafts()
            p = dlg.cal_parts
            self.assertEqual(list(p["tv"].get_children()), ["b20", "b21"])
            self.assertTrue(p["review"].instate(["disabled"]) and p["dismiss"].instate(["disabled"]),
                            "grey until a draft is picked")
            self.assertEqual(str(p["review"].cget("style")), "Primary.TButton")
            p["tv"].selection_set("b20")
            self.root.update()
            self.assertFalse(p["review"].instate(["disabled"]))
            before = set(self.root.winfo_children())
            p["do_review"]()
            box = next(w for w in self.root.winfo_children() if w not in before)
            self.assertEqual(box.title(), "Review Draft")
            self.assertEqual(box.cal_vars["name"].get(), "Covens Twitch Drops")
            self.assertEqual(box.cal_vars["kind"].get(), "▶ Twitch Drops")
            self.assertIn("Save as Draft", self.buttons(box))
            kept = []

            def keep(body, eid):
                kept.append((body["name"], eid))
                return True, {}
            box.cal_vars["name"].set("Covens Drops")
            with mock.patch("soe2.board.event_keep_draft", keep):
                box.cal_keep()
            self.assertEqual(kept, [("Covens Drops", 20)], "Save as Draft keeps it a draft")
            self.assertEqual(saved, [], "nothing went live")
            self.assertFalse(box.winfo_exists())
            self.assertEqual(list(p["tv"].get_children()), ["b20", "b21"], "it stays in Drafts")
            p["tv"].selection_set("b20")
            before = set(self.root.winfo_children())
            p["do_review"]()
            box = next(w for w in self.root.winfo_children() if w not in before)
            box.cal_save()
            self.assertEqual(saved, [("Covens Twitch Drops", 20)], "saving a draft is what posts it")
            self.assertEqual(list(p["tv"].get_children()), ["b21"], "the list is read again")
            p["tv"].selection_set("b21")
            p["do_dismiss"]()
            self.assertEqual(gone, [21])
            self.assertEqual(list(p["tv"].get_children()), [])
            self.assertIn("No drafts", p["msg"].cget("text"))
            p["check"]()
            self.assertEqual(checks, [1])
            self.assertIn("Checked Steam: 0 new", p["msg"].cget("text"))
            dlg.destroy()
        with mock.patch("soe2.board.event_drafts", lambda: (False, "not found")):
            dlg = self.h.cal_drafts()
            self.assertIn("does not have the Calendar yet", dlg.cal_parts["msg"].cget("text"))
            dlg.destroy()


    def test_new_drafts_raise_a_toast_once_per_id(self):
        said = []
        self.h.app_toast = lambda text, title="", actions=(), secs=None, colour=None, kind=None: said.append(
            (title, text, [a[0] for a in actions], secs))
        self.h.cal_drafts_set(2, ["b1", "b2"])
        self.assertEqual(said, [("Calendar Drafts", "2 drafts to review.", ["Review"], 120)])
        self.h.cal_drafts_set(2, ["b1", "b2"])
        self.assertEqual(len(said), 1, "the same drafts are told once")
        self.h.cal_drafts_set(2, ["b1", "b3"])
        self.assertEqual(len(said), 2, "one went, a new one came: the count is the same, still told")
        self.h.cal_drafts_set(1, ["b3"])
        self.h.cal_drafts_set(2, ["b3", "b1"])
        self.assertEqual(len(said), 2, "a draft told before is not told again")
        self.h.cal_drafts_set(1, ["b9"])
        self.assertEqual(said[-1][1], "1 draft to review.")
        self.h.cal_drafts_set(1)
        self.assertEqual(len(said), 3, "a count with no ids tells nothing")
        opened = []
        self.h.shell = type("S", (), {"open": lambda s, k: opened.append(k), "modules": {}})()
        self.h.cal_drafts = lambda: opened.append("drafts")
        self.h.cal_drafts_review()
        self.assertEqual(opened, ["calendar", "drafts"])

    def test_no_drafts_toast_while_the_drafts_box_is_open(self):
        said = []
        self.h.app_toast = lambda *a, **k: said.append(a)
        with mock.patch("soe2.board.event_drafts", lambda: (True, {"events": [
                {"id": "b40", "kind": "drops", "name": "A", "start": 5}]})):
            dlg = self.h.cal_drafts()
            self.h.cal_drafts_pull()
            self.assertEqual(said, [], "the admin is looking at them")
            dlg.destroy()
            self.h.cal_drafts_pull()
        self.assertEqual(said, [], "seen in the box: told")

    def test_enter_in_review_draft_never_posts(self):
        ev = {"id": "b20", "kind": "drops", "name": "Drops", "start": CD.at(self.day, 12), "end": 0}
        posted, kept = [], []
        with mock.patch("soe2.board.event_save", lambda body, eid=None: (posted.append(eid), (True, {}))[1]), \
                mock.patch("soe2.board.event_keep_draft", lambda body, eid: (kept.append(eid), (True, {}))[1]), \
                mock.patch.object(CD, "pull", lambda call=None: None):
            box = self.h.cal_post(ev, draft=True)
            box.update()
            box.focus_force()
            box.update()
            (box.focus_get() or box).event_generate("<Return>", when="now")
            self.root.update()
        self.assertEqual(posted, [])
        self.assertEqual(kept, [20], "Enter saves it as a draft")

    def test_edit_and_post_boxes_have_no_save_as_draft(self):
        dlg = self.h.cal_post()
        self.assertNotIn("Save as Draft", self.buttons(dlg))
        dlg.destroy()

    def test_waiting_drafts_are_said_in_words_on_the_button(self):
        self.assertEqual(self.h.cal_drafts_btn.cget("text"), "Drafts")
        with mock.patch("soe2.board.event_drafts", lambda: (True, {"events": [
                {"id": "b30", "kind": "drops", "name": "A", "start": 5}, {"id": "b31", "kind": "league", "name": "B", "start": 5}]})):
            self.h.cal_drafts_pull()
        self.assertEqual(self.h.cal_drafts_count(), 2)
        self.assertEqual(self.h.cal_drafts_btn.cget("text"), "● Drafts: 2 to review", "a mark and words, not a color")
        self.assertNotEqual(str(self.h.cal_drafts_btn.cget("style")), "Primary.TButton", "still one orange button")
        with mock.patch("soe2.board.event_drafts", lambda: (False, "down")):
            self.h.cal_drafts_pull()
        self.assertEqual(self.h.cal_drafts_count(), 2, "a board that does not answer changes nothing")
        self.h.cal_drafts_set(0)
        self.assertEqual(self.h.cal_drafts_btn.cget("text"), "Drafts")


class NotAdmin(Page):
    def test_no_admin_parts_for_everyone_else(self):
        self.assertFalse(self.h.cal_post_btn.winfo_manager())
        self.assertNotIn("Edit Event", self.buttons(self.h.cal_day_box))
        self.assertIsNone(self.h.cal_post())
        self.assertIsNone(self.h.cal_drafts())
        self.assertFalse(self.h.cal_drafts_btn.winfo_manager())
        with mock.patch("soe2.board.event_drafts", lambda: self.fail("only an admin asks the board for drafts")):
            self.h.cal_drafts_pull()
        self.h.app_toast = lambda *a, **k: self.fail("no drafts toast for everyone else")
        self.h.cal_drafts_set(5, ["b1", "b2"])
        self.assertEqual(self.h.cal_drafts_count(), 0)
        self.assertIsNone(self.h.cal_delete_event())
        self.assertFalse(any(a and str(a[0]).startswith("Admin") for a in self.h.cal_menu_actions()))


def setUpModule():
    """These tests are about the page, not the link safety scan: links count as checked."""
    global _scan
    _scan = mock.patch.object(_LS, "clickable", lambda url, field: bool(url))
    _scan.start()


def tearDownModule():
    _scan.stop()


if __name__ == "__main__":
    unittest.main()
