"""Save logs: one text file of the app's logs for a bug report. Character and account names and every chat line,
whispers included, are taken out before the file is written."""
import os
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2.core import logbundle as LB  # noqa: E402  the test home is set first

PRE = "2026/12/14 10:00:00 1234 abc [INFO Client 21412] "
NAMES = {"ExampleWitch": "<character>", "Mercy_Two": "<character>"}


def clean(text):
    return LB.clean(text, names=NAMES)


class Clean(unittest.TestCase):
    def test_whispers_lose_name_and_text(self):
        for line in (PRE + "@From SomeBuyer: hi, I would like to buy your Gold Ring for 5 divine",
                     PRE + "@From <GUILD> SomeBuyer: wtb",
                     PRE + "@To SomeSeller: ty"):
            out = clean(line)
            self.assertNotIn("SomeBuyer", out)
            self.assertNotIn("SomeSeller", out)
            self.assertNotIn("GUILD", out)
            self.assertNotIn("divine", out)
            self.assertNotIn("wtb", out)
            self.assertIn(LB.WHISPER, out)

    def test_chat_channels_lose_name_and_text(self):
        for mark in ("#", "$", "%", "&", ""):
            out = clean(PRE + f"{mark}Talker: meet me in hideout")
            self.assertNotIn("Talker", out)
            self.assertNotIn("hideout", out)
            self.assertIn(LB.CHAT, out)
            self.assertTrue(out.startswith("2026/12/14 10:00:00"), "the time stays")

    def test_other_players_in_game_lines(self):
        out = clean(PRE + ": Stranger has joined the area.\n" + PRE + ": Stranger has left the area.\n"
                    + PRE + ": Stranger has been slain.\n" + PRE + ": Stranger (Invoker) is now level 24")
        self.assertNotIn("Stranger", out)
        self.assertIn("<player> has joined the area.", out)
        self.assertIn("<player> (Invoker) is now level 24", out, "class and level stay: they find bugs")

    def test_known_characters_and_accounts(self):
        out = clean("tracker: character ExampleWitch, last seen mercy_two\naccount Someone#1234 opened")
        self.assertNotIn("ExampleWitch", out)
        self.assertNotIn("mercy_two", out.lower())
        self.assertNotIn("Someone#1234", out)
        self.assertIn("<character>", out)
        self.assertIn("<account>", out)

    def test_your_user_name_in_paths(self):
        out = clean(r"opened C:\Users\SomePerson\AppData\Roaming\StashOfExile2\app_log.txt")
        self.assertNotIn("SomePerson", out)

    def test_app_lines_stay(self):
        line = "2026-12-14 10:00:00  read 12 reward lines, 3 priced, tags up in 0.8 s"
        self.assertEqual(clean(line), line)
        self.assertEqual(clean(""), "")


class Build(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="soe2-logs-")
        os.makedirs(os.path.join(self.d, "remnant"))
        with open(os.path.join(self.d, "app_log.txt"), "w", encoding="utf-8") as f:
            f.write("2026-12-14 10:00:00 [error] read failed\n" + PRE + "@From SomeBuyer: secret\n")
        with open(os.path.join(self.d, "remnant", "remnant_log.txt"), "w", encoding="utf-8") as f:
            f.write("2026-12-14 10:00:01  book seen\n")

    def test_one_file_with_each_log_cleaned(self):
        text, used = LB.build(self.d, names=NAMES, version="3.4.9", now="2026-12-14 10:05")
        self.assertEqual(used, ["app_log.txt", "remnant/remnant_log.txt"], "only logs that exist, in list order")
        self.assertIn("===== app_log.txt =====", text)
        self.assertIn("===== remnant/remnant_log.txt =====", text)
        self.assertIn("read failed", text)
        self.assertIn("book seen", text)
        self.assertNotIn("SomeBuyer", text)
        self.assertNotIn("secret", text)
        self.assertTrue(text.startswith(LB.head("3.4.9", "2026-12-14 10:05")))

    def test_long_log_keeps_its_end_from_a_line_start(self):
        with open(os.path.join(self.d, "app_log.txt"), "w", encoding="utf-8") as f:
            f.write("".join(f"line {i:06d}\n" for i in range(60000)))
        text, _used = LB.build(self.d, names={}, version="v", now="t", per_log=1000)
        part = text.split("===== app_log.txt =====\n", 1)[1].split("\n=====", 1)[0]
        self.assertIn("line 059999", part)
        self.assertNotIn("line 000000", part)
        first = part.splitlines()[0]
        self.assertTrue(first == LB.CUT or first.startswith("line "), first)

    def test_no_logs(self):
        text, used = LB.build(tempfile.mkdtemp(), names={}, version="v", now="t")
        self.assertEqual(used, [])
        self.assertIn(LB.NONE, text)

    def test_file_name(self):
        self.assertEqual(LB.file_name("2026-12-14 10:05"), "StashOfExile2 logs 2026-12-14.txt")

    def test_every_listed_log_is_written_somewhere(self):
        """A log the app writes but this list misses would never reach a bug report."""
        import subprocess
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        found = subprocess.run(["git", "grep", "-hoE", r"\"[a-z_]+_(log|report)\.txt\"", "--", "soe2"], cwd=root,
                               capture_output=True, text=True).stdout.split()
        names = {n.strip('"') for n in found} - set(LB.NOT_LOGS)
        listed = {os.path.basename(p) for p in LB.LOGS}
        self.assertEqual(sorted(names - listed), [], "add these to LOGS or NOT_LOGS")


if __name__ == "__main__":
    unittest.main()
