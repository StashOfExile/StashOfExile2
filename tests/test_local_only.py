"""Local-only files: the pre-push check on plain commits, merge commits and data files."""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import check_local_only as L                              # noqa: E402
import pre_push as P                                      # noqa: E402

WORD = "vulnera" + "bility"                               # built, so this file passes the check itself


class PrePush(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="soe2-prepush-")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.commit("a.txt", "start\n", "Start")
        self.patch = mock.patch.object(L, "ROOT", self.repo)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, capture_output=True, text=True, check=True).stdout.strip()

    def commit(self, path, text, msg):
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)
        self.git("add", path)
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def check(self, ref="refs/heads/main"):
        base = self.git("rev-list", "--max-parents=0", "HEAD")
        return P.problems(ref, self.git("rev-list", f"{base}..HEAD").split())

    def test_plain_commit_is_checked(self):
        self.commit("notes.md", f"a {WORD} here\n", "Hygiene")
        self.assertTrue(self.check())

    def test_merge_commit_is_checked(self):
        self.git("checkout", "-q", "-b", "side")
        self.commit("b.txt", "side\n", "Side")
        self.git("checkout", "-q", "main")
        self.commit("c.txt", "main\n", "Main")
        self.git("merge", "-q", "--no-ff", "--no-commit", "side")
        with open(os.path.join(self.repo, "c.txt"), "a", encoding="utf-8") as f:
            f.write(f"{WORD} added in the merge\n")
        os.makedirs(os.path.join(self.repo, "relay"), exist_ok=True)
        with open(os.path.join(self.repo, "relay/notes.md"), "w", encoding="utf-8") as f:
            f.write("x\n")
        self.git("add", "c.txt", "relay/notes.md")
        self.git("commit", "-q", "-m", "Merge")
        merge = self.git("rev-parse", "HEAD")
        found = P.problems("refs/heads/main", [merge])
        self.assertIn(f"{merge[:7]}: c.txt", found)
        self.assertIn(f"{merge[:7]}: relay/notes.md", found)

    def test_data_file_lines_are_skipped(self):
        self.commit("soe2/gamedata.json", f'{{"text": "{WORD}"}}\n', "Data")
        self.assertEqual(self.check(), [])

    def test_data_file_path_is_still_checked(self):
        self.commit("relay/data.json", "{}\n", "Data")
        self.assertTrue(self.check())

    def test_report_page_passes_and_only_that_path(self):
        self.commit("SECURITY.md", "# Security\n", "Hygiene")
        self.assertEqual(self.check(), [])
        self.commit("docs/security.md", "# Security\n", "Hygiene")
        self.assertEqual([p.split(": ", 1)[1] for p in self.check()], ["docs/security.md"])

    def test_report_page_in_the_repo_check(self):
        self.commit("SECURITY.md", "# Security\n", "Hygiene")
        self.assertEqual(L.main(), 0)
        self.commit("docs/security.md", "# Security\n", "Hygiene")
        self.assertEqual(L.main(), 1)

    def test_report_page_in_the_ignore_rule(self):
        ignored = subprocess.run(["git", "check-ignore", "--no-index", "-q", "SECURITY.md"], cwd=ROOT).returncode
        self.assertEqual(ignored, 1, "SECURITY.md at the top is not ignored")
        for path in ("docs/security.md", "docs/SECURITY.md", "notes-security.md"):
            ignored = subprocess.run(["git", "check-ignore", "--no-index", "-q", path], cwd=ROOT).returncode
            self.assertEqual(ignored, 0, path)

    def test_clean_push_passes(self):
        self.commit("b.txt", "fine\n", "Hygiene")
        self.assertEqual(self.check(), [])


if __name__ == "__main__":
    unittest.main()
