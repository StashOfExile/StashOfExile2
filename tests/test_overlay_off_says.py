"""Owner, 6 Dec: with the Overlay off, its keys say so instead of doing nothing."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.tracker_page import TrackerPage  # noqa: E402


class Fake:
    OV_KEYS = TrackerPage.OV_KEYS
    ov_off_say = TrackerPage.ov_off_say
    ev_tracker = TrackerPage.ev_tracker

    def __init__(self, on):
        self.on = on
        self.toast = mock.Mock()
        self.overlay_hide_toggle = mock.Mock()
        self.camp_step = mock.Mock()
        self.tracker_play_click = mock.Mock()
        self.log_error = mock.Mock()

    def ov_enabled(self):
        return self.on


class OverlayKeys(unittest.TestCase):
    def test_off_says_so_and_does_nothing_else(self):
        f = Fake(False)
        with mock.patch("soe2.features.on", return_value=True):
            f.ev_tracker("overlay")
        self.assertEqual(f.toast.show.call_count, 1)
        title, lines = f.toast.show.call_args[0][:2]
        self.assertEqual(title, "Overlay is off")
        self.assertIn("Overlay page", lines[0])
        f.overlay_hide_toggle.assert_not_called()

    def test_campaign_steps_and_pause_work_with_the_overlay_off(self):
        f = Fake(False)
        f.ev_tracker("camp_next")
        f.ev_tracker("camp_prev")
        f.ev_tracker("pause")
        self.assertEqual([c.args for c in f.camp_step.call_args_list], [(1,), (-1,)])
        f.tracker_play_click.assert_called_once()
        f.toast.show.assert_not_called()

    def test_feature_off_points_to_features(self):
        f = Fake(False)
        with mock.patch("soe2.features.on", return_value=False):
            f.ev_tracker("overlay")
        self.assertIn("Features", f.toast.show.call_args[0][1][0])

    def test_on_works_as_before_and_pause_never_asks(self):
        f = Fake(True)
        f.ev_tracker("overlay")
        f.ev_tracker("camp_next")
        f.overlay_hide_toggle.assert_called_once()
        f.camp_step.assert_called_once_with(1)
        Fake(False).ev_tracker("pause")
        f.toast.show.assert_not_called()


if __name__ == "__main__":
    unittest.main()
