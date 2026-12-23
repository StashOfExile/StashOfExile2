"""The daily data pull request's guard: anything unusual marks it for review, and it never fails open."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import data_guard as G                                     # noqa: E402

OLD = {"items": [{"name": f"Item {i}", "text": "a short line of mod text"} for i in range(100)]}
CONFIG = ('x = 1\nBUNDLED_DATA = {"modlists.json": 2, "gamedata.json": 1,\n'
          '                "bossdata.json": 6}   # note\nDATA_UPDATED = []\n')


def text(d):
    return json.dumps(d, indent=1)


class Flags(unittest.TestCase):
    def test_a_normal_update_passes(self):
        new = json.loads(text(OLD))
        new["items"].append({"name": "Item 100", "text": "another short line of text"})
        self.assertEqual(G.flags("x.json", text(OLD), text(new)), [])

    def test_big_size_change(self):
        self.assertIn("size", G.flags("x.json", text(OLD), text({"items": OLD["items"][:50]})))

    def test_big_entry_change(self):
        old, new = {f"k{i}": 1 for i in range(100)}, {f"k{i}": 1 for i in range(60)}
        self.assertIn("entries", G.flags("x.json", text(old), text(new)))

    def test_a_planted_long_string(self):
        new = json.loads(text(OLD))
        new["items"][3]["text"] = "x" * 2500
        self.assertIn("long text", G.flags("x.json", text(OLD), text(new)))

    def test_a_string_much_longer_than_its_field(self):
        new = json.loads(text(OLD))
        new["items"][3]["text"] = "y" * 200
        self.assertIn("long text", G.flags("x.json", text(OLD), text(new)))

    def test_new_and_missing(self):
        self.assertEqual(G.flags("new.json", None, "{}"), ["new file"])
        self.assertEqual(G.flags("x.json", "{}", None), ["missing"])

    def test_not_a_data_file(self):
        self.assertEqual(G.flags("snapshots/poe2-1.json.gz", "a", "b"), ["not a data file"])
        self.assertEqual(G.flags("tools/x.py", "a", "b"), ["not a data file"])

    def test_config_numbers_up_by_one_pass(self):
        new = CONFIG.replace('"gamedata.json": 1', '"gamedata.json": 2').replace('"bossdata.json": 6', '"bossdata.json": 7')
        self.assertEqual(G.flags("soe2/config.py", CONFIG, new), [])

    def test_config_anything_else_needs_review(self):
        for new in (CONFIG.replace('"gamedata.json": 1', '"gamedata.json": 3'),          # a jump
                    CONFIG.replace('"gamedata.json": 1', '"gamedata.json": 0'),          # down
                    CONFIG.replace('"gamedata.json": 1', '"gamedata.jsn": 2'),           # a new key
                    CONFIG.replace("# note", "# other"),                                 # other text
                    CONFIG.replace("x = 1", "x = 2"),                                    # outside the block
                    CONFIG + "import os\n"):                                             # an added line
            with self.subTest(new=new):
                self.assertEqual(G.flags("soe2/config.py", CONFIG, new), ["config change"])


class Repo(unittest.TestCase):
    """The whole run on a real git repo with a staged change, as in the job."""
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="soe2-guard-")
        for args in (("init", "-q"), ("config", "user.email", "t@example.com"), ("config", "user.name", "t")):
            subprocess.run(["git", *args], cwd=self.d, check=True)
        self.write("x.json", text(OLD))
        self.write("y.json", text(OLD))
        os.makedirs(os.path.join(self.d, "soe2"))
        self.write("soe2/config.py", CONFIG)
        subprocess.run(["git", "add", "-A"], cwd=self.d, check=True)
        subprocess.run(["git", "commit", "-qm", "start"], cwd=self.d, check=True)

    def write(self, path, data, raw=False):
        with open(os.path.join(self.d, path), "wb" if raw else "w", **({} if raw else {"encoding": "utf-8"})) as f:
            f.write(data)

    def stage(self, *args):
        subprocess.run(["git", *args], cwd=self.d, check=True, capture_output=True)

    def run_guard(self, argv=()):
        out = os.path.join(tempfile.mkdtemp(), "out.txt")
        buf = io.StringIO()
        with mock.patch.object(G, "ROOT", self.d), mock.patch.dict(os.environ, {"GITHUB_OUTPUT": out}), \
                mock.patch("sys.stdout", buf):
            code = G.main(list(argv))
        with open(out, encoding="utf-8") as f:
            return code, f.read(), buf.getvalue()

    def test_a_normal_staged_update_passes(self):
        new = json.loads(text(OLD))
        new["items"][0]["text"] = "a changed short line"
        self.write("x.json", text(new))
        self.write("soe2/config.py", CONFIG.replace('"gamedata.json": 1', '"gamedata.json": 2'))
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[:2], (0, "review=no\n"))

    def test_deleted_file(self):
        self.stage("rm", "-q", "y.json")
        code, out, said = self.run_guard()
        self.assertEqual(out, "review=yes\n")
        self.assertIn("y.json: missing", said)

    def test_empty_staged_list(self):
        self.assertEqual(self.run_guard()[1], "review=yes\n")

    def test_rename(self):
        self.stage("mv", "y.json", "z.json")
        code, out, said = self.run_guard()
        self.assertEqual(out, "review=yes\n")
        self.assertIn("z.json: renamed or copied", said)

    def test_invalid_utf8(self):
        self.write("x.json", b'{"items": "\xff\xfe"}', raw=True)
        self.stage("add", "-A")
        code, out, said = self.run_guard()
        self.assertEqual(out, "review=yes\n")
        self.assertIn("x.json: not UTF-8", said)

    def test_a_snapshot_or_other_file(self):
        self.write("note.gz", b"\x1f\x8b binary", raw=True)
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[1], "review=yes\n")

    def test_a_crash_means_review(self):
        with mock.patch.object(G, "staged", side_effect=RuntimeError("boom")):
            code, out, said = self.run_guard()
        self.assertEqual((code, out), (0, "review=yes\n"))
        self.assertIn("guard error: RuntimeError", said)

    def test_config_outside_the_pattern(self):
        self.write("soe2/config.py", CONFIG.replace("x = 1", "x = 2"))
        self.stage("add", "-A")
        code, out, said = self.run_guard()
        self.assertEqual(out, "review=yes\n")
        self.assertIn("soe2/config.py: config change", said)

    def test_flagged_file_named_only(self):
        new = json.loads(text(OLD))
        new["items"][0]["text"] = "z" * 3000
        self.write("x.json", text(new))
        self.stage("add", "-A")
        code, out, said = self.run_guard()
        self.assertEqual(out, "review=yes\n")
        self.assertNotIn("zzz", said, "only the file's name, never its text")


class VersionName(unittest.TestCase):
    def test_unsafe_names(self):
        for v in ("../x", "a/b", "a b", "$(x)", "-x", "", "x" * 41, "..", "a\\b", "a;b", "1.0\n"):
            with self.subTest(v=v):
                self.assertFalse(G.safe_name(v))
                self.assertIsNone(G.snapshot_path(v))

    def test_valid_names(self):
        for v in ("0.5.5.10", "1.0.0.1b", "unknown", "x" * 40):
            with self.subTest(v=v):
                p = G.snapshot_path(v)
                self.assertEqual(os.path.dirname(p), os.path.realpath(os.path.join(G.ROOT, "snapshots")))

    def run_check(self, text_in_file):
        d = tempfile.mkdtemp()
        data = os.path.join(d, "data")
        os.makedirs(data)
        if text_in_file is not None:
            with open(os.path.join(data, "version.txt"), "w", encoding="utf-8") as f:
                f.write(text_in_file)
        with mock.patch("sys.stdout", io.StringIO()):
            return G.main(["--version", data])

    def test_the_jobs_version_check(self):
        self.assertEqual(self.run_check("0.5.5.10\n"), 0)
        self.assertEqual(self.run_check(None), 0, "no version.txt reads as unknown, a safe name")
        for bad in ("../../soe2/x", "a b", "$(touch x)", "-rf", ""):
            with self.subTest(bad=bad):
                self.assertEqual(self.run_check(bad), 1)

    def test_it_runs_before_any_write(self):
        with open(os.path.join(ROOT, ".github", "workflows", "game-data.yml"), encoding="utf-8") as f:
            wf = f.read()
        self.assertLess(wf.index('python tools/data_guard.py --version "../repoe/data"'),
                        wf.index("python tools/update_game_data.py"))


class Snapshots(Repo):
    def snap(self, name, data):
        import gzip
        os.makedirs(os.path.join(self.d, "snapshots"), exist_ok=True)
        self.write(f"snapshots/{name}", gzip.compress(json.dumps(data).encode("utf-8")), raw=True)

    def setUp(self):
        super().setUp()
        self.snap("poe2-1.0.json.gz", OLD)
        self.stage("add", "-A")
        self.stage("commit", "-qm", "snapshot")

    def test_a_lone_new_snapshot_passes(self):
        new = json.loads(text(OLD))
        new["items"][0]["text"] = "changed short text"
        self.snap("poe2-1.1.json.gz", new)
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[1], "review=no\n")

    def test_with_another_new_file(self):
        self.snap("poe2-1.1.json.gz", OLD)
        self.write("extra.json", "{}")
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[1], "review=yes\n")

    def test_a_big_change(self):
        self.snap("poe2-1.1.json.gz", {"items": OLD["items"][:30]})
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[1], "review=yes\n")

    def test_an_unsafe_name(self):
        self.snap("poe2-a b.json.gz", OLD)
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[1], "review=yes\n")

    def test_a_changed_snapshot_passes(self):
        """A patch's snapshot is written again when its data differs: packed, so it has to be read unpacked."""
        new = json.loads(text(OLD))
        new["items"][0]["text"] = "changed short text"
        self.snap("poe2-1.0.json.gz", new)
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[1], "review=no\n")

    def test_a_changed_snapshot_that_lost_items(self):
        self.snap("poe2-1.0.json.gz", {"items": OLD["items"][:30]})
        self.stage("add", "-A")
        code, out, said = self.run_guard()
        self.assertEqual(out, "review=yes\n")
        self.assertIn("poe2-1.0.json.gz: size", said)

    def test_a_changed_snapshot_with_a_planted_text(self):
        new = json.loads(text(OLD))
        new["items"][3]["text"] = "x" * 2500
        self.snap("poe2-1.0.json.gz", new)
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[1], "review=yes\n")

    def test_a_changed_snapshot_that_is_not_gzip(self):
        self.write("snapshots/poe2-1.0.json.gz", b"plain", raw=True)
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[1], "review=yes\n")

    def test_not_gzip(self):
        os.makedirs(os.path.join(self.d, "snapshots"), exist_ok=True)
        self.write("snapshots/poe2-1.1.json.gz", b"plain", raw=True)
        self.stage("add", "-A")
        self.assertEqual(self.run_guard()[1], "review=yes\n")


class Workflow(unittest.TestCase):
    """The job's title test: only an exact review=no auto-merges."""
    STEP = ('TITLE="Game data update (needs review)"\n'
            'if [ "$(cat _guard.txt 2>/dev/null)" = "review=no" ]; then TITLE="Game data update"; fi\n'
            'echo "$TITLE"\n')

    def title(self, content):
        d = tempfile.mkdtemp()
        if content is not None:
            with open(os.path.join(d, "_guard.txt"), "w", encoding="utf-8") as f:
                f.write(content)
        r = subprocess.run(["bash", "-e", "-c", self.STEP], cwd=d, capture_output=True, text=True)
        return r.stdout.strip()

    def test_the_step_is_in_the_workflow(self):
        with open(os.path.join(ROOT, ".github", "workflows", "game-data.yml"), encoding="utf-8") as f:
            wf = f.read()
        for line in self.STEP.splitlines()[:2]:
            self.assertIn(line, wf)
        self.assertIn("python tools/data_guard.py --ref HEAD || true", wf)

    def test_the_checks_result_is_posted_only_after_a_green_run(self):
        """GitHub holds a job's own pull request checks. The run the job started counts, and only when it passed."""
        with open(os.path.join(ROOT, ".github", "workflows", "game-data.yml"), encoding="utf-8") as f:
            wf = f.read()
        watch = wf.index('gh run watch "$RUN_ID" --exit-status')
        post = wf.index('"repos/$GITHUB_REPOSITORY/statuses/$HEAD_SHA" -f state=success -f context=checks')
        merge = wf.index('gh pr merge "$BRANCH" --squash')
        self.assertTrue(watch < post < merge)
        self.assertEqual(wf.count("state=success"), 1)
        self.assertIn("statuses: write", wf)

    def test_every_pull_request_that_waits_says_so_in_discord(self):
        with open(os.path.join(ROOT, ".github", "workflows", "game-data.yml"), encoding="utf-8") as f:
            wf = f.read()
        kept = wf[wf.index("kept though not in the new files"):]
        self.assertIn("python tools/discord_line.py", kept[:kept.index("exit 0")])

    def test_only_review_no_merges(self):
        self.assertEqual(self.title("review=no\n"), "Game data update")
        for bad in (None, "", "review=yes\n", "review=no\nreview=yes\n", "garbage"):
            with self.subTest(content=bad):
                self.assertEqual(self.title(bad), "Game data update (needs review)")


if __name__ == "__main__":
    unittest.main()
