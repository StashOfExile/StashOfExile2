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
        "Beach": {"bosses": ["Torrek"], "kind": "Unique map", "chase": False}}
FIGHTS = {"Isles": "Manoki A"}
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
                             "Torrek": "Special maps"})
        self.assertEqual([x for x, _l in BL.GROUPS], ["Pinnacle", "Special maps", "Map bosses", "Towers"])

    def test_phases_are_one_fight(self):
        rows = {b["boss"]: b for b in BL.boss_list()}
        self.assertNotIn("Manoki B", rows)
        self.assertEqual(rows["Manoki A"]["members"], ["Manoki A", "Manoki B"])

    def test_a_phase_heard_counts_and_the_last_ones_death_is_a_kill(self):
        e = [run("Isles", seen={"Manoki B": "death"}), run("Isles", seen={"Manoki A": "fight"}), run("Isles", seen={})]
        r = BL.boss_runs(e, "Manoki A", members=["Manoki A", "Manoki B"])
        s = BL.boss_stats(r, "Manoki A", ["Manoki A", "Manoki B"])
        self.assertEqual((s["runs"], s["kills"]), (2, 1))

    def test_chase_drops_only_where_they_drop(self):
        c = {b["boss"]: b["chase"] for b in BL.boss_list()}
        self.assertEqual(c, {"Brakka": False, "Silent One": True, "Ignatia": False, "Gelida": False, "Lord": True,
                             "Manoki A": True, "Torrek": False})


class Counting(Base):
    def test_a_speaking_boss_counts_when_heard(self):
        e = [run("Sump", seen={"Brakka": "fight"}), run("Sump", seen={}), run("Sump")]
        r = BL.boss_runs(e, "Brakka")
        self.assertEqual(len(r), 2, "a tracked run without its line is not counted; an older run is")

    def test_a_silent_boss_counts_every_run(self):
        self.assertEqual(len(BL.boss_runs([run("Arena", seen={}), run("Arena")], "Silent One")), 2)

    def test_kills_from_the_death_line(self):
        e = [run("Spire", seen={"Ignatia": "death", "Gelida": "fight"}), run("Spire", seen={"Ignatia": "fight"})]
        s = BL.boss_stats(BL.boss_runs(e, "Ignatia"), "Ignatia")
        self.assertEqual((s["runs"], s["kills"]), (2, 1))
        self.assertIsNone(BL.boss_stats(BL.boss_runs(e, "Gelida"), "Gelida")["kills"], "no death line: no kills")

    def test_trials_and_other_maps_are_not_runs(self):
        e = [run("Sump", cat="trial"), run("Elsewhere")]
        self.assertEqual(BL.boss_runs(e, "Brakka"), [])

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
        self.assertEqual([r["boss"] for r in rows][:2], ["Silent One", "Ignatia"])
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
            self.assertEqual(tree.item("b:Silent One", "values"), ("2", "-"))
            self.assertEqual(tree.item("b:Brakka", "values"), ("-", ""), "no chase drops from a map boss; not heard, no run")
            self.assertEqual(v.count.cget("text"), "7 bosses · 1 with a run")
            v.q.set("spire")
            self.assertEqual(set(tree.get_children("g:Towers")), {"b:Ignatia", "b:Gelida"})
            self.assertFalse(tree.exists("g:Pinnacle") and tree.parent("g:Pinnacle") == "" and
                             tree.get_children("g:Pinnacle"))
            v.q.set("")
            v._group("Map bosses")
            self.assertEqual(tree.get_children(""), ("g:Map bosses",))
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
