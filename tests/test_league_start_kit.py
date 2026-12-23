"""League start kit: what every new league needs from the app, run with a made-up league name so no real name is pinned.

A new league is the same work each time: the league row takes the trade site's list, its hardcore and SSF sides
stay apart from the league itself, per-league lists put it first and keep the old ones, and the Game data job keeps
what a new build leaves out. Run it before each league start:

    DISPLAY=:88 tests/runall.sh test_league_start_kit"""
import ast
import copy
import json
import os
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from soe2 import moneymakers as MM  # noqa: E402
from soe2.core import leagues as LG  # noqa: E402

NEXT = "Kit Test League"            # never a real league: a test that passes with it pins no league name
OLD = "Kit Old League"
SIDES = ["HC " + NEXT, "SSF " + NEXT, "HC SSF " + NEXT, "Hardcore " + NEXT, "Solo Self-Found " + NEXT,
         NEXT + " (PL12345)"]
TRADE = [NEXT, "HC " + NEXT, "Standard", "Hardcore"]


def _text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class LeagueRow(unittest.TestCase):
    """The league box: the trade site's list, the newest challenge league picked or offered once."""

    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        from soe2 import app as A
        cls.tk, cls.A = tk, A
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def host(self):
        A, tk = self.A, self.tk
        cards = []
        h = SimpleNamespace(root=self.root, records={}, status_text="", status_until=0, league_combos=[],
                            league_var=tk.StringVar(self.root, value=""), cards=cards)
        h.newest_league = A.App.newest_league
        h.info_card = lambda text, actions=(), **k: cards.append(text)
        h.league_changed = lambda new: A.App.league_changed(h, new)
        h.league_switch = lambda new: A.App.league_switch(h, new)
        h.league_stay = lambda: A.App.league_stay(h)
        h.league_moved_note = lambda old, new: A.App.league_moved_note(h, old, new)
        h.notes_set = lambda *_a: None
        h.leagues_known = A.App.leagues_known
        h.ev_leagues = lambda leagues: A.App.ev_leagues(h, leagues)
        return h

    def run_start(self, saved, seen, leagues, picked=None):
        from soe2.config import SETTINGS
        SETTINGS.pop("league_picked", None) if picked is None else SETTINGS.__setitem__("league_picked", picked)
        SETTINGS["league"], SETTINGS["market_league"] = saved, saved
        SETTINGS.pop("league_newest", None) if seen is None else SETTINGS.__setitem__("league_newest", seen)
        h = self.host()
        with mock.patch.object(self.A.MARKET, "has_data", lambda lg: False), \
                mock.patch.object(self.A.MARKET, "refresh_learned", lambda: None):
            h.ev_leagues(list(leagues))
        return h, SETTINGS

    def test_the_trade_list_is_read_with_no_league_name_in_the_code(self):
        from soe2 import engine
        payload = {"result": [{"id": l} for l in TRADE]}
        with mock.patch.object(engine, "call", lambda *a, **k: payload):
            self.assertEqual(engine.fetch_leagues(), TRADE)
            e = engine.Engine.__new__(engine.Engine)
            os.utime(engine.P("trade_leagues.json"), (0, 0))       # older than an hour: asked again
            self.assertEqual(e._load_leagues(), TRADE)

    def test_newest_is_the_challenge_league_wherever_the_list_puts_it(self):
        for order in (TRADE, list(reversed(TRADE)), ["Standard", "HC " + NEXT, NEXT, "Hardcore"]):
            self.assertEqual(self.A.App.newest_league(order), NEXT, order)

    def test_an_old_league_gone_from_the_list_moves_to_the_new_one(self):
        h, s = self.run_start(OLD, OLD, TRADE)
        self.assertEqual((s["league"], s["market_league"], s["league_newest"]), (NEXT, NEXT, NEXT))
        self.assertEqual(h.cards, [], "moved, not asked")

    def test_a_picked_league_still_listed_asks_once(self):
        listed = TRADE + [OLD]
        h, s = self.run_start(OLD, OLD, listed, picked=True)
        self.assertEqual(s["league"], OLD, "a league the player picked stays")
        self.assertEqual(len(h.cards), 1)
        self.assertIn(NEXT, h.cards[0])
        h2, s = self.run_start(OLD, s["league_newest"], listed, picked=True)
        self.assertEqual(h2.cards, [], "Not now never asks again for the same league")

    def test_a_player_who_never_picked_moves_with_no_question(self):
        h, s = self.run_start(OLD, OLD, TRADE + [OLD])
        self.assertEqual((s["league"], h.cards), (NEXT, []))

    def test_a_new_install_takes_the_new_league_and_asks_nothing(self):
        h, s = self.run_start("", None, TRADE)
        self.assertEqual(s["league"], NEXT)
        self.assertEqual(h.cards, [])


class Sides(unittest.TestCase):
    """A league's hardcore, SSF and private sides are never the league to switch to, and count as the league."""

    def test_sides_are_not_challenge_leagues(self):
        from soe2 import app as A
        for side in SIDES + ["Standard", "Hardcore"]:
            self.assertFalse(LG.challenge(side), side)
            self.assertNotEqual(A.App.newest_league([side, NEXT]), side, side)
        self.assertTrue(LG.challenge(NEXT))

    def test_the_two_rules_agree(self):
        """app.newest_league and core.leagues.challenge must pick the same league for any list."""
        from soe2 import app as A
        for side in SIDES:
            lst = [side, "Standard", NEXT]
            first = next(l for l in lst if LG.challenge(l))
            self.assertEqual(A.App.newest_league(lst), first, lst)

    def test_every_side_files_under_the_league(self):
        for side in SIDES:
            self.assertEqual(MM.league_base(side), NEXT, side)


class Lists(unittest.TestCase):
    """Per-league lists: the new league first, old leagues kept, All leagues one pick away, never an empty start."""

    def test_the_new_league_first_and_old_ones_kept(self):
        es = [{"league": OLD, "t": 5}, {"league": "", "t": 9}]
        self.assertEqual(LG.choices(NEXT, es), [NEXT, OLD, LG.ALL_LEAGUES])
        self.assertEqual(LG.keep(es, LG.picked("", NEXT)), [])
        self.assertEqual(len(LG.keep(es, LG.picked(LG.ALL_LEAGUES, NEXT))), 2)

    def test_farming_strategies_open_on_all_leagues_in_a_new_league(self):
        self.assertEqual(MM.default_league(NEXT, []), MM.ALL_LEAGUES)
        self.assertEqual(MM.league_text(NEXT), NEXT, "an unknown league shows its name, no made-up version")

    def test_league_history_ends_on_an_open_league(self):
        """Each league start adds its row to LEAGUE_HISTORY, newest last, and closes the one it replaces."""
        hist = MM.LEAGUE_HISTORY
        self.assertEqual(hist[-1][4], "", "the newest league has no end date")
        starts = [r[3] for r in hist]
        self.assertEqual(starts, sorted(starts), "newest last")

    def test_no_code_pins_a_league_name(self):
        """A real league name in code, outside docstrings and comments, is only in moneymakers' league tables."""
        names = [r[0] for r in MM.LEAGUE_HISTORY if r[0] != "Standard"]
        hits = []
        for base, _dirs, files in os.walk(os.path.join(ROOT, "soe2")):
            for f in files:
                if not f.endswith(".py"):
                    continue
                path = os.path.join(base, f)
                tree = ast.parse(_text(path))
                docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
                for n in ast.walk(tree):
                    if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                        hits += [(os.path.relpath(path, ROOT), n.lineno, nm) for nm in names if nm in n.value]
        src = _text(MM.__file__).split("\n")
        tables = {i + 1 for i, line in enumerate(src) if line.startswith(("LEAGUE_VERSIONS", "    ("))}
        left = [h for h in hits if not (h[0] == "soe2/moneymakers.py" and h[1] in tables)
                and h[0] != "soe2/whatsnew.py"]    # (release notes are history: a note names the league it shipped for)
        self.assertEqual(left, [], "a league name in code: read it from the trade site's list instead")


class DataJob(unittest.TestCase):
    """The Game data job keeps what a new build leaves out, for every file it builds."""
    KEPT = {"uniquedata.json", "gamedb.json", "gamedata.json", "mapdata.json", "bossdata.json", "anointdata.json",
            "searchdata.json", "cxnames.json"}     # 11 Dec: built from RePoE in the job, rows kept and marked
    WHOLE = {"learnedmods.json"}                   # the board's list of player-found mods, written whole each run
    COUNTED = {"modlists.json", "regexdata.json", "tierdata.json", "trialdata.json",   # a mod the game dropped can't roll
               "passivedata.json", "atlasdata.json", "mapmoddata.json",
               "socketdata.json"}   # A125: a node the tree dropped stays as a gone row in gamedb.json

    def job_files(self):
        import update_game_data as U
        a = SimpleNamespace(repoe="r", pob=None, ee2="e")
        with mock.patch.object(U, "newest_tree", lambda p: "tree"), mock.patch("os.path.exists", lambda p: False):
            names = {s[0] for s in U.steps(a)} | {s[0] for s in U.steps(SimpleNamespace(repoe="r", pob="p", ee2=None))}
        return U, names

    def test_every_job_file_keeps_or_counts(self):
        _U, names = self.job_files()
        self.assertEqual(names - self.KEPT - self.COUNTED - self.WHOLE, set(), "a new file in the job: decide keep or count here")

    def test_the_bundled_files_still_read(self):
        """A shape change in a bundled file would turn the job's keep step into a quiet no-op."""
        U, names = self.job_files()
        from soe2.core.datafiles import repo_file
        for name in sorted(names - self.WHOLE):
            with open(repo_file(ROOT, name), encoding="utf-8") as f:
                self.assertTrue(U.items(name, json.load(f)), f"{name}: the job reads no items from it")

    def test_a_dropped_item_comes_back_marked(self):
        U, _names = self.job_files()
        for name in sorted(self.KEPT):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                old = json.load(f)
            key = next(iter(U.items(name, old)))
            new = copy.deepcopy(old)
            told = U.keep_missing(name, old, self._drop(U, name, new, key), "9.9.9")
            self.assertEqual(len(told), 0 if name == "cxnames.json" else 1, name)    # A133: a bare name is kept, not told
            self.assertIn(key, U.items(name, new), name)

    @staticmethod
    def _drop(U, name, data, key):
        if name == "uniquedata.json":
            data["uniques"].pop(key)
        elif name == "gamedata.json":
            data["bases"].pop(key)
        elif name == "mapdata.json":
            data["areas"].pop(key)
        elif name == "cxnames.json":
            data.pop(key)
        elif name == "bossdata.json":
            part, k = key.split("/", 1)
            data["maps" if part == "map" else "voice"].pop(k)
        else:
            gone = U.items(name, {"rows": data["rows"]})[key]
            data["rows"] = [r for r in data["rows"] if r is not gone]
        return data


if __name__ == "__main__":
    unittest.main()
