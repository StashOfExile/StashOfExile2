"""n20261130y: new patch notes raise a Dashboard badge and, while the app sits in the tray, a tray note. One off
switch, Settings › General › Window. No fetch is added: only the Dashboard's own patch notes fetch finds new posts."""
import unittest
from unittest import mock

from soe2 import patchnotes as PN
from soe2.config import SETTINGS
from soe2.core import patchalert as PA


class Words(unittest.TestCase):
    def test_tray_text(self):
        self.assertEqual(PA.tray_text([{"title": "0.5.1 Patch Notes", "url": "https://x"}]),
                         "New patch notes: 0.5.1 Patch Notes")
        self.assertEqual(PA.tray_text([{"title": "A"}, {"title": "B"}]), "2 new patch notes")
        self.assertEqual(PA.tray_text([]), "")
        self.assertEqual(PA.tray_text([{"title": ""}]), "New patch notes")

    def test_badge_text(self):
        self.assertEqual(PA.badge_text(0), "")
        self.assertEqual(PA.badge_text(1), "● 1 new")
        self.assertEqual(PA.badge_text(3), "● 3 new")

    def test_tray_only_from_the_tray_with_the_switch_on_and_the_game_not_in_front(self):
        self.assertTrue(PA.tray_now(on=True, in_tray=True, game_in_front=False))
        self.assertFalse(PA.tray_now(on=False, in_tray=True, game_in_front=False))
        self.assertFalse(PA.tray_now(on=True, in_tray=False, game_in_front=False), "the app is open: the badge says it")
        self.assertFalse(PA.tray_now(on=True, in_tray=True, game_in_front=True))


class Switch(unittest.TestCase):
    def setUp(self):
        self.keep = {k: SETTINGS.get(k) for k in ("patch_alert_off", "patch_known", "patch_new")}
        self.addCleanup(lambda: [SETTINGS.pop(k, None) if v is None else SETTINGS.__setitem__(k, v)
                                 for k, v in self.keep.items()])

    def test_on_by_default_and_one_switch(self):
        SETTINGS.pop("patch_alert_off", None)
        self.assertTrue(PN.alerts_on())
        SETTINGS["patch_alert_off"] = True
        self.assertFalse(PN.alerts_on())

    def test_new_count(self):
        SETTINGS["patch_new"] = ["https://a", "https://b"]
        self.assertEqual(PN.new_count(), 2)
        SETTINGS["patch_new"] = []
        self.assertEqual(PN.new_count(), 0)

    def test_the_fetch_hands_over_only_fresh_posts(self):
        SETTINGS["patch_known"] = ["https://store.steampowered.com/news/app/2694490/view/2"]
        SETTINGS["patch_new"] = []
        got = []
        with mock.patch("soe2.patchnotes.cached", return_value={"notes": [{"title": "Old", "url": "https://store.steampowered.com/news/app/2694490/view/2"}]}), \
                mock.patch("soe2.patchnotes.save_json"), \
                mock.patch("soe2.board.call", return_value=(True, {"notes": [
                    {"title": "New one", "url": "https://store.steampowered.com/news/app/2694490/view/1"}, {"title": "Old", "url": "https://store.steampowered.com/news/app/2694490/view/2"}]})), \
                mock.patch("threading.Thread") as th:
            PN._busy["on"] = False
            PN.refresh(force=True, on_new=got.append)
            th.call_args.kwargs["target"]()
        self.assertEqual(got, [[{"title": "New one", "url": "https://store.steampowered.com/news/app/2694490/view/1"}]])

    def test_the_first_list_is_never_new(self):
        SETTINGS.pop("patch_known", None)
        got = []
        with mock.patch("soe2.patchnotes.cached", return_value={}), mock.patch("soe2.patchnotes.save_json"), \
                mock.patch("soe2.board.call", return_value=(True, {"notes": [{"title": "A", "url": "https://a"}]})), \
                mock.patch("threading.Thread") as th:
            PN._busy["on"] = False
            PN.refresh(force=True, on_new=got.append)
            th.call_args.kwargs["target"]()
        self.assertEqual(got, [])


class TrayNote(unittest.TestCase):
    """The app's two steps, run on a stand-in: the tray fetch and the note."""
    def setUp(self):
        self.keep = SETTINGS.get("patch_alert_off")
        self.addCleanup(lambda: SETTINGS.pop("patch_alert_off", None) if self.keep is None
                        else SETTINGS.__setitem__("patch_alert_off", self.keep))
        SETTINGS.pop("patch_alert_off", None)

    def app(self, in_tray):
        from soe2 import app as A
        said, asked = [], []
        fake = type("F", (), {})()
        fake.in_tray, fake.shell = in_tray, None
        fake.tray = type("T", (), {"notify": lambda s, t: said.append(t)})()
        fake.ui_q = type("Q", (), {"put": lambda s, ev: asked.append(ev)})()
        fake.new = lambda fresh: A.App.ev_patch_new(fake, fresh)
        return fake, said, asked

    def test_the_app_makes_no_fetch_of_its_own(self):
        import os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        app = open(os.path.join(root, "soe2", "app.py"), encoding="utf-8").read()
        self.assertNotIn("PN.refresh", app, "no new polling: only the Dashboard's fetch")
        dash = open(os.path.join(root, "soe2", "dashboard_page.py"), encoding="utf-8").read()
        self.assertIn('q.put(("patch_new", fresh))', dash, "the Dashboard's own fetch hands new posts over")

    def test_note_in_the_tray_only(self):
        with mock.patch("soe2.overlay.game_active", lambda: False):
            fake, said, _ = self.app(in_tray=True)
            fake.new([{"title": "0.5.1 Patch Notes"}])
            self.assertEqual(said, ["New patch notes: 0.5.1 Patch Notes"])
            fake, said, _ = self.app(in_tray=False)
            fake.new([{"title": "0.5.1 Patch Notes"}])
            self.assertEqual(said, [])


if __name__ == "__main__":
    unittest.main()
