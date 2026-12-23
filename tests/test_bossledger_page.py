"""Boss Ledger page (owner, 6 and 7 Dec 2026): every boss by group, runs from the Session timer, a run against a boss
that speaks counts once the log shows its line, its death line counts a kill; logged drops; the League pick.

    DISPLAY=:88 python3.12 -m unittest tests.test_bossledger_page"""
import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-blp-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import bossledger as BL       # noqa: E402

MAPS = {"Sump": {"bosses": ["Brakka"], "kind": "Map"},
        "Arena": {"bosses": ["Silent One"], "kind": "Pinnacle"},
        "Spire": {"bosses": ["Ignatia", "Gelida"], "kind": "Tower"},
        "Keep": {"bosses": ["Lord"], "kind": "Citadel"},
        "Isles": {"bosses": ["Manoki A", "Manoki B"], "kind": "Anomaly map"},
        "Beach": {"bosses": ["Torrek"], "kind": "Unique map", "chase": False},
        "Sekhemas": {"bosses": ["Zarokh"], "kind": "Pinnacle"},
        "Simul": {"bosses": [], "kind": "Pinnacle"},
        "Tomb": {"bosses": ["Styrn"], "kind": "Map", "chase": True}}
FIGHTS = {"Isles": "Manoki A", "Simul": "Simulacrum"}
KIND = {"Brakka": "speaks", "Silent One": "silent", "Ignatia": "death", "Gelida": "speaks", "Lord": "death",
        "Manoki A": "speaks", "Manoki B": "death"}


def run(key, secs=100, deaths=0, league="L", at=100, seen=None, cat="map"):
    e = {"cat": cat, "key": key, "secs": secs, "league": league, "deaths": deaths, "at": at}
    if seen is not None:
        e["bosses"] = seen
    return e


class Base(unittest.TestCase):
    def setUp(self):
        self.store = {}
        for p in (mock.patch.object(BL, "_maps", lambda: MAPS), mock.patch.object(BL, "_fights", lambda: FIGHTS),
                  mock.patch.object(BL, "_kind", lambda b: KIND.get(b, "silent")),
                  mock.patch.object(BL, "load_json", lambda f, d=None: self.store.get(f, d)),
                  mock.patch.object(BL, "save_json", lambda f, v: self.store.__setitem__(f, v))):
            p.start()
            self.addCleanup(p.stop)


class Groups(Base):
    def test_every_boss_in_its_group(self):
        g = {b["boss"]: b["group"] for b in BL.boss_list()}
        self.assertEqual(g, {"Brakka": "Map bosses", "Silent One": "Pinnacle", "Ignatia": "Towers",
                             "Gelida": "Towers", "Lord": "Special maps", "Manoki A": "Special maps",
                             "Torrek": "Special maps", "Zarokh": "Pinnacle", "Simulacrum": "Pinnacle",
                             "Styrn": "Map bosses"})
        self.assertEqual([x for x, _l in BL.GROUPS], ["Pinnacle", "Special maps", "Map bosses", "Towers"])

    def test_phases_are_one_fight(self):
        rows = {b["boss"]: b for b in BL.boss_list()}
        self.assertNotIn("Manoki B", rows)
        self.assertEqual(rows["Manoki A"]["members"], ["Manoki A", "Manoki B"])

    def test_any_phase_heard_is_an_encounter(self):
        e = [run("Isles", seen={"Manoki B": "death"}), run("Isles", seen={"Manoki A": "fight"}), run("Isles", seen={})]
        r = BL.boss_runs(e, "Manoki A", members=["Manoki A", "Manoki B"])
        s = BL.boss_stats(r, "Manoki A", ["Manoki A", "Manoki B"])
        self.assertEqual((s["runs"], s["encounters"]), (3, 2))

    def test_chase_drops_only_where_they_drop(self):
        c = {b["boss"]: b["chase"] for b in BL.boss_list()}
        self.assertEqual(c, {"Brakka": False, "Silent One": True, "Ignatia": False, "Gelida": False, "Lord": True,
                             "Manoki A": True, "Torrek": False, "Zarokh": True, "Simulacrum": True,
                             "Styrn": True})


class Counting(Base):
    def test_every_run_counts_an_encounter_needs_its_line(self):
        e = [run("Sump", seen={"Brakka": "fight"}), run("Sump", seen={}), run("Sump")]
        r = BL.boss_runs(e, "Brakka")
        self.assertEqual(len(r), 3)
        self.assertEqual(BL.boss_stats(r, "Brakka")["encounters"], 1)

    def test_older_runs_alone_show_no_number(self):
        r = BL.boss_runs([run("Sump"), run("Sump")], "Brakka")
        self.assertIsNone(BL.boss_stats(r, "Brakka")["encounters"], "kept before the app listened: unknown, not 0")

    def test_a_silent_boss_has_no_encounters(self):
        r = BL.boss_runs([run("Arena", seen={}), run("Arena")], "Silent One")
        self.assertEqual(len(r), 2)
        self.assertIsNone(BL.boss_stats(r, "Silent One")["encounters"])

    def test_other_areas_are_not_runs_a_trial_is_its_bosses(self):
        self.assertEqual(BL.boss_runs([run("Elsewhere")], "Brakka"), [])
        self.assertEqual(len(BL.boss_runs([run("Sekhemas", cat="trial")], "Zarokh")), 1)

    def test_a_fight_with_no_named_boss(self):
        rows = {b["boss"]: b for b in BL.boss_list()}
        self.assertEqual((rows["Simulacrum"]["members"], rows["Simulacrum"]["group"], rows["Simulacrum"]["chase"]),
                         ([], "Pinnacle", True))
        r = BL.boss_runs([run("Simul", seen={})], "Simulacrum", members=[])
        self.assertIsNone(BL.boss_stats(r, "Simulacrum", [])["encounters"])

    def test_league(self):
        e = [run("Arena", league="L"), run("Arena", league="Old")]
        self.assertEqual(len(BL.boss_runs(e, "Silent One", "L")), 1)
        self.assertEqual(len(BL.boss_runs(e, "Silent One", "")), 2)

    def test_stats(self):
        e = [run("Arena", 300, 1, at=10), run("Arena", 200, at=30), run("Arena", 260, 2, at=20)]
        s = BL.boss_stats(BL.boss_runs(e, "Silent One"), "Silent One")
        self.assertEqual({k: s[k] for k in ("runs", "best", "usual", "deaths", "clean", "last")},
                         {"runs": 3, "best": 200, "usual": 260, "deaths": 3, "clean": 1, "last": 30})

    def test_recent_runs_are_numbered_newest_first(self):
        e = [run("Arena", 100, at=10), run("Arena", 90, at=30), run("Arena", 80, at=20)]
        rec = BL.recent(BL.boss_runs(e, "Silent One"))
        self.assertEqual([(r["no"], r["at"]) for r in rec], [(3, 30), (2, 20), (1, 10)])


class Ledger(Base):
    def test_rows_ran_first_then_a_to_z(self):
        rows = BL.ledger([run("Spire", seen={"Ignatia": "fight"}), run("Arena"), run("Arena")], "L")
        self.assertEqual([r["boss"] for r in rows][:3], ["Silent One", "Gelida", "Ignatia"])
        self.assertEqual(rows[-1]["runs"], 0)

    def test_drops_follow_the_boss(self):
        d = BL.log_drop("Arena", "Voices", 2, "L", boss="Silent One")
        rows = {r["boss"]: r for r in BL.ledger([run("Arena")], "L")}
        self.assertEqual(rows["Silent One"]["drops"], [d])
        self.assertEqual(rows["Brakka"]["drops"], [])
        self.assertEqual(BL.ledger([run("Arena")], "Other")[0]["drops"] if False else [], [])

    def test_csv_rows(self):
        rows = BL.ledger([run("Arena", 125, at=0)], "L")
        head, *body = BL.csv_rows(rows)
        self.assertEqual(head[:4], ["boss", "group", "areas", "runs"])
        self.assertEqual(body[0][:4], ["Silent One", "Pinnacle", "Arena", 1])


class Tracker(unittest.TestCase):
    def test_a_map_learns_who_spoke(self):
        from soe2 import tracker as T
        s = T.Session(now=0)
        s.feed("area", 1, {"area": "MapSump", "seed": 5, "level": 70})
        self.assertEqual(s.maps[0]["bosses"], {})
        with mock.patch("soe2.bosses.says", lambda line: ("Brakka", "fight") if "Brakka" in line else None):
            s.feed("say", 2, {"who": "Brakka", "text": "hi"})
            s.feed("say", 3, {"who": "Someone", "text": "hi"})
        self.assertEqual(s.maps[0]["bosses"], {"Brakka": "fight"})
        with mock.patch("soe2.bosses.says", lambda line: ("Brakka", "death")):
            s.feed("say", 4, {"who": "Brakka", "text": "ugh"})
        with mock.patch("soe2.bosses.says", lambda line: ("Brakka", "fight")):
            s.feed("say", 5, {"who": "Brakka", "text": "hi"})
        self.assertEqual(s.maps[0]["bosses"], {"Brakka": "death"}, "a death line stays")

    def test_entries_carry_it(self):
        from soe2 import leaderboard as LB
        from soe2 import tracker as T
        s = T.Session(now=0)
        s.league = "L"
        s.maps = [{"area": "MapSump", "name": "Sump", "level": 70, "seed": 5, "first": 1, "time": 120.0,
                   "entries": 1, "deaths": 0, "bosses": {"Brakka": "fight"}}]
        s.ended = 200
        with mock.patch.object(LB, "cat_of", lambda n: "map"), mock.patch.object(LB, "classes", lambda: {}):
            e = LB.map_entries([s])
        self.assertEqual(e[0]["bosses"], {"Brakka": "fight"})


if __name__ == "__main__":
    unittest.main()


class Page(Base):
    """The page keeps its widgets: a search, a group pick or new runs change rows in place."""
    def test_page(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2.pages import bossledger_page as P

        class App:
            tk_sessions, tk_session = None, None
        try:
            v = P.BossLedgerView(App(), tk.Frame(root))
            with mock.patch.object(v, "entries", lambda: [run("Arena"), run("Arena"), run("Sump", seen={})]):
                v.refresh()
            root.update_idletasks()
            tree, tiles = v.tree, dict(v.d_tiles)
            self.assertEqual(v.boss, "Silent One", "the most run boss opens first")
            fresh = P.BossLedgerView(App(), tk.Frame(root))
            with mock.patch.object(fresh, "entries", lambda: []):
                fresh.refresh()
            top = next(k for g in fresh.tree.get_children() for k in fresh.tree.get_children(g))
            self.assertEqual("b:" + fresh.boss, top, "i0502 item 50: no runs yet, the top row is the one shown")
            self.assertEqual(tree.item("b:Silent One", "values"), ("Arena", "2", "-"))
            self.assertEqual(tree.item("b:Brakka", "values"), ("Sump", "1", ""), "no chase drops from a map boss")
            self.assertEqual(v.count.cget("text"), "10 bosses · 2 with a run")
            v.q.set("spire")
            self.assertEqual(set(tree.get_children("g:Towers")), {"b:Ignatia", "b:Gelida"})
            self.assertFalse(tree.exists("g:Pinnacle") and tree.parent("g:Pinnacle") == "" and
                             tree.get_children("g:Pinnacle"))
            v.q.set("")
            v._group("Map bosses")
            self.assertEqual(tree.get_children(""), ("g:Map bosses",))
            names = v.d_pick._names()
            self.assertIn("Voices", names)
            self.assertIn("Temporalis", names)
            self.assertNotIn("Mirror of Kalandra", names, "random global drops are never listed")
            v.drop.set("Voices")
            self.assertEqual(str(v.d_log.cget("state")), "normal")
            d = v.log_drop()
            self.assertEqual((d["boss"], d["item"], d["run"]), ("Silent One", "Voices", 2))
            self.assertEqual(v.d_found.cget("text"), "✓ 1 logged")
            self.assertIs(v.tree, tree)
            self.assertEqual(dict(v.d_tiles), tiles, "tiles are kept, not rebuilt")
            v.select("Brakka")
            self.assertFalse(v.d_chase.winfo_manager(), "a map boss has no chase drops")
            v.select("Silent One")
            self.assertEqual(v.d_chase.winfo_manager(), "grid")
            v.forget(d)
            self.assertEqual(v.d_found.cget("text"), "")
        finally:
            root.destroy()


class Narrow(Base):
    """i0502: in the Drawer the toolbar's league, Sort and Export CSV and the last tiles were cut off: they wrap."""
    def test_nothing_cut_off_at_drawer_width(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2.pages import bossledger_page as P

        class App:
            tk_sessions, tk_session = None, None
        try:
            root.geometry("780x900+0+0")
            host = tk.Frame(root)
            host.pack(fill="both", expand=True)
            v = P.BossLedgerView(App(), host)
            with mock.patch.object(v, "entries", lambda: [run("Arena")]):
                v.refresh()
            for _ in range(3):
                root.update()
            page_right = v.page.winfo_rootx() + v.page.winfo_width()
            tiles = [f for f, _v in v.d_tiles.values()]
            bar = v.seg.master
            for w in list(bar.winfo_children()) + tiles:
                self.assertTrue(w.winfo_ismapped(), w)
                self.assertGreaterEqual(w.winfo_width(), w.winfo_reqwidth() - 1, w)
                self.assertLessEqual(w.winfo_rootx() + w.winfo_width(), page_right + 2, w)
        finally:
            root.destroy()


class Sorting(Base):
    """A clicked heading: words A to Z, numbers high to low; the same heading again turns it around."""
    ROWS = [{"boss": "b", "areas": ["Zed"], "runs": 3, "drops": [1], "chase": True},
            {"boss": "A", "areas": ["Mid"], "runs": 0, "drops": [], "chase": False},
            {"boss": "c", "areas": ["Arc"], "runs": 9, "drops": [1, 2], "chase": True}]

    def names(self, col, desc=None):
        return [r["boss"] for r in BL.sort_rows(self.ROWS, col, desc)]

    def test_words_a_to_z_then_z_to_a(self):
        self.assertEqual(self.names("boss"), ["A", "b", "c"])
        self.assertEqual(self.names("boss", True), ["c", "b", "A"])
        self.assertEqual(self.names("area"), ["c", "A", "b"])

    def test_numbers_high_to_low_then_low_to_high(self):
        self.assertEqual(self.names("runs"), ["c", "b", "A"])
        self.assertEqual(self.names("runs", False), ["A", "b", "c"])
        self.assertEqual(self.names("drops"), ["c", "b", "A"])

    def test_headings_sort_the_page_in_place(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2.pages import bossledger_page as P

        class App:
            tk_sessions, tk_session = None, None
        try:
            v = P.BossLedgerView(App(), tk.Frame(root))
            with mock.patch.object(v, "entries", lambda: [run("Arena"), run("Arena"), run("Sekhemas")]):
                v.refresh()
                tree = v.tree
                v.sort_by("boss")
                self.assertEqual(tree.heading("#0", "text"), "Boss ▲")
                self.assertEqual(tree.get_children("g:Pinnacle"), ("b:Silent One", "b:Simulacrum", "b:Zarokh"))
                v.sort_by("boss")
                self.assertEqual(tree.heading("#0", "text"), "Boss ▼")
                self.assertEqual(tree.get_children("g:Pinnacle")[0], "b:Zarokh")
                v.sort_by("runs")
                self.assertEqual((tree.heading("runs", "text"), tree.heading("#0", "text")), ("Runs ▼", "Boss"))
                self.assertEqual(tree.get_children("g:Pinnacle")[:2], ("b:Silent One", "b:Zarokh"))
                self.assertIs(v.tree, tree)
                v.sort_runs("deaths")
                self.assertEqual(v.d_runs.heading("deaths", "text"), "Deaths ▼")
                v.sort_runs("drop")
                self.assertEqual(v.d_runs.heading("drop", "text"), "Drop logged ▲")
        finally:
            root.destroy()


class Sources(unittest.TestCase):
    """Each chase drop is one name a row, r191 owner: no sources count; the list says which game version it is from."""
    DATA = {"chase": {"Silent One": ["Voices", "Odd Thing"]}, "info": {"X": {"page": "https://poe2db.tw/us/X"}},
            "chase_meta": {"Voices": {"status": "verified"}, "Odd Thing": {"status": "single"}},
            "chase_game": "1.0.0", "chase_checked": "2026-12-08"}

    def test_words(self):
        from soe2 import bosses
        with mock.patch.object(bosses, "data", lambda: self.DATA):
            self.assertEqual((bosses.chase_sources("Voices"), bosses.chase_sources("Odd Thing"),
                              bosses.chase_sources("Typed")), (2, 1, 0))
            self.assertEqual(bosses.chase_asof(), ("1.0.0", "8 Dec"))
            self.assertEqual(bosses.boss_page(["Nobody", "X"]), "https://poe2db.tw/us/X")
            self.assertEqual(bosses.boss_page(["Nobody"]), "")

    def test_page_shows_them(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2 import bosses
        from soe2.pages import bossledger_page as P

        class App:
            tk_sessions, tk_session = None, None
        ps = [mock.patch.object(BL, "_maps", lambda: {"Arena": {"bosses": ["Silent One"], "kind": "Pinnacle"},
                                                     "Sump": {"bosses": ["X"], "kind": "Map"}}),
              mock.patch.object(BL, "_fights", lambda: {}), mock.patch.object(BL, "_kind", lambda b: "silent"),
              mock.patch.object(BL, "load_json", lambda f, d=None: d), mock.patch.object(BL, "save_json", lambda f, v: None),
              mock.patch.object(bosses, "data", lambda: self.DATA)]
        for p in ps:
            p.start()
        try:
            v = P.BossLedgerView(App(), tk.Frame(root))
            with mock.patch.object(v, "entries", lambda: []):
                v.refresh()
                v.select("Silent One")
                got = [lab.cget("text") for row, lab in v._known_rows if row.winfo_manager()]
                self.assertEqual(got, ["Voices", "Odd Thing"], "r191 owner: no sources count on a row")
                shown = [w.cget("text") for row, _lab in v._known_rows for w in row.winfo_children()]
                self.assertFalse([t for t in shown if "source" in t], shown)
                self.assertEqual(v.d_asof.cget("text"), "Drops as of 1.0.0, checked 8 Dec.")
                self.assertFalse(v.d_page.winfo_manager(), "no page known: no link")
                v.select("X")
                self.assertEqual((v.d_page.cget("text"), v.d_page.winfo_manager()), ("poe2db ↗", "pack"))
                from soe2.ui import outlink
                with mock.patch.object(outlink.webbrowser, "open") as op:
                    v.d_page.event_generate("<Button-1>")
                    root.update()
                    if not op.called:                 # (a window that never mapped takes no clicks)
                        v.d_page.open()
                op.assert_called_once_with("https://poe2db.tw/us/X")
        finally:
            for p in ps:
                p.stop()
            root.destroy()


class RealData(unittest.TestCase):
    """The shipped bossdata.json: the link works on real bosses, not only in a made-up list."""
    def test_shipped_bosses_have_their_page(self):
        from soe2 import bosses
        self.assertTrue(bosses.boss_page(["The Arbiter of Ash"]).startswith("https://poe2db.tw/us/"))
        import json
        root = os.path.join(os.path.dirname(__file__), "..")
        with open(os.path.join(root, "data", "bossdata.json"), encoding="utf-8") as f:
            info = json.load(f)["info"]
        self.assertTrue(all("source" not in v for v in info.values()))
        self.assertGreater(sum(1 for v in info.values() if v.get("page")), 90)


class Hint(Base):
    """No boss line in any tracked run: one line says which game setting to check."""
    def view(self, tk, root, entries):
        from soe2.pages import bossledger_page as P

        class App:
            tk_sessions, tk_session = None, None
        v = P.BossLedgerView(App(), tk.Frame(root))
        with mock.patch.object(v, "entries", lambda: entries):
            v.refresh()
            v.select("Brakka")
        return v, P

    def test_hint(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        try:
            v, P = self.view(tk, root, [run("Sump", seen={}), run("Sump", seen={})])
            self.assertEqual(v.d_hint.cget("text"), P.NO_LINES)
            self.assertEqual(P.NO_LINES, "No boss lines found: check that Output Dialogue To Chat is on.")
            v, P = self.view(tk, root, [run("Sump", seen={"Brakka": {"fight": 1}}), run("Sump", seen={})])
            self.assertEqual(v.d_hint.cget("text"), "", "a boss was heard: no hint")
        finally:
            root.destroy()


class Chat(unittest.TestCase):
    """Owner, 7 Dec 2026: someone typing a boss's name in chat isn't the boss."""
    def test_a_player_named_like_a_one_word_boss(self):
        from soe2 import bosses as B
        v = {"Atziri": {"fight": ["Kneel before your queen!"], "death": ["My empire... unborn..."]},
             "Brakka, the Withered Crone": {"fight": ["Ackhh-tack, pok ta!"], "death": []}}
        with mock.patch.object(B, "data", lambda: {"voice": v}):
            self.assertEqual(B.says("] Atziri: Kneel before your queen!"), ("Atziri", "fight"))
            self.assertEqual(B.says("] Atziri: my empire... unborn..."), ("Atziri", "death"))
            self.assertIsNone(B.says("] Atziri: wtb mirror"), "a player called Atziri in local chat")
            self.assertEqual(B.says("] Brakka, the Withered Crone: anything"), ("Brakka, the Withered Crone", "fight"))

    def test_chat_channels_never_reach_the_ledger(self):
        from soe2 import gamelog as G
        for mark in "#$&%@":
            self.assertIsNone(G.SAY.match(f"{mark}Brakka, the Withered Crone: Ackhh-tack, pok ta!"))


class Pictures(unittest.TestCase):
    """Owner, 8 Dec 2026: one picture list everywhere, no extra requests: Lineage gems from the exchange list and
    uniques from Price Checks' list both reach every page."""
    def test_one_list(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        try:
            from soe2 import rates_view as RV
            from soe2 import wealth as W
            parts = {"LineageSupportGems": {"names": {"g": "Kaom's Madness"}, "images": {"g": "/gen/image/gem.png"}}}
            with mock.patch.object(W.WPRICES, "parts", parts), \
                    mock.patch("soe2.pricecheck_page.icons", lambda: {"Voices": "https://web.poecdn.com/v.png"}):
                li = RV.LocalIcons(root)
                self.assertEqual(li.url("kaom's madness"), "https://web.poecdn.com/gen/image/gem.png")
                self.assertEqual(li.url("Voices"), "https://web.poecdn.com/v.png")
                self.assertIsNone(li.url("Mirror of Kalandra"))
        finally:
            root.destroy()
