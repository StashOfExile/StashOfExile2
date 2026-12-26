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
from soe2.config import SETTINGS, P  # noqa: E402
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
    for path in (P(LC.HISTORY_FILE), P(LC.HISTORY_FILE) + ".bad"):
        if os.path.exists(path):
            os.remove(path)                      # this test run's own temp data folder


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
        self.assertIn(LC.KEY, dict(AlertsPage.HELPER_GROUPS)["Misc"])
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


class SiteShown(unittest.TestCase):
    def test_the_site_shown_is_where_the_browser_goes(self):
        for url in ("https://example.com\\@pathofexile.com/trade", "https:///example.com/a",
                    "https://pathofexile.com@example.com/x", "https://example.com\\x"):
            self.assertEqual(LC.site_of(url), "example.com", url)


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

    def test_the_x_closes_it_and_a_new_link_leaves_it_closed(self):
        LCW.catch(self.app, self.link("claude.ai"))
        box = self.app._lc_box
        box.w._close()
        self.assertFalse(box.shown())
        self.assertEqual(box.w.state(), "withdrawn")
        box.w.sync(True)
        self.assertEqual(box.w.state(), "withdrawn", "stays closed")
        LCW.catch(self.app, self.link("filterblade.xyz"))
        self.assertIs(self.app._lc_box, box)
        self.assertFalse(box.shown(), "owner, 23 Dec 2026: it opens by itself once ever")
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


def link(url, channel="Global"):
    return {"channel": channel, "links": [(url, url)]}


class History(unittest.TestCase):
    """Owner, 21 Dec: one continuous list, saved on the PC, and the box over the game pops up only for a new link."""

    def setUp(self):
        fresh()
        LC.cfg()["on"] = True
        self.popped = mock.patch("soe2.helpers.linkcatch_box.new_links").start()
        self.refreshed = mock.patch("soe2.helpers.linkcatch_box.refresh").start()

    def tearDown(self):
        mock.patch.stopall()

    def test_saved_and_loaded_after_a_restart(self):
        LCW.catch(FakeApp(), link("https://a.example.com", "Trade"))
        LCW.catch(FakeApp(), link("https://b.example.com"))          # a new app: it reads the saved list first
        rows = LCW.caught(FakeApp()).rows
        self.assertEqual([r["url"] for r in rows], ["https://a.example.com", "https://b.example.com"])
        self.assertEqual(rows[0]["channel"], "Trade")
        self.assertEqual(rows[0]["site"], "a.example.com")
        self.assertIsInstance(rows[0]["ts"], float)

    def test_the_cap_drops_the_oldest(self):
        c = LC.Caught()
        for i in range(LC.MAX + 20):
            c.add(f"https://s{i}.example.com", f"https://s{i}.example.com", "Global", ts=i)
        self.assertEqual(LC.MAX, 500)
        self.assertEqual(len(c.rows), 500)
        self.assertEqual(c.rows[0]["url"], "https://s20.example.com")
        again = LC.Caught()
        again.load(c.saved())
        self.assertEqual(len(again.rows), 500)
        small = LC.Caught(most=3)
        small.load(c.saved())
        self.assertEqual([r["url"] for r in small.rows][-1], f"https://s{LC.MAX + 19}.example.com")
        self.assertEqual(len(small.rows), 3)

    def test_a_repeat_moves_to_the_top_and_keeps_its_count(self):
        app = FakeApp()
        for u in ("https://a.example.com", "https://b.example.com", "https://a.example.com"):
            LCW.catch(app, link(u))
        rows = LCW.caught(FakeApp()).rows
        self.assertEqual([r["url"] for r in rows], ["https://b.example.com", "https://a.example.com"], "newest last")
        self.assertEqual(rows[-1]["count"], 2, "the count is saved too")

    def test_no_name_is_saved(self):
        app = FakeApp()
        LCW.catch(app, gamelog.parse(GLOBAL)[2])
        LCW.catch(app, gamelog.parse(TRADE_WHISPER)[2])
        with open(P(LC.HISTORY_FILE), encoding="utf-8") as f:
            text = f.read()
        for name in ("SomePlayer", "Buyer", "GLD"):
            self.assertNotIn(name, text)
        saved = LC.Caught()
        saved.rows = [dict(LCW.caught(app).rows[0], who="SomePlayer", account="Acct")]
        self.assertEqual(set(saved.saved()["rows"][0]), set(LC.SAVED_FIELDS))
        loaded = LC.Caught()
        loaded.load({"rows": [{"url": "https://x.example.com", "ts": 1, "count": 1, "who": "SomePlayer"}]})
        self.assertNotIn("who", loaded.rows[0])

    def test_a_broken_file_fails_soft(self):
        with open(P(LC.HISTORY_FILE), "w", encoding="utf-8") as f:
            f.write("{not json")
        app = FakeApp()
        self.assertEqual(LCW.caught(app).rows, [])
        self.assertTrue(os.path.exists(P(LC.HISTORY_FILE) + ".bad"), "the broken file is kept aside, not lost")
        LCW.catch(app, link("https://a.example.com"))
        self.assertEqual(len(LCW.caught(FakeApp()).rows), 1)
        bad = LC.Caught()
        skipped = bad.load({"rows": [None, {"url": "ftp://x"}, {"url": "https://ok.example.com", "ts": "x"},
                                     {"url": "https://ok.example.com", "ts": 5, "count": 2, "channel": "Nope"}]})
        self.assertEqual(skipped, 3)
        self.assertEqual(bad.rows[0]["channel"], "")
        self.assertEqual(LC.Caught().load(["not", "a", "dict"]), 1)

    def test_the_box_pops_up_only_for_a_new_link(self):
        app = FakeApp()
        LCW.catch(app, link("https://a.example.com"))
        self.assertEqual(self.popped.call_count, 1, "a new link")
        LCW.catch(app, link("https://a.example.com"))
        self.assertEqual(self.popped.call_count, 1, "a repeat: no pop-up")
        self.assertEqual(self.refreshed.call_count, 1, "a repeat moves up in place")
        restarted = FakeApp()
        LCW.caught(restarted)
        self.assertEqual(self.popped.call_count, 1, "loading the history: no pop-up")
        LCW.catch(restarted, link("https://a.example.com"))
        self.assertEqual(self.popped.call_count, 1, "a link already in the history: no pop-up")
        LCW.catch(restarted, link("https://new.example.com"))
        self.assertEqual(self.popped.call_count, 2)

    def test_clear_empties_the_list_and_the_file(self):
        app = FakeApp()
        LCW.catch(app, link("https://a.example.com"))
        LCW.clear_history(app)
        self.assertEqual(LCW.caught(app).rows, [])
        self.assertEqual(LCW.caught(FakeApp()).rows, [], "cleared after a restart too")

    def test_the_time_shows_the_day_for_older_links(self):
        import time
        now = time.mktime((2026, 12, 21, 15, 0, 0, 0, 0, -1))
        self.assertEqual(LCW.when(now - 3600, now), "14:00")
        self.assertEqual(LCW.when(now - 86400, now), "Dec 20 15:00")


class HistoryWindow(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        fresh()
        LC.cfg()["on"] = True
        self.popped = mock.patch("soe2.helpers.linkcatch_box.new_links").start()

    def tearDown(self):
        mock.patch.stopall()
        self.root.destroy()

    def test_opens_with_the_history_newest_first_and_no_pop_up(self):
        old = FakeApp()
        LCW.catch(old, link("https://a.example.com"))
        LCW.caught(old).rows[0]["ts"] = 1000.0
        LCW.save_history(old)
        LCW.catch(old, link("https://b.example.com"))
        self.popped.reset_mock()
        app = FakeApp()
        app.root = self.root
        win = LCW.open_window(app)
        self.popped.assert_not_called()
        tv = win.tv
        sites = [tv.set(i, "site") for i in tv.get_children()]
        self.assertEqual(sites, ["b.example.com", "a.example.com"], "newest first")
        LCW.catch(app, link("https://a.example.com"))
        self.assertIs(win.tv, tv)
        self.assertEqual([tv.set(i, "site") for i in tv.get_children()], ["a.example.com", "b.example.com"],
                         "a repeat moves to the top in place")
        self.popped.assert_not_called()

    def test_clear_from_the_right_click_menu_keeps_the_widgets(self):
        app = FakeApp()
        app.root = self.root
        win = LCW.open_window(app)
        LCW.catch(app, link("https://a.example.com"))
        tv, button, empty = win.tv, win.open_b, win.empty
        first = tv.get_children()[0]
        tv.selection_set(first)
        acts = win.menu_actions(tv.selection())
        from soe2 import listkit
        blocks = listkit.menu_blocks(acts)
        self.assertEqual([a[0] for a in blocks["top"]], [LC.WORDS["open"]])
        self.assertEqual([a[0] for a in blocks["remove"]], [LC.WORDS["clear"]], "Clear goes with the remove lines")
        with mock.patch("soe2.ui.askbox.ask") as ask:
            win.ask_clear()
        yes = ask.call_args[0][2][0]
        self.assertEqual(yes[0], LC.WORDS["clear_yes"])
        yes[1]()
        self.root.update_idletasks()
        self.assertIs(win.tv, tv)
        self.assertIs(win.open_b, button)
        self.assertIs(win.empty, empty)
        self.assertEqual(tv.get_children(), ())
        self.assertTrue(empty.winfo_manager(), "the empty state shows in place")
        self.assertTrue(button.instate(["disabled"]))


    def menu_labels(self, app, tv, y):
        """The right-click menu list_menu shows at this height of the list: [(label, enabled)]."""
        from soe2 import listkit
        made = []
        real = listkit._menu

        def keep(w):
            made.append(real(w))
            return made[-1]

        class E:
            widget, x, x_root, y_root = tv, 5, 0, 0
        E.y = y
        with mock.patch("tkinter.Menu.tk_popup", lambda *a, **k: None), mock.patch.object(listkit, "_menu", keep):
            listkit.list_menu(app, E)
        m = made[-1]
        return [(m.entrycget(i, "label"), str(m.entrycget(i, "state")) == "normal")
                for i in range(m.index("end") + 1) if m.type(i) == "command"]

    def menu_app(self):
        app = FakeApp()
        app.root = self.root
        app.lists = {}
        app.list_register = lambda key, tree, delete=None, multi=True: (
            tree.configure(selectmode="extended" if multi else "browse"), app.lists.update({key: (tree, delete)}))
        app.listkit_owner = lambda tree: next(((k, d) for k, (t, d) in app.lists.items() if t is tree), (None, None))
        app.can_undo = lambda key: False
        return app

    def test_r223_full_right_click_menu_in_the_one_order(self):
        """r223 owner: Clear history works; the menu needs Delete for single links too."""
        app = self.menu_app()
        win = LCW.open_window(app)
        LCW.catch(app, link("https://a.example.com"))
        LCW.catch(app, link("https://b.example.com"))
        self.root.update()
        tv = win.tv
        first = tv.get_children()[0]
        x, y, _w, h = tv.bbox(first)
        got = self.menu_labels(app, tv, y + h // 2)
        self.assertEqual([lab for lab, _on in got],
                         [LC.WORDS["open"], "Copy", "Copy every row", "Select all", "Undo", LC.WORDS["clear"], "Delete"])
        self.assertTrue(dict(got)["Delete"])
        self.assertTrue(dict(got)["Select all"], "every link can be picked")
        self.assertEqual(tv.selection(), (first,), "the row under the mouse is picked")

    def test_r223_right_click_on_empty_space_offers_clear_history(self):
        app = self.menu_app()
        win = LCW.open_window(app)
        LCW.catch(app, link("https://a.example.com"))
        self.root.update()
        tv = win.tv
        tv.selection_remove(*tv.selection())
        got = dict(self.menu_labels(app, tv, tv.winfo_height() - 2))
        self.assertTrue(got[LC.WORDS["clear"]], "empty space still offers Clear history")
        self.assertFalse(got[LC.WORDS["open"]])
        self.assertFalse(got["Delete"])

    def test_r223_copy_puts_the_link_on_the_clipboard(self):
        from soe2 import listkit
        app = self.menu_app()
        win = LCW.open_window(app)
        LCW.catch(app, link("https://a.example.com/x"))
        LCW.catch(app, link("https://b.example.com"))
        tv = win.tv
        tv.selection_set(tv.get_children())
        self.assertTrue(listkit.copy_rows(tv))
        self.assertEqual(sorted(self.root.clipboard_get().split("\n")), ["https://a.example.com/x", "https://b.example.com"])

    def test_r223_delete_removes_the_picked_links_in_place_and_from_the_file(self):
        app = self.menu_app()
        win = LCW.open_window(app)
        for u in ("https://a.example.com", "https://b.example.com", "https://c.example.com"):
            LCW.catch(app, link(u))
        tv, button, empty = win.tv, win.open_b, win.empty
        keep = {tv.set(i, "site"): i for i in tv.get_children()}
        tv.selection_set([keep["a.example.com"], keep["c.example.com"]])
        self.assertTrue(button.instate(["disabled"]), "Open needs exactly one link")
        _key, delete = app.listkit_owner(tv)
        delete(tv.selection())
        self.root.update_idletasks()
        self.assertIs(win.tv, tv)
        self.assertIs(win.open_b, button)
        self.assertIs(win.empty, empty)
        self.assertEqual(tv.get_children(), (keep["b.example.com"],), "the other row stays, never rebuilt")
        self.assertEqual([r["site"] for r in LCW.caught(FakeApp()).rows], ["b.example.com"], "gone after a restart")


class CaughtRemove(unittest.TestCase):
    def test_remove_takes_only_the_given_rows(self):
        c = LC.Caught()
        a, _n = c.add("a.example.com", "https://a.example.com", "Global", ts=1)
        b, _n = c.add("b.example.com", "https://b.example.com", "Global", ts=2)
        self.assertEqual(c.remove([a["id"], "nope"]), 1)
        self.assertEqual(c.rows, [b])
        self.assertEqual(c.remove([]), 0)


class BoxRows(unittest.TestCase):
    def test_newest_first_at_most_five(self):
        rows = [{"id": i} for i in range(8)]
        self.assertEqual([r["id"] for r in LC.box_rows(rows)], [7, 6, 5, 4, 3])
        self.assertEqual(LC.box_rows([]), [])


if __name__ == "__main__":
    unittest.main()
