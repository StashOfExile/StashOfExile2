"""Owner, 14 Dec 2026: players typed a community name on Setup's last page, then a window asked for their name
again. Setup's done ran the join in the background and asked the name question 600 ms later, before the join had
signed them in. Setup's page counts as the name question, so it is never asked a second time."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import board as BRD                   # noqa: E402
from soe2.config import SETTINGS                # noqa: E402
from soe2.features_page import FeaturesPage    # noqa: E402


class Stub(FeaturesPage):
    def __init__(self):
        self.ran = []

    def cm_set_sharing(self, on):
        self.sharing = on

    def er_set(self, on, say=True):
        pass

    def cy_lb_set(self, on, ask=True):
        pass

    def run_bg(self, work, done):
        self.ran.append(work)                   # the join never finishes here, as on a slow network

    def app_toast(self, *a, **k):
        pass


class NameAskedOnce(unittest.TestCase):
    def setUp(self):
        self.saved = dict(SETTINGS)
        SETTINGS.pop("lb_name_asked", None)

    def tearDown(self):
        SETTINGS.clear()
        SETTINGS.update(self.saved)

    def apply(self, **picks):
        s = Stub()
        with mock.patch("soe2.features_page.save_json", lambda *a: True), \
                mock.patch("soe2.usage.set_on", lambda on: None), \
                mock.patch("soe2.online.usagestats_send.set_on", lambda on: None), \
                mock.patch("soe2.community_page.share_now", lambda: {"lb": False}):
            s.setup_share_apply(picks)
        return s

    def test_a_typed_name_is_not_asked_again(self):
        s = self.apply(share=True, name="Wanderer")
        self.assertEqual(len(s.ran), 1, "the join starts")
        self.assertTrue(SETTINGS.get("lb_name_asked"), "the name question counts as asked")

    def test_sharing_with_the_name_left_blank_is_not_asked_again(self):
        self.apply(share=True, name="")
        self.assertTrue(SETTINGS.get("lb_name_asked"))

    def test_the_popup_stays_shut_after_setup(self):
        from soe2.app import App
        self.apply(share=True, name="Wanderer")
        app = mock.Mock()
        app.cm_sharing.return_value = True
        with mock.patch.object(BRD, "configured", lambda: True), mock.patch.object(BRD, "signed_in", lambda: None):
            self.assertIsNone(App.cm_name_ask(app), "no second name window while the join is still running")

    def test_sharing_left_off_changes_nothing(self):
        self.apply(share=False, name="")
        self.assertFalse(SETTINGS.get("lb_name_asked"))


if __name__ == "__main__":
    unittest.main()
