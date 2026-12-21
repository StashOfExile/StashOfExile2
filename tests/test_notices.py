"""App notices: a signed file from main, plain text, links only to our GitHub or Discord, each shown once at the top
of Home, and the Update needed box below the oldest supported version. No network: every download is faked.

    python3.12 -m unittest tests.test_notices"""
import datetime
import json
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-notices-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from nacl.signing import SigningKey               # noqa: E402

from soe2 import datasync as DS                   # noqa: E402
from soe2.config import SETTINGS                  # noqa: E402
from soe2.core import notices as N                # noqa: E402

TODAY = datetime.date(2026, 12, 21)
MAIN = SigningKey.generate()                      # test keys only, made here at run time, never saved
BACKUP = SigningKey.generate()
OTHER = SigningKey.generate()
KEYS = (MAIN.verify_key.encode().hex(), BACKUP.verify_key.encode().hex())


def notice(**kw):
    n = {"id": "move-3412", "posted": "2026-12-21", "text": "Version 3.4.12 moves your data files into a data folder.",
         "link": "https://discord.gg/8dwn9kaGNr"}
    n.update(kw)
    return {k: v for k, v in n.items() if v is not None}


def blob_of(*notices, **top):
    return json.dumps(dict(top, notices=list(notices))).encode("utf-8")


def sig(blob, key=MAIN):
    return key.sign(blob).signature.hex()


def read(blob, s, version="3.4.12", keys=KEYS):
    return N.read(blob, s, keys=keys, version=version, today=TODAY)


class Signature(unittest.TestCase):
    def test_good(self):
        b = blob_of(notice())
        self.assertEqual([n["id"] for n in read(b, sig(b))["notices"]], ["move-3412"])

    def test_bad(self):
        b = blob_of(notice())
        bad = bytearray(bytes.fromhex(sig(b)))
        bad[0] ^= 1
        self.assertEqual(read(b, bad.hex())["notices"], [])
        self.assertEqual(read(b, "not hex")["notices"], [])
        self.assertEqual(read(b, "")["notices"], [])
        changed = b.replace(b"data folder", b"evil folder")
        self.assertEqual(read(changed, sig(b))["notices"], [])

    def test_wrong_key(self):
        b = blob_of(notice(), min_version="9.0.0")
        r = read(b, sig(b, OTHER))
        self.assertEqual(r["notices"], [])
        self.assertEqual(N.needs_update(r, "3.4.12"), "")

    def test_backup_key(self):
        b = blob_of(notice())
        self.assertEqual(len(read(b, sig(b, BACKUP))["notices"]), 1)

    def test_placeholder_keys_verify_nothing(self):
        b = blob_of(notice())
        self.assertEqual(N.read(b, sig(b), version="3.4.12", today=TODAY)["notices"], [])
        self.assertFalse(N.verify(b, sig(b), ("", "")))


class Shape(unittest.TestCase):
    def one(self, **kw):
        b = blob_of(notice(**kw))
        return read(b, sig(b))["notices"]

    def test_text_cap(self):
        self.assertEqual(len(self.one(text="a" * 280)), 1)
        self.assertEqual(self.one(text="a" * 281), [])          # refused, never cut

    def test_plain_text_only(self):
        self.assertEqual(self.one(text="two\nlines"), [])
        self.assertEqual(self.one(text="<b>bold</b>"), [])
        self.assertEqual(self.one(text="see https://example.com"), [])
        self.assertEqual(self.one(text="see www.example.com"), [])
        self.assertEqual(self.one(text="ok\x07 text")[0]["text"], "ok text")

    def test_bad_link_dropped(self):
        for url in ("https://example.com/", "http://github.com/StashOfExile/StashOfExile2/",
                    "https://github.com/someone/else", "https://discord.gg/other", "javascript:alert(1)",
                    "https://github.com/StashOfExile/StashOfExile2/../x"):
            self.assertEqual(self.one(link=url), [], url)

    def test_app_picks_the_label(self):
        self.assertEqual(self.one()[0]["label"], "Discord")
        self.assertEqual(self.one(link="https://github.com/StashOfExile/StashOfExile2/releases")[0]["label"], "GitHub")
        self.assertEqual(self.one(link=None)[0]["label"], "")
        self.assertEqual(self.one(label="Click me"), [])           # the file can't set a label

    def test_no_actions_or_unknown_keys(self):
        self.assertEqual(self.one(action="settings"), [])
        b = json.dumps({"notices": [notice()], "run": "x"}).encode()
        self.assertEqual(read(b, sig(b))["notices"], [])

    def test_at_most_three(self):
        b = blob_of(*[notice(id=f"n{i}") for i in range(4)])
        self.assertEqual(read(b, sig(b))["notices"], [])
        b = blob_of(*[notice(id=f"n{i}") for i in range(3)])
        self.assertEqual(len(read(b, sig(b))["notices"]), 3)

    def test_file_cap(self):
        b = blob_of(notice()) + b" " * N.MAX_BYTES
        self.assertEqual(read(b, sig(b))["notices"], [])

    def test_expired_and_versions(self):
        self.assertEqual(self.one(expires="2026-12-20"), [])
        self.assertEqual(len(self.one(expires="2026-12-21")), 1)
        self.assertEqual(self.one(versions_below="3.4.12"), [])
        self.assertEqual(len(self.one(versions_below="3.4.13")), 1)

    def test_discord_links_match_about(self):
        with open(os.path.join(ROOT, "soe2", "about_page.py"), encoding="utf-8") as f:
            src = f.read()
        for url in N.DISCORD_LINKS:
            self.assertIn(f'"{url}"', src)


class Seen(unittest.TestCase):
    def test_shown_once(self):
        b = blob_of(notice(), notice(id="second"))
        board = read(b, sig(b))
        s = {}
        self.assertEqual([n["id"] for n in N.unseen(board, s)], ["move-3412", "second"])
        N.mark_seen("move-3412", s)
        self.assertEqual([n["id"] for n in N.unseen(board, s)], ["second"])
        N.mark_seen("move-3412", s)
        self.assertEqual(s[N.SEEN_KEY], ["move-3412"])


class MinVersion(unittest.TestCase):
    def test_old_version_shows_the_update_line(self):
        b = blob_of(min_version="3.4.12")
        board = read(b, sig(b))
        self.assertEqual(N.needs_update(board, "3.4.8"), "3.4.12")
        self.assertEqual(N.needs_update(board, "3.4.12"), "")
        self.assertEqual(N.needs_update(board, "3.5.0"), "")
        from soe2.ui import noticebox as NB
        line, tip = NB.update_words("3.4.12", "3.4.8")
        self.assertEqual(line, "Version 3.4.8 is no longer supported. Update to 3.4.12 to keep game data current.")
        self.assertEqual(tip, "Checks GitHub and asks before it downloads version 3.4.12.")

    def test_bad_min_version_is_refused(self):
        b = blob_of(notice(), min_version="soon")
        self.assertEqual(read(b, sig(b)), {"min_version": "", "notices": []})


class Download(unittest.TestCase):
    def setUp(self):
        for p in N._paths():
            if os.path.exists(p):
                os.remove(p)

    def test_kept_only_when_signed(self):
        b = blob_of(notice())
        with mock.patch.object(N, "PUBLIC_KEYS", KEYS):
            files = {N.REMOTE: b, N.REMOTE + ".sig": sig(b, OTHER).encode()}
            with mock.patch.object(DS, "_get", lambda name, limit=0: files.get(name)):
                DS.take_notices()
            self.assertFalse(os.path.exists(N._paths()[0]))
            files[N.REMOTE + ".sig"] = sig(b).encode()
            with mock.patch.object(DS, "_get", lambda name, limit=0: files.get(name)):
                DS.take_notices()
            self.assertTrue(os.path.exists(N._paths()[0]))
            N._cache.clear()
            self.assertEqual(len(N.saved()["notices"]), 1)
            N._cache.clear()

    def test_fails_soft_offline(self):
        def down(name, limit=0):
            raise OSError("offline")
        with mock.patch.object(DS, "_get", down):
            DS.take_notices()                                  # logs, never raises
        self.assertFalse(os.path.exists(N._paths()[0]))
        N._cache.clear()
        self.assertEqual(N.saved(), {"min_version": "", "notices": []})
        N._cache.clear()

    def test_rides_the_daily_run(self):
        calls = []
        with mock.patch.object(N, "PUBLIC_KEYS", KEYS), \
                mock.patch.object(DS, "_get", lambda name, limit=0: calls.append(name)):
            DS.run_once()
        self.assertEqual(calls, [N.REMOTE, DS.MANIFEST])            # the same run, the same host, no new timer

    def test_no_key_built_in_no_fetch(self):
        calls = []
        with mock.patch.object(N, "PUBLIC_KEYS", ("", "")), \
                mock.patch.object(DS, "_get", lambda name, limit=0: calls.append(name)):
            DS.run_once()
        self.assertEqual(calls, [DS.MANIFEST], "3.4.12 ships with no key: no notice is fetched until the owner adds his")
        self.assertTrue(DS.RAW.startswith("https://raw.githubusercontent.com/StashOfExile/StashOfExile2/"))

    def test_sign_tool(self):
        from tools import sign_notice as SN
        d = tempfile.mkdtemp(prefix="soe2-sign-")
        kp, fp = os.path.join(d, "k.ed25519"), os.path.join(d, "notices.json")
        with open(kp, "w") as f:
            f.write(MAIN.encode().hex())
        with open(fp, "wb") as f:
            f.write(blob_of(notice()))
        with mock.patch("builtins.print") as out:
            SN.main(["--key", kp, "--file", fp])
        printed = " ".join(str(a) for c in out.call_args_list for a in c.args)
        self.assertNotIn(MAIN.encode().hex(), printed)
        with open(fp, "rb") as f, open(fp + ".sig") as g:
            self.assertEqual(len(read(f.read(), g.read())["notices"]), 1)
        with open(fp, "wb") as f:
            f.write(blob_of(notice(text="a" * 281)))
        with self.assertRaises(SystemExit):
            SN.main(["--key", kp, "--file", fp])


class Home(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.geometry("1200x900")
        from soe2 import style
        style.apply_look()

    @classmethod
    def tearDownClass(cls):
        N._cache.clear()
        cls.root.destroy()

    def setUp(self):
        from soe2 import dashboard_page as D
        self.D = D
        SETTINGS.pop(N.SEEN_KEY, None)
        self.saves = mock.patch("soe2.ui.noticebox.save_json")
        self.saves.start()

    def tearDown(self):
        self.saves.stop()
        SETTINGS.pop(N.SEEN_KEY, None)
        N._cache.clear()

    def dash(self, board):
        N._cache["board"] = board
        app = mock.MagicMock()
        app.pc_recs.return_value = []
        app.in_tray = True
        app.drawer_look_on = None
        app.er_ask_win = None
        d = self.D.Dashboard(app, self.root)
        d.pack(fill="both", expand=True)
        self.root.update()
        d.redraw()
        self.root.update()
        self.addCleanup(d.destroy)
        return d, app

    def texts(self, d):
        return [d.itemcget(i, "text") for i in d.find_all() if d.type(i) == "text"]

    def test_notice_shows_once_and_close_keeps_the_rest(self):
        b = blob_of(notice())
        d, _app = self.dash(read(b, sig(b)))
        self.assertIn(N.unseen(N._cache["board"], {})[0]["text"], self.texts(d))
        self.assertIn("Discord ↗", self.texts(d))
        hello = [i for i in d.find_all() if d.type(i) == "text" and d.itemcget(i, "text") == "Price Checks"]
        y0 = d.coords(hello[0])[1]
        from soe2.ui import noticebox as NB
        self.assertTrue(NB.close_top(d))
        self.assertNotIn(N.unseen(N._cache["board"], {})[0]["text"], self.texts(d))
        self.assertTrue(d.find_withtag(hello[0]))                      # the same item, moved up, not rebuilt
        self.assertLess(d.coords(hello[0])[1], y0)
        self.assertEqual(SETTINGS[N.SEEN_KEY], ["move-3412"])
        d.redraw()
        self.assertNotIn("Notice from StashOfExile2", " ".join(self.texts(d)).replace("NOTICE", "Notice"))
        self.assertFalse(NB.close_top(d))

    def test_link_opens_only_our_link(self):
        b = blob_of(notice())
        d, _app = self.dash(read(b, sig(b)))
        with mock.patch("soe2.ui.outlink.webbrowser.open") as op:
            d.acts["ntl_move-3412"]()
        op.assert_called_once_with("https://discord.gg/8dwn9kaGNr")

    def test_old_version_shows_update_and_one_orange_button(self):
        b = blob_of(min_version="99.0.0")
        d, app = self.dash(read(b, sig(b)))
        self.assertIn("! Unsupported", self.texts(d))
        self.assertIn("Update", self.texts(d))
        d.acts["nt_update_go"]()
        app.check_updates.assert_called_once_with("ask")
        from soe2.ui import noticebox as NB
        self.assertFalse(NB.close_top(d))                              # it has no ×: it stays until you update

    def test_about_shows_the_update_line_only_when_old(self):
        from soe2.ui import noticebox as NB
        app = mock.MagicMock()
        b = blob_of(min_version="99.0.0")
        N._cache["board"] = read(b, sig(b))
        box = NB.about_update(app, self.root, "#111111", "#eeeeee")
        self.assertIsNotNone(box)
        self.addCleanup(box.destroy)
        btn = [w for row in box.winfo_children() for w in row.winfo_children() if w.winfo_class() == "TButton"]
        self.assertEqual([w.cget("text") for w in btn], ["Update"])
        btn[0].invoke()
        app.check_updates.assert_called_once_with("ask")
        N._cache["board"] = {"min_version": "", "notices": []}
        self.assertIsNone(NB.about_update(app, self.root, "#111111", "#eeeeee"))

    def test_nothing_shows_without_a_file(self):
        d, _app = self.dash({"min_version": "", "notices": []})
        self.assertNotIn("! Unsupported", self.texts(d))
        self.assertFalse([k for k in d.acts if k.startswith(("ntx_", "nt_update"))])


if __name__ == "__main__":
    unittest.main()
