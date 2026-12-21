"""A113 Link Catcher, BETA: web links players post in chat, caught from Client.txt and listed with a safety mark.
Off by default; its switch turns it on; a link opens only on the player's click; players who had the app before
get one prompt, and never again after Not now or Never ask again."""
import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp(prefix="soe2-linkcatch-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import features as FEAT  # noqa: E402
from soe2 import gamelog, migrations  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402
from soe2.core import linkcatch as LC  # noqa: E402
from soe2.helpers import linkcatch_win as LCW  # noqa: E402

GLOBAL = "2026/12/21 10:00:00 123456 abc [INFO Client 4242] #<GLD> SomePlayer: build here https://maxroll.gg/poe2/x."
TRADE_WHISPER = ("2026/12/21 10:00:01 123456 abc [INFO Client 4242] @From Buyer: Hi, I would like to buy your "
                 "Ring listed for 1 divine in Standard https://example.com")


class FakeApp:
    def __init__(self):
        self.br_reader = object()
        self.br_note = ""
        self.started = 0
        self.toggled = []
        self.root = mock.Mock()

    def breach_start(self):
        self.started += 1

    def log_wanted(self):
        return LC.active()

    def run_bg(self, work, done):
        done(work())

    def alerts_toggle(self, key, want):
        self.toggled.append((key, want))
        LCW.set_on(self, want)


def fresh():
    SETTINGS.pop(LC.SETTING, None)
    SETTINGS.pop("beta_ask_never", None)


class OffByDefault(unittest.TestCase):
    def setUp(self):
        fresh()

    def test_off_for_a_new_install(self):
        self.assertFalse(LC.DEFAULTS["on"])
        self.assertFalse(LC.active())
        self.assertFalse(FEAT.helper_on(LC.KEY))
        self.assertIn(LC.KEY, FEAT.BETA_HELPERS, "marked BETA on its Helpers row and in Setup")
        self.assertIn(LC.KEY, FEAT.OPT_IN_HELPERS, "Setup's Skip leaves it off")

    def test_its_row_is_in_overlay_helpers(self):
        from soe2.alerts_page import AlertsPage
        self.assertIn(LC.KEY, dict(AlertsPage.HELPER_GROUPS)["Trading"])
        self.assertEqual(AlertsPage.HELPER_NAMES[LC.KEY], LC.WORDS["name"])

    def test_the_switch_turns_it_on_and_starts_the_reader(self):
        app = FakeApp()
        with mock.patch("soe2.helpers.linkcatch_win.save_json"):
            LCW.set_on(app, True)
        self.assertTrue(LC.active())
        self.assertTrue(FEAT.helper_on(LC.KEY))
        self.assertEqual(app.started, 1)
        with mock.patch("soe2.helpers.linkcatch_win.save_json"):
            LCW.set_on(app, False)
        self.assertFalse(LC.active())


class Catching(unittest.TestCase):
    def setUp(self):
        fresh()

    def test_a_chat_line_with_a_link_is_caught_without_the_name(self):
        kind, _ts, data = gamelog.parse(GLOBAL)
        self.assertEqual(kind, "chat_link")
        self.assertEqual(data["channel"], "Global")
        self.assertEqual(data["links"], [("https://maxroll.gg/poe2/x", "https://maxroll.gg/poe2/x")])
        self.assertNotIn("SomePlayer", repr(data))

    def test_channels_and_bare_www(self):
        self.assertEqual(LC.chat_links("$Seller: www.example.org/a")["channel"], "Trade")
        self.assertEqual(LC.chat_links("%Mate: http://x.io")["channel"], "Party")
        self.assertEqual(LC.chat_links("@From Pal: https://a.gg")["channel"], "Whisper")
        self.assertEqual(LC.chat_links("Someone: https://a.gg")["channel"], "Local")
        self.assertEqual(LC.find("see www.example.org/a, ok")[0], ("www.example.org/a", "https://www.example.org/a"))

    def test_game_lines_and_no_links_are_not_caught(self):
        self.assertIsNone(LC.chat_links(": You have joined global chat channel 1 https://x.io"))
        self.assertIsNone(LC.chat_links("#Name: no link here"))
        self.assertIsNone(LC.chat_links("Someone: https://a.gg", level="DEBUG"))

    def test_a_trade_whisper_stays_a_whisper(self):
        self.assertEqual(gamelog.parse(TRADE_WHISPER)[0], "whisper")

    def test_the_reader_hands_new_lines_only(self):
        d = tempfile.mkdtemp(prefix="soe2-lc-log-")
        path = os.path.join(d, "Client.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(GLOBAL.replace("maxroll.gg/poe2/x", "old.example.com") + "\n")
        r = gamelog.LogReader(path)
        r.start()
        with open(path, "a", encoding="utf-8") as f:
            f.write(GLOBAL + "\n")
        evs = [e for e in r.poll() if e[0] == "chat_link"]
        self.assertEqual(len(evs), 1)
        self.assertIn("maxroll.gg", evs[0][2]["links"][0][1])

    def test_catch_lists_links_only_while_on(self):
        app = FakeApp()
        data = gamelog.parse(GLOBAL)[2]
        self.assertEqual(LCW.catch(app, data), [])
        LC.cfg()["on"] = True
        rows = LCW.catch(app, data)
        self.assertEqual(len(rows), 1)
        LCW.catch(app, data)
        self.assertEqual(len(LCW.caught(app).rows), 1, "the same link twice is one row")
        self.assertEqual(LCW.caught(app).rows[0]["count"], 2)

    def test_the_list_keeps_the_newest(self):
        c = LC.Caught(most=3)
        for i in range(5):
            c.add(f"https://s{i}.example.com", f"https://s{i}.example.com", "Global", ts=i)
        self.assertEqual([r["site"] for r in c.rows], ["s2.example.com", "s3.example.com", "s4.example.com"])


class NoSafetyMarks(unittest.TestCase):
    """Owner, 21 Dec 2026: "Yes, drop link checks." No marks, no ratings, no scan: the row shows the whole link."""

    def test_a_row_has_no_rating(self):
        r = LC.Caught().add("https://bit.ly/abc", "https://bit.ly/abc", "Global")[0]
        for k in ("level", "why", "scan"):
            self.assertNotIn(k, r)
        for k in ("judge", "mark_text", "MARKS", "RISKY"):
            self.assertFalse(hasattr(LC, k), k)


class OpensOnlyOnClick(unittest.TestCase):
    def setUp(self):
        fresh()
        LC.cfg()["on"] = True

    def test_catching_opens_nothing(self):
        with mock.patch("webbrowser.open") as op:
            LCW.catch(FakeApp(), gamelog.parse(GLOBAL)[2])
        op.assert_not_called()

    def test_any_link_opens_on_click_with_no_check(self):
        for url in ("http://1.2.3.4/x", "https://bit.ly/abc", "https://example.com/a"):
            row = LC.Caught().add(url, url, "Global")[0]
            said = []
            with mock.patch("webbrowser.open") as op:
                self.assertTrue(LCW.open_row(FakeApp(), row, said.append))
            op.assert_called_once_with(url)
            self.assertEqual(said, [LC.WORDS["opened"]])


class OnePrompt(unittest.TestCase):
    def setUp(self):
        fresh()

    def test_existing_player_is_asked_new_install_is_not(self):
        S = {"seen_version": "3.4.12"}
        migrations._link_catcher_ask_a113(S)
        self.assertTrue(LC.ask_due(S))
        S2 = {}
        migrations._link_catcher_ask_a113(S2)
        self.assertFalse(LC.ask_due(S2))
        self.assertIn("link_catcher_ask_a113", [s[0] for s in migrations.STEPS])

    def run_prompt(self, app):
        shown = []
        from soe2.config import APP_VERSION
        with mock.patch("soe2.ui.askbox.ask", lambda root, text, actions, title="": shown.append(actions) or "w"), \
                mock.patch.dict(SETTINGS, {"seen_version": APP_VERSION}), \
                mock.patch("soe2.helpers.linkcatch_win.save_json"):
            LCW.maybe_ask(app)
        return shown

    def test_shows_once_then_never_after_not_now(self):
        LC.cfg()["ask"] = True
        app = FakeApp()
        shown = self.run_prompt(app)
        self.assertEqual(len(shown), 1)
        labels = [a[0] for a in shown[0]]
        self.assertEqual(labels, [LC.WORDS["ask_on"], LC.WORDS["ask_later"], LC.WORDS["ask_never"]])
        with mock.patch("soe2.helpers.linkcatch_win.save_json"):
            dict(shown[0])[LC.WORDS["ask_later"]]()
        self.assertFalse(LC.active())
        self.assertEqual(self.run_prompt(FakeApp()), [], "a new start: not asked again")

    def test_never_ask_again(self):
        LC.cfg()["ask"] = True
        shown = self.run_prompt(FakeApp())
        with mock.patch("soe2.helpers.linkcatch_win.save_json"):
            dict(shown[0])[LC.WORDS["ask_never"]]()
        self.assertTrue(SETTINGS.get("beta_ask_never"))
        self.assertEqual(self.run_prompt(FakeApp()), [])

    def test_turn_on(self):
        LC.cfg()["ask"] = True
        app = FakeApp()
        shown = self.run_prompt(app)
        with mock.patch("soe2.helpers.linkcatch_win.save_json"):
            dict(shown[0])[LC.WORDS["ask_on"]]()
        self.assertTrue(LC.active())
        self.assertEqual(app.toggled, [(LC.KEY, True)])
        self.assertEqual(self.run_prompt(FakeApp()), [])

    def test_closed_with_no_answer_asks_next_start_only(self):
        LC.cfg()["ask"] = True
        app = FakeApp()
        self.assertEqual(len(self.run_prompt(app)), 1)
        self.assertEqual(self.run_prompt(app), [], "not twice in one run")
        self.assertEqual(len(self.run_prompt(FakeApp())), 1, "asked again at the next start")


class WindowKeepsItsWidgets(unittest.TestCase):
    def test_a_new_link_updates_in_place(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        root.withdraw()
        try:
            fresh()
            LC.cfg()["on"] = True
            app = FakeApp()
            app.root = root
            win = LCW.open_window(app)
            self.assertIsNotNone(win)
            tv, button = win.tv, win.open_b
            self.assertTrue(win.empty.winfo_manager(), "empty state first")
            self.assertTrue(button.instate(["disabled"]))
            LCW.catch(app, gamelog.parse(GLOBAL)[2])
            root.update_idletasks()
            self.assertIs(win.tv, tv)
            self.assertTrue(tv.winfo_exists())
            self.assertEqual(len(tv.get_children()), 1)
            first = tv.get_children()[0]
            LCW.catch(app, {"channel": "Trade", "links": [("https://bit.ly/x", "https://bit.ly/x")]})
            self.assertIn(first, tv.get_children(), "the first row is kept, not rebuilt")
            self.assertEqual(len(tv.get_children()), 2)
            tv.selection_set(first)
            win.picked()
            self.assertFalse(button.instate(["disabled"]))
            LCW.open_window(app)
            self.assertIs(app._lc_win, win, "opened again: the same window")
        finally:
            root.destroy()


# The shapes the owner typed in game chat for r211, one line each, sites swapped for example ones. The first is the
# guild's update line.
SCREENSHOT = {"discord.gg/TheWormhole": "https://discord.gg/TheWormhole", "www.example.org": "https://www.example.org",
              "https://www.example.org": "https://www.example.org", "example.net": "https://example.net",
              "filterblade.xyz": "https://filterblade.xyz", "claude.ai": "https://claude.ai",
              "www.claude.ai": "https://www.claude.ai"}


class Detection(unittest.TestCase):
    """r211: links with or without www. or https:// are caught when the site has a real top level domain."""

    def test_every_link_from_the_screenshot_is_caught(self):
        for raw, url in SCREENSHOT.items():
            with self.subTest(raw=raw):
                self.assertEqual(LC.chat_links("TheNewTownNPC: " + raw)["links"], [(raw, url)])

    def test_the_guild_update_line_is_caught(self):
        line = "2026/12/21 02:15:00 123456 abc [INFO Client 4242] GUILD UPDATE: discord.gg/TheWormhole"
        kind, _ts, data = gamelog.parse(line)
        self.assertEqual(kind, "chat_link")
        self.assertEqual(data["links"], [("discord.gg/TheWormhole", "https://discord.gg/TheWormhole")])

    def test_a_local_line_from_the_log_is_caught(self):
        line = "2026/12/21 02:18:00 123456 abc [INFO Client 4242] TheNewTownNPC: filterblade.xyz"
        self.assertEqual(gamelog.parse(line)[0], "chat_link")

    def test_website_dot_web_is_left_out(self):
        self.assertIn("web", LC.TLDS, "IANA lists .web since 2026, so the word filter leaves this one out")
        self.assertIsNone(LC.chat_links("TheNewTownNPC: website.web"))

    def test_not_a_top_level_domain(self):
        for t in ("see site.notatld", "www.example.invalidtld", "lvl.86 now", "price 2.5ex", "v0.4.2"):
            with self.subTest(t=t):
                self.assertIsNone(LC.chat_links("A: " + t))

    def test_typos_are_not_links(self):
        for t in ("I'm going.to the store", "ok.so what now", "fine.it is", "Going.To bed", "need.help pls",
                  "see.you later", "10.to go", "e.g. this one"):
            with self.subTest(t=t):
                self.assertIsNone(LC.chat_links("A: " + t))

    def test_a_typo_shape_with_a_path_or_www_is_a_link(self):
        self.assertEqual(LC.find("going.to/x")[0][1], "https://going.to/x")
        self.assertEqual(LC.find("www.going.to")[0][1], "https://www.going.to")

    def test_a_known_site_is_always_caught(self):
        with mock.patch.object(LC, "_known", side_effect=lambda u: u == "https://ok.so"):
            self.assertEqual(LC.find("ok.so")[0][1], "https://ok.so")

    def test_trailing_punctuation_and_email(self):
        self.assertEqual(LC.find("check claude.ai."), [("claude.ai", "https://claude.ai")])
        self.assertEqual(LC.find("(poe2db.tw)"), [("poe2db.tw", "https://poe2db.tw")])
        self.assertEqual(LC.find("mail me at a@b.com"), [])

    def test_the_tld_list_is_built_from_the_iana_file(self):
        self.assertGreater(len(LC.TLDS), 1000)
        for t in ("com", "gg", "ai", "xyz", "io", "ninja"):
            self.assertIn(t, LC.TLDS)
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import build_tlds
        d = tempfile.mkdtemp(prefix="soe2-tlds-")
        path = os.path.join(d, "tlds.txt")
        names = ["T%04d" % i for i in range(1001)] + ["COM", "XN--P1AI"]
        with open(path, "w", encoding="utf-8") as f:
            f.write("# Version 1, Last Updated Mon Jan 1 2026 UTC\n" + "\n".join(names) + "\n")
        version, got = build_tlds.read(path)
        self.assertEqual(version, "Version 1, Last Updated Mon Jan 1 2026 UTC")
        ns = {}
        exec(build_tlds.render(version, got), ns)
        self.assertEqual(ns["TLDS"], frozenset(n.lower() for n in names))


class BoxOnTheOverlay(unittest.TestCase):
    """r212 owner: a box on the Overlay lists the caught links, newest first, and a click on a row opens it."""

    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        fresh()
        LC.cfg()["on"] = True
        self.app = FakeApp()
        self.app.root = self.root
        self.app.ov_enabled = lambda: True
        self.rect = mock.patch("soe2.alerts_page.game_rect", return_value=(0, 0, 1920, 1080))
        self.rect.start()
        self.front = mock.patch("soe2.overlaywin.foreground_ok", return_value=True)
        self.front.start()

    def tearDown(self):
        self.rect.stop()
        self.front.stop()
        self.root.destroy()

    def link(self, raw):
        return {"channel": "Local", "links": LC.find(raw)}

    def shown(self):
        return [s for s in self.app._lc_box.slots if s["frame"].winfo_manager()]

    def test_a_new_link_adds_a_row_in_place_newest_first(self):
        with mock.patch("webbrowser.open") as opened:
            LCW.catch(self.app, self.link("claude.ai"))
        box = self.app._lc_box
        win, slots = box.w, list(box.slots)
        frames = [s["frame"] for s in slots]
        self.assertTrue(box.shown())
        self.assertEqual(len(self.shown()), 1)
        self.assertEqual(slots[0]["site"].cget("text"), "claude.ai ↗")
        self.assertEqual(slots[0]["mark"].cget("text"), "https://claude.ai", "the whole link, no rating")
        LCW.catch(self.app, self.link("bit.ly/x"))
        self.assertIs(self.app._lc_box, box, "the same box, not a new one")
        self.assertIs(box.w, win)
        self.assertEqual([s["frame"] for s in box.slots], frames, "the rows are kept, not rebuilt")
        self.assertTrue(all(f.winfo_exists() for f in frames))
        self.assertEqual(len(self.shown()), 2)
        self.assertEqual(slots[0]["site"].cget("text"), "bit.ly ↗", "the newest is on top")
        self.assertEqual(slots[0]["mark"].cget("text"), "https://bit.ly/x")
        self.assertEqual(slots[1]["site"].cget("text"), "claude.ai ↗")
        opened.assert_not_called()

    def test_at_most_five_rows_older_ones_drop(self):
        for i in range(7):
            LCW.catch(self.app, {"channel": "Local", "links": [(f"site{i}.com", f"https://site{i}.com")]})
        self.assertEqual(len(self.shown()), LC.BOX_MAX)
        sites = [s["site"].cget("text") for s in self.shown()]
        self.assertEqual(sites, [f"site{i}.com ↗" for i in (6, 5, 4, 3, 2)])

    def test_the_x_closes_it_until_the_next_new_link(self):
        LCW.catch(self.app, self.link("claude.ai"))
        box = self.app._lc_box
        box.w._close()
        self.assertFalse(box.shown())
        self.assertEqual(box.w.state(), "withdrawn")
        box.w.sync(True)
        self.assertEqual(box.w.state(), "withdrawn", "stays closed")
        LCW.catch(self.app, self.link("filterblade.xyz"))
        self.assertIs(self.app._lc_box, box)
        self.assertTrue(box.shown())
        self.assertEqual(box.slots[0]["site"].cget("text"), "filterblade.xyz ↗")

    def test_a_click_opens_the_link(self):
        LCW.catch(self.app, self.link("claude.ai"))
        box = self.app._lc_box
        with mock.patch("webbrowser.open") as op:
            box._press(box.slots[0], mock.Mock(x_root=10, y_root=10))
            box._release(box.slots[0], mock.Mock(x_root=11, y_root=10))
        op.assert_called_once_with("https://claude.ai")
        self.assertEqual(box.note.cget("text"), LC.WORDS["opened"])

    def test_a_drag_of_the_box_opens_nothing(self):
        LCW.catch(self.app, self.link("claude.ai"))
        box = self.app._lc_box
        with mock.patch("webbrowser.open") as op:
            box._press(box.slots[0], mock.Mock(x_root=10, y_root=10))
            self.assertFalse(box._release(box.slots[0], mock.Mock(x_root=60, y_root=40)))
        op.assert_not_called()

    def test_no_box_while_the_overlay_is_off_but_the_link_is_listed(self):
        self.app.ov_enabled = lambda: False
        LCW.catch(self.app, self.link("claude.ai"))
        self.assertIsNone(getattr(self.app, "_lc_box", None))
        self.assertEqual(len(LCW.caught(self.app).rows), 1)

    def test_turning_link_catcher_off_hides_the_box(self):
        LCW.catch(self.app, self.link("claude.ai"))
        box = self.app._lc_box
        LCW.set_on(self.app, False)
        self.assertFalse(box.shown())
        LC.cfg()["on"] = False
        LCW.catch(self.app, self.link("filterblade.xyz"))
        self.assertFalse(box.shown())

    def test_its_spot_is_kept_for_each_screen_size(self):
        from soe2.helpers import linkcatch_box as LB
        with mock.patch.object(LB, "_screen", return_value="2560x1440"), \
                mock.patch.object(LB, "_game_screen", return_value="2560x1440"), \
                mock.patch.object(LB, "save_json"):
            LCW.catch(self.app, self.link("claude.ai"))
            LB._moved(self.app._lc_box.w, 300, 200)
            self.assertEqual(LB.spot(self.app), (300, 200))
        with mock.patch.object(LB, "_game_screen", return_value="1920x1080"):
            self.assertEqual(LB.spot(self.app), (int(1920 * 0.72), int(1080 * 0.12)), "another screen: its own spot")


class BoxRows(unittest.TestCase):
    def test_newest_first_at_most_five(self):
        rows = [{"id": i} for i in range(8)]
        self.assertEqual([r["id"] for r in LC.box_rows(rows)], [7, 6, 5, 4, 3])
        self.assertEqual(LC.box_rows([]), [])


if __name__ == "__main__":
    unittest.main()
