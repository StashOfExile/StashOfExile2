"""Patch Notes come from the board (3.4.1: from the Steam news feed only); the app keeps the last list."""
import os
import re
import unittest
from unittest import mock

from soe2 import patchnotes as PN

GGG_URL = re.compile(r"https?://(?:[a-z0-9-]+\.)*pathofexile[a-z0-9-]*\.[a-z]", re.I)
GGG_FETCH = re.compile(r"\bfetch\s*\(([^)]{0,400})", re.I)


def ggg_reads(src_dir):
    """Lines in the board's JS files with an http or https address on any pathofexile site, or a fetch whose argument
    names one. Naming a site in plain words or in an allow list is fine; reading it is not."""
    hits = []
    for d, _s, files in os.walk(src_dir):
        for f in files:
            if not f.endswith(".js"):
                continue
            text = open(os.path.join(d, f), encoding="utf-8").read()
            found = list(GGG_URL.finditer(text))
            found += [m for m in GGG_FETCH.finditer(text) if "pathofexile" in m.group(1).lower()]
            for m in found:
                hits.append(f"{f}:{text.count(chr(10), 0, m.start()) + 1}")
    return hits

class FromBoard(unittest.TestCase):
    def test_keeps_only_https_links(self):
        saved = {}
        with mock.patch("soe2.patchnotes.cached", return_value={}), \
             mock.patch("soe2.patchnotes.save_json", side_effect=lambda f, d: saved.update(d)), \
             mock.patch("soe2.board.call", return_value=(True, {"notes": [
                 {"title": "0.5.5h Patch Notes", "url": "https://www.pathofexile.com/forum/view-thread/1", "at": 2},
                 {"title": "bad", "url": "javascript:x"}]})), \
             mock.patch("threading.Thread") as th:
            PN._busy["on"] = False
            PN.refresh(force=True)
            th.call_args.kwargs["target"]()
        self.assertEqual([n["title"] for n in saved["notes"]], ["0.5.5h Patch Notes"])

    def test_board_down_keeps_last_list(self):
        saved = {}
        have = {"notes": [{"title": "old", "url": "https://x"}], "at": 0}
        with mock.patch("soe2.patchnotes.cached", return_value=have), \
             mock.patch("soe2.patchnotes.save_json", side_effect=lambda f, d: saved.update(d)), \
             mock.patch("soe2.board.call", return_value=(False, "down")), \
             mock.patch("threading.Thread") as th:
            PN._busy["on"] = False
            PN.refresh(force=True)
            th.call_args.kwargs["target"]()
        self.assertEqual(saved["notes"][0]["title"], "old")


if __name__ == "__main__":
    unittest.main()


class NoKey(unittest.TestCase):
    """n20261130za: Patch Notes are asked for without the board key, so the board answers from its cache."""
    def test_no_key_and_the_board_keeps_it(self):
        import os
        import shutil
        import subprocess
        from soe2 import board as B
        seen = []

        class R:
            status_code = 200

            def json(self):
                return {}

        def get(method, url, **kw):
            seen.append("Authorization" in kw["headers"])
            return R()
        with mock.patch.object(B, "configured", lambda: True), mock.patch.object(B, "url", lambda: "https://b"), \
                mock.patch.object(B, "session", lambda: {"token": "secret"}):
            B.call("GET", "/patchnotes", get=get)
        self.assertEqual(seen, [False])
        if not shutil.which("node"):
            self.skipTest("needs node")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        r = subprocess.run(["node", os.path.join(root, "board", "test", "freeplan.test.mjs")], capture_output=True,
                           text=True, timeout=120)
        self.assertIn("free plan: ok", r.stdout, r.stderr[-1500:])


class Rows(unittest.TestCase):
    def test_source_and_day(self):
        n = {"title": "x", "url": "https://store.steampowered.com/news/app/2694490/view/1", "at": 1788393600}
        self.assertEqual(PN.source_of(n), "Steam")
        self.assertEqual(PN.source_of({"url": "https://www.pathofexile.com/forum/view-thread/1"}), "GGG Forum")
        # A91: the SoE2 bot's posts from GGG's Discord link to pathofexile2.com
        self.assertEqual(PN.source_of({"url": "https://www.pathofexile2.com/forum/view-thread/2"}), "GGG Forum")
        self.assertRegex(PN.day_of(n), r"^[A-Z][a-z]{2}, [A-Z][a-z]+ \d{1,2}, 20\d\d$")

    def test_new_after_the_first_list_until_opened(self):
        from soe2.config import SETTINGS
        keep = {k: SETTINGS.get(k) for k in ("patch_known", "patch_new")}
        try:
            SETTINGS.pop("patch_known", None); SETTINGS.pop("patch_new", None)
            with mock.patch("soe2.patchnotes.save_json"):
                PN._note_new([{"url": "a"}])
                self.assertFalse(PN.is_new({"url": "a"}))
                PN._note_new([{"url": "b"}, {"url": "a"}])
                self.assertTrue(PN.is_new({"url": "b"}))
                PN.mark_seen("b")
                self.assertFalse(PN.is_new({"url": "b"}))
        finally:
            for k, v in keep.items():
                SETTINGS.pop(k, None) if v is None else SETTINGS.__setitem__(k, v)


class Pinned(unittest.TestCase):
    """Owner, 7 Dec 2026: GGG's own patch-notes page is always first, a plain link; nothing reads that page."""
    def test_the_link(self):
        self.assertEqual(PN.PINNED, {"title": "Path of Exile 2: Patch Notes Forum",
                                     "url": "https://pathofexile2.com/community/patch-notes"})

    def test_first_on_the_dashboard_and_never_fetched(self):
        import os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        dash = open(os.path.join(root, "soe2", "dashboard_page.py"), encoding="utf-8").read()
        self.assertIn("rows = [PN.PINNED] + PN.latest(3)", dash)
        self.assertEqual(ggg_reads(os.path.join(root, "board", "src")), [],
                         "the board uses only documented resources: it never reads GGG's site")

    def test_the_ggg_read_check_catches_a_planted_fetch(self):
        import os
        import shutil
        import tempfile
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        tmp = tempfile.mkdtemp(prefix="soe2-gggread-")
        src = os.path.join(tmp, "src")
        shutil.copytree(os.path.join(root, "board", "src"), src)
        self.assertEqual(ggg_reads(src), [], "naming the site in the allow list is fine")
        for planted in ('await fetch("https://www.pathofexile.com/forum/view-forum/2212");',
                        "const r = await fetch(`https://${host}.pathofexile2.com/x`);",
                        "const u = 'http://pathofexile2.com/community/patch-notes';"):
            with open(os.path.join(src, "planted.js"), "w", encoding="utf-8") as f:
                f.write(planted + "\n")
            self.assertTrue(ggg_reads(src), planted)
