"""A47 owner: HAPPENING NOW on the Dashboard, and its popup inside the app."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.core import happening as HN  # noqa: E402
from soe2 import calendar_data as CD  # noqa: E402

NOW = 1_800_000_000
H = 3600


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def ev(i, start, end=0, name="Drops"):
    return {"id": i, "kind": "drops", "name": name, "start": start, "end": end}


class Rows(unittest.TestCase):
    def test_starting_in_progress_and_ended(self):
        soon, live, done = ev(1, NOW + 60, NOW + H), ev(2, NOW - H, NOW + H), ev(3, NOW - 2 * H, NOW - 1)
        self.assertEqual([e["id"] for e in HN.happening([soon, live, done], NOW)], [2])
        self.assertEqual([e["id"] for e in HN.happening([soon], NOW + 60)], [1], "it counts from its start")

    def test_no_end_time_shows_6_hours_then_drops(self):
        e = ev(4, NOW - 5 * H)
        self.assertEqual(HN.happening([e], NOW), [e])
        self.assertEqual(HN.happening([e], NOW + H), [], "6 hours after its start")
        self.assertEqual(HN.ends_in(e, NOW), "end time not given")

    def test_ends_in_words(self):
        self.assertEqual(HN.ends_in(ev(5, NOW - H, NOW + 3 * H + 20 * 60), NOW), "ends in 3 h 20 m")
        self.assertEqual(HN.ends_in(ev(5, NOW - H, NOW + 2 * H), NOW), "ends in 2 h")
        self.assertEqual(HN.ends_in(ev(5, NOW - H, NOW + 45 * 60), NOW), "ends in 45 m")

    def test_upcoming_on_the_dashboard_leaves_out_what_has_started(self):
        live, soon = ev(6, NOW - H, NOW + H), ev(7, NOW + H, NOW + 2 * H)
        self.assertEqual([e["id"] for e in CD.upcoming([live, soon], NOW, started=False)], [7])
        self.assertEqual([e["id"] for e in CD.upcoming([live, soon], NOW)], [6, 7], "the Overlay line is unchanged")


class Popups(unittest.TestCase):
    def test_once_per_event_per_pc(self):
        live = ev(8, NOW - H, NOW + H)
        self.assertEqual(HN.popups_due([live], NOW, []), [live])
        self.assertEqual(HN.popups_due([live], NOW, ["8"]), [], "already shown or dismissed")

    def test_popups_off(self):
        self.assertEqual(HN.popups_due([ev(9, NOW - H, NOW + H)], NOW, [], on=False), [])

    def test_seen_list_stays_small(self):
        seen = HN.mark_seen([str(i) for i in range(HN.SEEN_MAX)], [999])
        self.assertEqual(len(seen), HN.SEEN_MAX)
        self.assertEqual(seen[-1], "999")

    def test_the_page_shows_one_toast_and_remembers_it(self):
        from soe2 import calendar_page
        settings = {}
        host = mock.Mock()
        live = ev(10, NOW - H, NOW + H, "Game Awards Drops")
        with mock.patch.object(calendar_page, "SETTINGS", settings), \
                mock.patch.object(calendar_page, "save_json"), \
                mock.patch.object(calendar_page.CD, "events", return_value=[live]):
            run = calendar_page.CalendarPage.cal_happening_popups
            self.assertEqual(run(host, NOW), [live])
            self.assertEqual(run(host, NOW), [], "told once")
            settings["happening_seen"] = []
            settings["happening_popups"] = False
            self.assertEqual(run(host, NOW), [], "switched off")
        host.app_toast.assert_called_once()
        self.assertEqual(host.app_toast.call_args[0][0], "HAPPENING NOW: Game Awards Drops")
        self.assertEqual([a[0] for a in host.app_toast.call_args[1]["actions"]], ["Open", "Dismiss"])

    def test_no_reads_and_no_sound(self):
        src = read(HN.__file__) + read(CD.__file__)
        for word in ("winsound", "playsound", "clipboard", "grab_screen", "Client.txt", "focus_force"):
            self.assertNotIn(word, src)
        self.assertNotIn("tkinter", read(HN.__file__).split('"""', 2)[2])


if __name__ == "__main__":
    unittest.main()
