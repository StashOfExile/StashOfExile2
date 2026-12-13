"""tools/pretrip.py, its items and the checklist wording gate: the parts that need no git run, no window, no network.

    python3.12 -m unittest tests.test_pretrip"""
import datetime
import json
import os
import sys
import tempfile
import unittest

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")
sys.path.insert(0, TOOLS)
import pretrip           # noqa: E402  tools/ is not a package
import pretrip_items as I  # noqa: E402  same reason
import pretrip_snapshot as S  # noqa: E402  same reason
import pretrip_words as W  # noqa: E402  same reason

NOW = datetime.datetime(2026, 12, 10, 12, 0, tzinfo=datetime.timezone.utc)


class WordsGate(unittest.TestCase):
    def test_one_action_and_what_you_see_passes(self):
        self.assertEqual(W.check_step("The Forge › Craft Cost Tracker: click Clear.", "The list is empty."), [])

    def test_press_then_press_again_is_one_action(self):
        self.assertEqual(W.check_step("With the game in front, press Ctrl+Shift+Space, then press it again.",
                                      "The app comes in front, then goes away."), [])

    def test_a_button_named_like_a_verb_is_no_action(self):
        self.assertEqual(W.check_step("Click Breach Tablets, then press Search.", "A price shows."), [])

    def test_many_actions_fail(self):
        bad = W.check_step("Open Mod Lab and rate one mod. Open The Forge. Open Boss Ledger.", "It works.")
        self.assertTrue(any(b.startswith("more than one action") for b in bad))

    def test_missing_see_fails(self):
        self.assertIn("no See part: what you should see", W.check_step("Click Clear.", ""))

    def test_never_ask_for_linux_drafts_or_a_fresh_league(self):
        for do, word in (("On Linux, click the Overlay.", "Linux"), ("Open a draft.", "drafts"),
                         ("Open Boss Ledger on a fresh league.", "a fresh league"),
                         ("Unplug the network cable.", "unplugging")):
            self.assertIn(f"never ask the owner for {word}", W.check_step(do, "It shows."), do)

    def test_jargon_filler_and_banned_words(self):
        bad = W.check_step("Simply click the cache button on the bar.", "The JSON shows.")
        self.assertIn("jargon: cache", bad)
        self.assertIn("jargon: json", bad)
        self.assertIn("filler: simply", bad)
        self.assertIn("banned word: on the bar", bad)

    def test_check_words_list_is_the_one_home(self):
        import re
        old = W.WORD_RULES
        W.WORD_RULES = [re.compile(r"\bzzqq\b")]
        try:
            self.assertIn("banned word: zzqq", W.check_step("Click zzqq.", "It shows."))
        finally:
            W.WORD_RULES = old

    def test_both_log_formats_parse(self):
        text = ("# r1\n\n## 1. A\nDo: Click A.\n\nSee: A opens.\n\n## 2. B\n- Do: Click B.\n- See: B opens.\n- id: b\n")
        self.assertEqual(W.steps(text), [("1", "A", "Click A.", "A opens."), ("2", "B", "Click B.", "B opens.")])
        self.assertEqual(W.check_text(text), [])


class BuildsItems(unittest.TestCase):
    def test_open_done_rows(self):
        md = ("id | what | asked when | status | deadline | owner\n"
              "a | x | 8 Dec | done | none | main\n"
              "b | y | 8 Dec | waiting on you | none | you\n"
              "c | z | 9 Dec | done, owner to test | none | main\n"
              "d | w | 9 Dec | merged on next-350 | none | main\n")
        self.assertEqual(I.open_done_rows(md), ["a", "d"])

    def test_ref_hashes_must_match(self):
        snap = {"claude_md": "1", "rules": {"ui.md": "2"}, "ref": {"CLAUDE.md": "1", "rules": {"ui.md": "2"}}}
        self.assertTrue(I.item9(snap).ok)
        snap["ref"]["rules"]["ui.md"] = "old"
        self.assertFalse(I.item9(snap).ok)
        self.assertIn("rules/ui.md", I.item9(snap).line)

    def test_reports_since_the_last_pretrip_start_with_rules_read(self):
        snap = {"reports": {"R39.md": {"mtime": "2026-12-10T13:00:00Z", "first": "Rules read: CLAUDE.md"},
                            "R40.md": {"mtime": "2026-12-10T13:00:00Z", "first": "# R40"},
                            "R30.md": {"mtime": "2026-12-09T01:00:00Z", "first": "# R30"}}}
        self.assertEqual(I.rules_read_misses(snap, "2026-12-10T07:10:00Z"), ["R40.md"])

    def test_reports_end_with_a_roadmap_line(self):
        snap = {"reports": {"R39.md": {"mtime": "2026-12-10T13:00:00Z", "first": "Rules read: x", "last": "Roadmap: no change"},
                            "R40.md": {"mtime": "2026-12-10T13:00:00Z", "first": "Rules read: x", "last": "Done."}}}
        self.assertEqual(I.roadmap_line_misses(snap, "2026-12-10T07:10:00Z"), ["R40.md"])

    def test_item10_is_pending_only_for_a38(self):
        snap = {"open_md": "", "reports": {}}
        self.assertIsNone(I.item10(snap, "2026-12-10", None).ok)
        self.assertTrue(I.item10(snap, "2026-12-10", (True, "counts match")).ok)
        snap["open_md"] = "a | x | 8 Dec | done | none | main\n"
        self.assertFalse(I.item10(snap, "2026-12-10", None).ok)

    def test_ggg_check_from_digest(self):
        self.assertFalse(I.item8({"digest_tail": ["9 Dec: nothing"]}, NOW).ok)
        self.assertTrue(I.item8({"digest_tail": ["2026-12-10: GGG pages unchanged."]}, NOW).ok)
        self.assertFalse(I.item8({"digest_tail": ["2026-12-07: GGG pages unchanged."]}, NOW).ok)
        self.assertFalse(I.item8({"digest_tail": ["2026-12-10: GGG pages unchanged. index could not be fetched"]},
                                 NOW).ok)
        changed = {"digest_tail": ["2026-12-10: GGG pages CHANGED: index. See POLICY_CHANGE_2026-12-10.md."]}
        self.assertFalse(I.item8(changed, NOW).ok)
        changed["policy_changes"] = ["POLICY_CHANGE_2026-12-10.md"]
        self.assertTrue(I.item8(changed, NOW).ok)

    def test_known_failures_from_the_handover(self):
        text = "test_leaderboard_top10, test_linux, test_suggest_feature fail only in the cloud test setup."
        self.assertEqual(I.known_failures(text), {"test_leaderboard_top10", "test_linux", "test_suggest_feature"})

    def test_protected_paths(self):
        for p in ("soe2/pcpop.py", "soe2/screenread.py", "tools/data_guard.py", ".github/workflows/release.yml",
                  "TOS.md", "docs/PRIVACY.md"):
            self.assertTrue(I.PROTECTED.search(p), p)
        for p in ("soe2/pages/gear_page.py", "tools/pretrip.py", "tests/test_gear.py"):
            self.assertFalse(I.PROTECTED.search(p), p)

    def test_owner_ok_must_name_the_file(self):
        md = "pcpop | search guard in pcpop.py, owner OK 10 Dec | done | main\n"
        self.assertEqual(I.ok_logged("soe2/pcpop.py", md), "OPEN.md")
        self.assertEqual(I.ok_logged("soe2/gear.py", md), "")

    def test_owner_ok_from_a_decision_card_or_digest(self):
        card = {"title": "Price card dropdowns", "answer": "A",
                "text": "Price card dropdowns\n- Do: The fix is inside pcpop.py.\n- See: A: OK, change pcpop.py. B: leave it."}
        snap = {"decisions": {"d64.md": [card]}}
        self.assertTrue(I.ok_logged("soe2/pcpop.py", "", snap).startswith("d64 #1"))
        card["answer"] = "B"
        self.assertEqual(I.ok_logged("soe2/pcpop.py", "", snap), "")
        snap = {"digest_tail": ["9 Dec: release.yml Atlas Trees line 68ce964 by owner OK"]}
        self.assertTrue(I.ok_logged(".github/workflows/release.yml", "", snap, "68ce964").startswith("DIGEST"))

    def test_a_digest_line_about_another_commit_is_no_ok(self):
        snap = {"digest_tail": ["9 Dec: release.yml Atlas Trees line 68ce964 by owner OK"],
                "decisions": {"d63.md": [{"title": "Unique map tips in the built app", "answer": "A",
                                          "text": "x\n- Do: not in the 4 build lists.\n- See: A: add it now. B: wait."}]}}
        self.assertTrue(I.ok_logged(".github/workflows/release.yml", "", snap, "68ce964").startswith("DIGEST"))
        self.assertTrue(I.ok_logged(".github/workflows/release.yml", "", snap, "fb62f86").startswith("d63 #1"))

    def test_secret_like_lines(self):
        self.assertTrue(I.SECRET.search("see https://claude.ai/code/" + "session_01ABC"))
        self.assertTrue(I.SECRET.search('API_KEY = ' + '"abcdefghijklmnop"'))
        self.assertFalse(I.SECRET.search("token = read_token()"))


class RepoItems(unittest.TestCase):
    def branch(self, **kw):
        b = I.Branch("next-350", "next-350", "/nowhere", head="abc1234")
        for k, v in kw.items():
            setattr(b, k, v)
        return b

    def test_known_failures_stay_green_others_go_red(self):
        known = {"test_linux"}
        self.assertTrue(I.item1([self.branch(test_failed=["test_linux"])], known, "full").ok)
        it = I.item1([self.branch(test_failed=["test_linux", "test_x"])], known, "full")
        self.assertFalse(it.ok)
        self.assertIn("test test_x", it.line)

    def test_a_failing_check_is_never_a_known_failure(self):
        self.assertFalse(I.item1([self.branch(checks_failed=["check_tos.py"])], {"check_tos.py"}, "quick").ok)

    def test_baseline_failures_are_yellow_new_ones_red(self):
        b = self.branch(test_failed=["test_pcpop_typing"], baseline={"tests": ["test_pcpop_typing"]})
        self.assertIsNone(I.item1([b], set(), "full").ok)
        b.test_failed.append("test_new")
        self.assertFalse(I.item1([b], set(), "full").ok)

    def test_a_check_the_branch_does_not_have_yet_is_yellow(self):
        it = I.item3([self.branch()], {}, 10)
        self.assertIsNone(it.ok)
        self.assertIn("no check_input_triggers yet", it.line)

    def test_xvfb_died(self):
        self.assertFalse(I.item1([self.branch(skipped=43)], set(), "full").ok)

    def test_network_guard_pending_and_proxy_lines(self):
        self.assertFalse(I.item2([self.branch(net_log="/nowhere/net.txt")]).ok is False)
        self.assertIn("A37-NT pending", I.item2([self.branch()]).line)
        self.assertEqual(I.proxy_lines("x\n[agent-proxy] CONNECT refused\n"), ["[agent-proxy] CONNECT refused"])


class Flow(unittest.TestCase):
    def test_snapshot_reads_only_what_pretrip_needs(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "claude", "rules"))
        os.makedirs(os.path.join(d, "relay", "advisor", "ref", "rules"))
        os.makedirs(os.path.join(d, S.FROM_MAIN))
        for rel, text in (("CLAUDE.md", "rules"), ("claude/rules/ui.md", "ui"), ("relay/advisor/ref/CLAUDE.md", "rules"),
                          ("relay/advisor/ref/rules/ui.md", "ui"), ("relay/OPEN.md", "id | what\n"),
                          ("HANDOVER_NOW.md", "## Known failures\ntest_linux fails.\n\n## Gotchas\nx\n"),
                          (S.FROM_MAIN + "/R39.md", "\nRules read: CLAUDE.md\n"),
                          (S.FROM_MAIN + "/DIGEST.md", "2026-12-10: GGG pages unchanged.\n")):
            with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
                f.write(text)
        snap = S.snapshot(d)
        self.assertTrue(I.item9(snap).ok)
        self.assertEqual(snap["known_failures"], "test_linux fails.")
        self.assertEqual(snap["reports"]["R39.md"]["first"], "Rules read: CLAUDE.md")
        self.assertNotIn("DIGEST.md", snap["reports"])
        json.dumps(snap)

    def test_marker_keeps_old_heads_when_item_6_or_7_is_red(self):
        b = I.Branch("next-350", "next-350", "/x", head="new")
        items = [I.Item(True, "")] * 10
        self.assertEqual(pretrip.new_marker(None, NOW, [b], items, "full")["branches"]["next-350"]["head"], "new")
        items = list(items)
        items[6] = I.Item(False, "")
        old = {"branches": {"next-350": {"head": "old"}}}
        self.assertEqual(pretrip.new_marker(old, NOW, [b], items, "full")["branches"]["next-350"]["head"], "old")

    def test_report_says_red_for_pending(self):
        b = I.Branch("main", "origin/main", "/x", head="abc1234")
        items = [I.Item(True, "fine")] * 9 + [I.Item(None, "A38 pending"), I.Item(False, "main: broke")]
        text, reds = pretrip.render(NOW, "quick", [b], items, [])
        self.assertIn("10. YELLOW A38 pending", text)
        self.assertIn("11. RED main: broke", text)
        self.assertEqual(reds, [11])

    def test_merge_gate_per_branch(self):
        bs = [I.Branch(n, n, "/x") for n in ("main", "next-346", "next-350")]
        items = [I.Item(True, "")] * 13
        items = list(items)
        items[2] = I.Item(False, "input: main: test_regex_key_held missing")
        items[7] = I.Item(False, "daily GGG page check: none yet")
        self.assertEqual(pretrip.gates(bs, items), {"main": [3, 8], "next-346": [8], "next-350": [8]})

    def test_branch_worktrees_sit_beside_the_repo(self):
        bs = pretrip.parse_branches(pretrip.DEFAULT_BRANCHES, "/home/claude")
        self.assertEqual([(b.name, b.ref, b.path) for b in bs],
                         [("main", "origin/main", "/home/claude/pretrip-wt-main"),
                          ("next-346", "next-346", "/home/claude/pretrip-wt-346"),
                          ("next-350", "next-350", "/home/claude/pretrip-wt-350")])

    def test_snapshot_command_runs_the_snapshot_script(self):
        cmd = pretrip.snapshot_cmd()
        self.assertTrue(cmd.startswith("python3 - "))
        self.assertIn("def snapshot(builds)", cmd)
        self.assertTrue(cmd.rstrip().endswith("PRETRIP_EOF"))


class A40Items(unittest.TestCase):
    def test_scheduled_tasks_only_remind(self):
        """d69 3 B: the lead reads each PC task's run record; item 13 never blocks."""
        for snap in ({}, {"inbox": ""}, {"inbox": "2026-12-10 11:17 started daily GGG policy check\n"}):
            it = I.item13(snap, NOW)
            self.assertIsNone(it.ok)
            self.assertIn("list_triggers", it.line)

    def test_no_bundle_is_red(self):
        self.assertFalse(I.item11({}, []).ok)

    def test_cherry_needs_both_branches(self):
        self.assertFalse(I.item12([I.Branch("main", "origin/main", "/x")], "/x").ok)


class MergeAndScan(unittest.TestCase):
    def test_merge_passes_when_nothing_turns_red(self):
        import pretrip_merge as PM
        g, y, r = I.Item(True, ""), I.Item(None, ""), I.Item(False, "")
        self.assertEqual(PM.compare([r, y, g], [g, g, y]), [])
        self.assertEqual(PM.compare([r, y, g], [r, r, g]), [2])

    def test_lost_fixes_wait_for_the_next_346_into_next_350_merge(self):
        import pretrip_merge as PM
        g, r = I.Item(True, ""), I.Item(False, "")
        before, after = [g] * 12, [g] * 11 + [r]
        self.assertEqual(PM.compare(before, after, "next-346"), [])
        self.assertEqual(PM.compare(before, after, "next-350"), [12])

    def test_banned_names_only_in_the_allow_lists_and_their_tests(self):
        import pretrip_scan as SC
        for p in ("soe2/core/linkallow.py", "board/src/linkallow.js", "tests/test_links_d64.py",
                  "board/test/links.test.mjs"):
            self.assertTrue(SC.NAME_OK.match(p), p)
        for p in ("README.md", "soe2/pages/strat_page.py", "board/src/index.js"):
            self.assertFalse(SC.NAME_OK.match(p), p)

    def test_named_reports_line_numbers_only(self):
        import pretrip_scan as SC
        self.assertEqual(SC.named("A Zqx link", ["nothing", "zqx"]), [2])


class NetRecorder(unittest.TestCase):
    def test_a_proxy_connect_line_is_recorded_without_any_network(self):
        import subprocess
        log = os.path.join(tempfile.mkdtemp(), "net.txt")
        b = I.Branch("x", "x", "/nowhere", net_log=log)
        env = b.env(dict(os.environ))
        code = ("import socket\na, b = socket.socketpair()\na.sendall(b'CONNECT poe.ninja:443 HTTP/1.1\\r\\n')\n"
                "a.send(b'plain')\nsocket.getaddrinfo('localhost', 80)\n")
        subprocess.run([sys.executable, "-c", code], env=env, check=True, timeout=60)
        self.assertEqual(b.net_lines(), ["poe.ninja:443 | proxy CONNECT | -c"])
        self.assertIn("new host poe.ninja:443", I.item2([b]).line)
        b.baseline = {"net": ["poe.ninja:443"]}
        self.assertIsNone(I.item2([b]).ok)

    def test_a_guarded_branch_keeps_its_own_guard(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "tests", "nonet"))
        open(os.path.join(d, "tests", "nonet", "nonet.py"), "w").close()
        b = I.Branch("x", "x", d, net_log=os.path.join(d, "net.txt"))
        self.assertNotIn("PRETRIP_NET_LOG", b.env({}))
        self.assertTrue(I.item2([b]).ok)


if __name__ == "__main__":
    unittest.main()
