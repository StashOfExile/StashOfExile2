"""3.3.1 hotfix: the price check card's wheel, the trade site's "too complex" words, start / close log lines."""
import inspect
import unittest


class Wheel(unittest.TestCase):
    def test_one_handler_per_card(self):
        from soe2 import pcpop
        src = inspect.getsource(pcpop.PricePopup._pcpop_frame)
        self.assertNotIn("bind_all", src)              # (an app-wide handler per card piled up: errors on old cards)
        self.assertIn("bind_class(WHEEL_TAG", src)


class TooComplex(unittest.TestCase):
    def test_words(self):
        from soe2 import app
        src = inspect.getsource(app.App.ev_error)
        self.assertIn('"Too many filters for one search: untick a few mods."', src)


class StartClose(unittest.TestCase):
    def test_lines(self):
        from soe2 import app
        src = inspect.getsource(app)
        self.assertIn('buglog.record("debug", "app started")', src)
        self.assertIn('buglog.record("debug", "app closed normally")', src)


if __name__ == "__main__":
    unittest.main()


class Breadcrumbs(unittest.TestCase):
    def test_steps_and_off_after(self):
        from soe2 import drawer as D
        got = []
        D.CRUMB[0] = lambda step, code="": got.append((step, code))
        D.crumb("dpi switch", "fg")
        D.CRUMB[0] = None
        D.crumb("not written")
        self.assertEqual(got, [("dpi switch", "fg")])

    def test_quiet_show_has_steps(self):
        from soe2 import drawer as D
        src = inspect.getsource(D.Win32.show_quiet)
        for s in ("dpi switch", "window placement", "window position", "SetWindowPos", "quiet show done"):
            self.assertIn(f'"{s}"', src)

    def test_lines_have_no_paths(self):
        from soe2 import drawer_page as DP
        src = inspect.getsource(DP.DrawerHost._drawer_crumbs_on)
        self.assertNotIn("winfo", src)                 # (a step name and a code only: no names, no paths)
