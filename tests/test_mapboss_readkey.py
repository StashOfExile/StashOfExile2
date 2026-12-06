"""3.4.1 owner, decision d15: Map Boss is on the Read Key like every other helper. One press, one picture, every
helper checks it; an armed Scan stash takes the press alone. Map Boss's own key, Ctrl+Shift+F, is gone: its setting
(a migration), its Keybinds row and the key watcher's branch. In a map the boss comes from the game's log: when no
other helper applies, no picture is taken.

    python3.12 -m unittest tests.test_mapboss_readkey        (or tests/runall.sh)"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import alerts_page as AP                    # noqa: E402
from soe2 import mapboss as MB                        # noqa: E402
from soe2 import migrations                           # noqa: E402
from soe2 import remnant as RM                        # noqa: E402
from soe2 import screenread as SR                     # noqa: E402
from soe2 import hover_page as HP                     # noqa: E402
from soe2.config import SETTINGS                      # noqa: E402
from soe2.look_page import LookPage                   # noqa: E402
from soe2.mapboss_page import MapBossPage             # noqa: E402
from soe2.stashscan_page import StashScanPage         # noqa: E402

GAME = (0, 0, 1920, 1080)


def source(name):
    with open(os.path.join(ROOT, "soe2", name), encoding="utf-8") as f:
        return f.read()


class App(LookPage, MapBossPage, StashScanPage):
    """The Read Key's dispatcher with Map Boss and one other helper (Top Up's stand-in)."""
    mm_sync = True
    ss = None
    other = True

    def __init__(self, area="map"):
        self.root = type("R", (), {"winfo_pointerxy": staticmethod(lambda: (900, 500))})()
        self.br_area, self.cards, self.ran = area, [], []
        self.mb_area_id = "MapSump"

    def mb_on(self):
        return True

    def mb_card(self, name, who, lines):
        self.cards.append((name, who))

    def topup_look_job(self, ctx):
        if not self.other or ctx["area"] not in ("hideout", "town"):
            return None

        def work():
            self.ran.append("Top Up")
            return SR.capture(ctx["rect"], "Top Up")
        work.found = lambda res: res is not None
        return "Top Up", work, lambda res: None

    def _none(self, ctx):
        return None
    hover_look_job = temple_console_job = remnant_look_job = favours_look_job = _none
    ru_look_job = ws_look_job = sekhemas_look_job = _none

    def stash_scan_card(self):
        pass

    def log_error(self, where):
        raise AssertionError(where)

    def run_bg(self, work, done):
        return done(work())


class Pic:
    def crop(self, b):
        return self

    def copy(self):
        return self


class OnTheReadKey(unittest.TestCase):
    def setUp(self):
        SR.reset()
        self.shots, self.lines, self.said = [], [], []
        SR.GRABBER[0] = lambda box: (self.shots.append(box), Pic())[1]
        SR.AREA[0] = lambda: GAME
        SR.LOGGER[0] = self.lines.append
        SR.SAID[0] = lambda *a: self.said.append(a)
        SR.USER32[0] = SR.ONLY_KEY[0] = None

    def tearDown(self):
        SR.reset()
        SR.GRABBER[0] = SR.AREA[0] = SR.LOGGER[0] = SR.SAID[0] = None

    def press(self, app):
        SR.release("Ctrl+Shift+R")
        self.assertTrue(SR.grant("Ctrl+Shift+R"))
        with mock.patch.object(AP, "game_rect", lambda *_a: GAME):
            return app.ev_look()

    def test_in_a_map_the_boss_from_the_log_and_no_picture(self):
        app = App("map")
        self.assertEqual(self.press(app), [MB.NAME])
        self.assertEqual(app.cards, [("Sump", ["Brakka, the Withered Crone"])])
        self.assertEqual(self.shots, [], "nothing is read from the screen for the boss of the map you're in")
        self.assertEqual(self.said, [], "no read: no read mark")
        self.assertEqual(SR.COUNT["shots"], 0)

    def test_in_a_map_without_a_known_boss_nothing_applies(self):
        app = App("map")
        app.mb_area_id = "MapNoSuchPlace"
        self.assertEqual(self.press(app), [])
        self.assertEqual((app.cards, self.shots), ([], []))

    def test_on_the_atlas_one_picture_for_every_helper(self):
        """Your hideout, the inventory open and the mouse on an Atlas map: Top Up and Map Boss read the same one
        picture, and each shows what it found."""
        app = App("hideout")
        app.mb_ocr = True
        # (3.4.1 owner: in a hideout only a tooltip under the mouse is read - here one is found, and it says Sump)
        with mock.patch.object(HP, "find_tooltip", lambda rgb, gh, xstep=2: (0, 0, 40, 20)), \
                mock.patch.object(RM, "ocr", lambda img: [("Sump", (0, 0, 1, 1)), ("Biome: Ocean", (0, 2, 1, 3))]):
            self.assertEqual(self.press(app), ["Top Up", MB.NAME])
        self.assertEqual(len(self.shots), 1, "one press, one picture")
        self.assertEqual(SR.COUNT["shots"], 1)
        self.assertEqual(app.ran, ["Top Up"])
        self.assertEqual([c[0] for c in app.cards], ["Sump"])
        self.assertEqual(self.said[-1][2], ["Top Up", MB.NAME])
        self.assertEqual(self.lines, ["Ctrl+Shift+R pressed: read the screen once for Top Up, Map Boss"])

    def test_on_the_atlas_no_map_under_the_mouse_shows_no_card(self):
        app = App("hideout")
        app.mb_ocr, app.other = True, False
        with mock.patch.object(HP, "read_lines", lambda cut, gh, ocr, want=None: [("Exalted Orb", None)]), \
                mock.patch.object(RM, "ocr", lambda img: []):
            self.assertEqual(self.press(app), [MB.NAME])
        self.assertEqual(app.cards, [])
        self.assertEqual(len(self.shots), 1)
        self.assertIn(SR.NOTHING, self.said[-1][2], "the read is shown, with nothing found")

    def test_an_armed_scan_stash_takes_the_press_alone(self):
        app = App("hideout")
        app.ss = {"i": 0, "got": {}, "unread": {}, "busy": False, "note": "", "kind": "", "armed": True}
        ctx = {"g": GAME, "rect": (0, 0, 1920, 1080), "ptr": (900, 500), "area": "hideout"}
        self.assertEqual([n for n, _w, _d in app.look_jobs(ctx)], ["Scan stash"])

    def test_map_boss_off_reads_nothing(self):
        app = App("map")
        app.mb_on = lambda: False
        self.assertEqual(self.press(app), [])
        self.assertEqual(self.shots, [])

    def test_the_windowed_fallback_leaves_a_job_that_reads_nothing_alone(self):
        body = source("app.py")
        body = body[body.index("    def look_jobs(self, ctx):"):]
        self.assertIn('getattr(j[1], "reads_nothing", False)', body[:body.index("\n    def ", 10)])


class ItsOwnKeyIsGone(unittest.TestCase):
    def test_migration_clears_the_saved_key(self):
        S = {"mapboss_key": "Ctrl+Shift+F", "map_boss": {"on": True}}  # removed: old setting, migration test data
        migrations._mapboss_key_gone_341(S)
        self.assertEqual(S, {"map_boss": {"on": True}}, "the key goes, the helper's switch stays")
        self.assertIn("mapboss_key_gone_341", [s[0] for s in migrations.STEPS])

    def test_no_key_no_row_no_listener(self):
        gone = "mapboss" + "_key"
        for f in ("app.py", "utilities_page.py", "tracker_page.py", "mapboss_page.py", "look_page.py"):
            self.assertNotIn(gone, source(f), f)
        self.assertFalse(hasattr(MapBossPage, "ev_" + gone))
        from soe2 import tracker_page as TP
        self.assertNotIn("checks:" + gone, TP.DEFAULT_HOTKEYS)

    def test_its_words_name_the_read_key(self):
        tip = AP.helper_tip("mapboss", "your Read Key (Ctrl+Shift+R)")
        self.assertIn("Press your Read Key (Ctrl+Shift+R) in a map or on a map on the Atlas.", tip)
        self.assertNotIn("Ctrl+Shift+F", tip)
        self.assertIn("mapboss", AP.LOOK_HELPERS)

        class A(LookPage, MapBossPage):
            pass
        with mock.patch.dict(SETTINGS, {"look_key": "F9"}):
            self.assertEqual(A().mb_status(), "On - press your Read Key (F9) in a map, or on a map on the Atlas.")
        with mock.patch.dict(SETTINGS, {"look_key": ""}):
            from soe2.look_page import UNSET_STATUS
            self.assertEqual(A().mb_status(), UNSET_STATUS)

    def test_ctrl_shift_f_is_free_for_the_game(self):
        """The key watcher no longer takes it: nothing in the app answers Ctrl+Shift+F."""
        for f in sorted(os.listdir(os.path.join(ROOT, "soe2"))):
            if f.endswith(".py") and f not in ("whatsnew.py", "migrations.py"):
                self.assertNotIn("Ctrl+Shift+F", source(f), f)


if __name__ == "__main__":
    unittest.main()
