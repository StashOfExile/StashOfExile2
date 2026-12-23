"""The newest league is the default. A new install, and a player who never picked a league, move to each new league by
themselves, from the trade site's own list. A player who picked a league keeps it. Made-up names: no real league is
pinned here."""
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-default-league-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import app as A, engine as EN  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402
from soe2.core import leagues as LG  # noqa: E402

OLD, NEW, NEXT = "First Test League", "Second Test League", "Third Test League"


def site(*names):
    """The trade site's list, newest first, with each league's hardcore side."""
    return [x for n in names for x in (n, "HC " + n)] + ["Standard", "Hardcore"]


class Host:
    ev_leagues, league_switch, league_stay = A.App.ev_leagues, A.App.league_switch, A.App.league_stay
    on_league, league_moved_note = A.App.on_league, A.App.league_moved_note
    newest_league = staticmethod(A.App.newest_league)
    known = (OLD, NEW, NEXT)

    def __init__(self):
        self.cards, self.notes, self.records = [], {}, {}
        self.value = ""
        self.league_var = SimpleNamespace(get=lambda: self.value, set=lambda v: setattr(self, "value", v))
        self.engine = SimpleNamespace(leagues_listed=True)

    def leagues_known(self):
        return list(self.known)

    def league_changed(self, new):
        SETTINGS["league"] = new

    def notes_set(self, kind, text=None):
        self.notes[kind] = text

    def info_card(self, text, buttons, **_k):
        self.cards.append((text, dict(buttons)))

    def start(self, leagues, listed=True):
        self.engine.leagues_listed = listed
        self.ev_leagues(leagues)
        return SETTINGS["league"]

    def pick(self, league):
        self.value = league
        self.on_league()


class Base(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(SETTINGS, {"league": ""})
        p.start()
        self.addCleanup(p.stop)
        for k in ("league_newest", "league_picked"):
            SETTINGS.pop(k, None)
        for m in (mock.patch.object(A, "save_json"), ):
            m.start()
            self.addCleanup(m.stop)
        self.h = Host()


class Default(Base):
    def test_a_new_install_starts_on_the_newest_and_follows_each_new_one(self):
        self.assertEqual(self.h.start(site(OLD)), OLD)
        self.assertEqual(self.h.start(site(NEW, OLD)), NEW)
        self.assertEqual(self.h.start(site(NEXT, NEW)), NEXT)
        self.assertEqual(self.h.cards, [], "no question: nobody picked a league")

    def test_no_list_on_the_first_start_is_made_good_on_the_next(self):
        self.assertEqual(self.h.start(list(EN.BUILTIN_LEAGUES), listed=False), "Standard")
        self.assertNotIn("league_newest", SETTINGS)
        self.assertEqual(self.h.start(site(NEW)), NEW)
        self.assertEqual(self.h.cards, [])

    def test_a_league_the_app_never_heard_of(self):
        self.h.known = (OLD,)
        self.h.start(site(OLD))
        self.assertEqual(self.h.start(site(NEW, OLD)), NEW)

    def test_never_back_to_an_older_league(self):
        self.h.start(site(NEW, OLD))
        self.assertEqual(self.h.start(site(OLD, NEW)), NEW)

    def test_prices_say_which_league_they_are_from(self):
        self.h.start(site(OLD))
        self.h.records = {1: {"state": "done"}}
        self.h.start(site(NEW, OLD))
        self.assertEqual(self.h.notes["league"], f"Prices are from {OLD}")


class Picked(Base):
    def test_a_pick_stays_and_the_new_league_only_asks(self):
        self.h.start(site(OLD))
        self.h.pick("Standard")
        self.assertEqual(self.h.start(site(NEW, OLD)), "Standard")
        self.assertEqual(len(self.h.cards), 1)
        self.h.cards[0][1]["Not now"]()
        self.assertEqual(self.h.start(site(NEW, OLD)), "Standard")
        self.assertEqual(len(self.h.cards), 1, "Not now: never asked again for that league")

    def test_picking_the_newest_by_hand_is_a_pick_too(self):
        self.h.start(site(OLD))
        self.h.pick(OLD)
        self.assertEqual(self.h.start(site(NEW, OLD)), OLD)
        self.h.cards[0][1]["Switch"]()
        self.assertEqual(SETTINGS["league"], NEW)

    def test_a_missing_list_never_moves_a_player(self):
        self.h.start(site(OLD))
        self.h.pick("HC " + OLD)
        self.assertEqual(self.h.start(list(EN.BUILTIN_LEAGUES), listed=False), "HC " + OLD)
        self.assertEqual(SETTINGS["league_newest"], OLD)

    def test_a_picked_league_that_is_over(self):
        self.h.start(site(OLD))
        self.h.pick(OLD)
        self.assertEqual(self.h.start(site(NEW)), NEW, "it can't be searched any more")
        self.assertEqual(self.h.start(site(NEXT, NEW)), NEXT, "on the default from then on")


class FromBefore(Base):
    """An install with no mark of a pick."""

    def before(self, league, newest):
        SETTINGS.update(league=league, league_newest=newest)
        return self.h.start(site(NEW, OLD))

    def test_on_the_league_that_was_newest(self):
        self.assertEqual(self.before(OLD, OLD), NEW)

    def test_standard_saved_when_the_list_was_missing(self):
        self.assertEqual(self.before("Standard", "Standard"), NEW)

    def test_any_other_league_counts_as_picked(self):
        for lg in ("Standard", "Hardcore", "HC " + OLD):
            self.assertEqual(self.before(lg, OLD), lg)


class Engine(unittest.TestCase):
    def test_it_says_when_the_list_is_missing(self):
        e = EN.Engine.__new__(EN.Engine)
        with mock.patch.object(e, "_load_leagues_once", lambda: []):
            self.assertEqual(e._load_leagues(), list(EN.BUILTIN_LEAGUES))
        self.assertFalse(e.leagues_listed)
        with mock.patch.object(e, "_load_leagues_once", lambda: site(NEW)):
            e._load_leagues()
        self.assertTrue(e.leagues_listed)


class Rules(unittest.TestCase):
    def test_no_league_is_typed_into_the_default(self):
        import inspect
        src = inspect.getsource(LG.default_move) + inspect.getsource(LG.on_default) + inspect.getsource(A.App.newest_league)
        from soe2.moneymakers import LEAGUE_HISTORY
        for name, *_r in LEAGUE_HISTORY:
            if name != "Standard":
                self.assertNotIn(name, src)


if __name__ == "__main__":
    unittest.main()
