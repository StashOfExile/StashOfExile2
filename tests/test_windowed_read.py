"""Issue #313, a windowed game: a Read Key press measures from the inside of the game window (no title bar, no
borders) first. A helper that finds nothing there looks at the SAME picture measured from the window's outer frame, as
before. Fullscreen and borderless: nothing changes. One press is still one picture. Windows is a stand-in.

    python3.12 -m unittest tests.test_windowed_read        (or tests/runall.sh)"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import screenread as SR        # noqa: E402
from soe2 import alerts_page as A        # noqa: E402
from soe2 import topup as TU             # noqa: E402
from soe2.look_page import LookPage, found   # noqa: E402

OUTER = (100, 50, 1126, 701)             # the window with its title bar and borders (the issue's numbers)
INSIDE = (108, 81, 1110, 662)            # the game's own picture in it
FULL = (0, 0, 2560, 1440)
MOUSE = (700, 400)
HWND = 0x5EE


class User32:
    """Windows, as far as the press needs it. inside=None: an older stand-in without the two inside reads."""

    def __init__(self, outer, inside):
        self.outer, self.inside = outer, inside
        self.SetThreadDpiAwarenessContext = lambda ctx: -4
        if inside is not None:
            self.GetClientRect, self.ClientToScreen = self._client, self._to_screen

    def FindWindowW(self, cls, title):
        return HWND

    def IsWindowVisible(self, h):
        return 1

    def GetWindowRect(self, h, ref):
        r = ref._obj
        x, y, w, h_ = self.outer
        r.left, r.top, r.right, r.bottom = x, y, x + w, y + h_
        return 1

    def GetCursorPos(self, ref):
        ref._obj.x, ref._obj.y = MOUSE
        return 1

    def _client(self, h, ref):
        r = ref._obj
        r.left, r.top, r.right, r.bottom = 0, 0, self.inside[2], self.inside[3]
        return 1

    def _to_screen(self, h, ref):
        ref._obj.x, ref._obj.y = self.inside[0], self.inside[1]
        return 1


class Look(LookPage):
    """LookPage with one helper, and App.look_jobs' windowed fallback round it. sees(g): what the helper finds when
    it measures from g."""

    def __init__(self, sees):
        self.sees, self.ran, self.got, self.made = sees, [], [], 0

    def base_jobs(self, ctx):
        g = ctx["g"]
        self.made += 1

        def work():
            self.ran.append(g)
            SR.capture(TU.grid_rect(g), "Top Up")
            return self.sees(g)
        work.found = bool
        return [("Top Up", work, lambda res: self.got.append((g, res)))]

    def look_jobs(self, ctx):
        self.ctx = ctx
        jobs = self.base_jobs(ctx)
        outer = SR.outer_ctx(ctx)
        return SR.outer_first(jobs, self.base_jobs(outer), found) if outer else jobs

    def run_bg(self, work, done):
        done(work())

    def log_error(self, what):
        raise AssertionError(what)


class Windowed(unittest.TestCase):
    def setUp(self):
        SR.reset()
        self.grabs, self.said, self.lines = [], [], []
        SR.ONLY_KEY[0] = SR.AREA[0] = None
        SR.LOGGER[0] = self.lines.append
        SR.SAID[0] = lambda *a: self.said.append(a)

    def tearDown(self):
        SR.reset()
        SR.USER32[0] = SR.GRABBER[0] = SR.MAP[0] = SR.LOGGER[0] = SR.SAID[0] = None

    def press(self, outer, inside, sees, app=None):
        from PIL import Image

        def grab(box):
            self.grabs.append(box)
            return Image.new("RGB", (box[2] - box[0], box[3] - box[1]))
        SR.USER32[0], SR.GRABBER[0] = User32(outer, inside), grab
        SR.release("Ctrl+Shift+R")
        self.assertTrue(SR.grant("Ctrl+Shift+R"))
        lk = Look(sees)
        with mock.patch.object(A, "game_rect", lambda *a, **k: app or outer):
            self.assertEqual(lk.ev_look(), ["Top Up"])
        return lk

    def box(self, g):
        return (g[0], g[1], g[0] + g[2], g[1] + g[3])

    def test_the_inside_is_measured_first(self):
        lk = self.press(OUTER, INSIDE, lambda g: ["an item"])
        self.assertEqual(lk.ctx["g"], INSIDE, "the helpers measure from the game's own picture")
        self.assertEqual(lk.ctx["rect"], self.box(INSIDE))
        self.assertEqual(lk.ran, [INSIDE], "found from the inside: the outer frame is never tried")
        self.assertEqual(lk.got, [(INSIDE, ["an item"])])
        self.assertEqual(self.grabs, [self.box(OUTER)], "one picture, of the whole window")
        self.assertEqual(SR.COUNT["shots"], 1)
        self.assertNotIn(SR.NOTHING, self.said[-1][2])

    def test_the_grid_is_where_the_game_draws_it(self):
        """The issue's numbers: the outer frame put the grid half a cell off and 6 % too big."""
        was, now = TU.grid_rect(OUTER), TU.grid_rect(INSIDE)
        self.assertAlmostEqual((now[2] - now[0]) / TU.COLS, TU.GRID[0] * 662, delta=0.1)
        self.assertGreater((was[2] - was[0]) / TU.COLS, (now[2] - now[0]) / TU.COLS * 1.05)
        self.assertEqual(now[2], INSIDE[0] + INSIDE[2] - round(TU.GRID[1] * 662))

    def test_nothing_from_the_inside_falls_back_to_the_outer_frame(self):
        lk = self.press(OUTER, INSIDE, lambda g: ["an item"] if g == OUTER else [])
        self.assertEqual(lk.ran, [INSIDE, OUTER], "the inside first, then the frame")
        self.assertEqual(lk.got, [(OUTER, ["an item"])], "the helper is told what the frame's read found")
        self.assertEqual(len(self.grabs), 1, "the fallback cuts from the same picture: one press, one picture")
        self.assertEqual(SR.COUNT["shots"], 1)
        self.assertNotIn(SR.NOTHING, self.said[-1][2])
        self.assertTrue(any("outer frame" in ln for ln in self.lines), "the app's log says which measure read it")

    def test_nothing_either_way_is_nothing_found(self):
        lk = self.press(OUTER, INSIDE, lambda g: [])
        self.assertEqual(lk.ran, [INSIDE, OUTER])
        self.assertEqual(lk.got, [(INSIDE, [])], "the helper is told the inside's read, as with no fallback")
        self.assertEqual(len(self.grabs), 1)
        self.assertIn(SR.NOTHING, self.said[-1][2])

    def test_fullscreen_and_borderless_dont_change(self):
        """The inside is the whole window: the same measure, the same picture, no second look."""
        for inside in (FULL, None):
            self.grabs = []
            lk = self.press(FULL, inside, lambda g: [])
            self.assertEqual(lk.ctx["g"], FULL)
            self.assertEqual(lk.ctx["rect"], self.box(FULL))
            self.assertEqual(lk.made, 1, "no twin job is made")
            self.assertEqual(lk.ran, [FULL], "nothing found: no second look")
            self.assertEqual(self.grabs, [self.box(FULL)])
            self.assertIsNone(SR.outer_ctx(lk.ctx))

    def test_an_inside_that_cant_be_right_is_ignored(self):
        for bad in ((90, 81, 1110, 662), (108, 81, 1200, 662), (108, 81, 150, 100)):
            lk = self.press(OUTER, bad, lambda g: ["x"])
            self.assertEqual(lk.ctx["g"], OUTER, bad)

    def test_tags_land_on_the_game_at_any_scale(self):
        """The app's own game rect is the outer frame in the app's pixels: a spot read from the inside maps to the
        same spot of the screen."""
        self.press(OUTER, INSIDE, lambda g: ["x"])
        self.assertEqual(SR.to_ui((500, 300)), (500, 300), "100 %: real pixels are the app's")
        s = 1.25
        app = tuple(int(round(v / s)) for v in OUTER)
        self.press(OUTER, INSIDE, lambda g: ["x"], app=app)
        x, y = SR.to_ui((600, 400))
        self.assertTrue(abs(x - 600 / s) <= 1 and abs(y - 400 / s) <= 1, (x, y))
        bx, by = SR.to_screen((x, y))
        self.assertTrue(abs(bx - 600) <= 2 and abs(by - 400) <= 2, (bx, by))

    def test_a_helper_without_a_twin_or_a_found_runs_once(self):
        def w():
            return None
        jobs = [("A", w, None)]
        self.assertEqual(SR.outer_first(jobs, [("A", w, None)], found), jobs, "no found(): it counts as found")
        w.found = bool
        self.assertEqual(SR.outer_first(jobs, [], found), jobs, "no twin: as it is")

    def test_a_failed_work_reaches_the_helpers_own_done(self):
        told = []
        w = lambda: 0                                     # noqa: E731
        w.found = bool
        _n, _work, done = SR.outer_first([("A", w, told.append)], [("A", w, None)], found)[0]
        done(None)
        self.assertEqual(told, [None])

    def test_the_app_uses_it_and_scan_stash_goes_alone(self):
        with open(os.path.join(ROOT, "soe2", "app.py"), encoding="utf-8") as f:
            src = f.read()
        body = src[src.index("    def look_jobs(self, ctx):"):]
        body = body[:body.index("\n    def ", 10)]
        self.assertIn("SR.outer_first(jobs, LookPage.look_jobs(self, outer), found)", body)
        self.assertIn('ss.get("armed")', body, "an armed Scan stash: one job, made once")


if __name__ == "__main__":
    unittest.main()
