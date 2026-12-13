"""The ten pre-trip items for tools/pretrip.py. Each item returns an Item: ok True, False or None, one line, details.

None means a part another agent still builds; pretrip prints it red with the reason, so nothing merges on a guess.
Repo items take a Branch: its name, the git ref, the worktree path and the run results item 1 made there.
Builds items take the snapshot from tools/pretrip_snapshot.py.
"""
import datetime
import os
import re
import subprocess
from dataclasses import dataclass, field

PROTECTED = re.compile(r"(^|/)(screenread|clipread|look_page|readmark|pcpop|gear|sekhemas|linkeys|ocrengine)\.py$"
                       r"|^tools/data_guard\.py$|^\.github/|(^|/)release\.yml$|^(docs/)?(TOS|PRIVACY|TERMS)\.md$")
PICTURE = re.compile(r"\.(png|jpe?g|webp|gif|bmp|dds|ico|svg)$", re.I)
PICTURE_OK = re.compile(r"^(tests/|docs/screenshots/)")
SECRET = re.compile(r"claude\.ai/code/session_|ghp_[A-Za-z0-9]{20}|github[_]pat_|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE"
                    r" KEY|xox[bp]-|(api[_-]?key|secret|token|password)\s*=\s*['\"][^'\"]{12,}", re.I)
DONE = re.compile(r"^\s*(done|merged|shipped|closed|superseded|answered|passed|fixed|dropped)\b", re.I)
STILL_OPEN = re.compile(r"owner to test|waiting|in progress|holding|not run|open\b", re.I)
PROXY = "[agent-proxy]"
TRIGGER_TESTS = ("test_check_input_triggers", "test_regex_key_held")
TRADE_TESTS = ("test_ggg_guidelines_341", "test_ratewatch", "test_launch_guards")
CHECK_FLAGS = ("--select", "F,E9", "--ignore", "F401,F841,F811,F402")


@dataclass
class Item:
    ok: object
    line: str
    details: list = field(default_factory=list)


@dataclass
class Branch:
    name: str
    ref: str
    path: str
    head: str = ""
    base: str = ""
    checks_failed: list = field(default_factory=list)
    ruff_ok: bool = True
    test_failed: list = field(default_factory=list)
    tests_ran: str = ""
    skipped: int = 0
    proxy_lines: list = field(default_factory=list)
    outputs: dict = field(default_factory=dict)
    net_log: str = ""
    flaky: list = field(default_factory=list)
    baseline: dict = field(default_factory=dict)     # {"tests": [...], "net": [...]} from the marker
    scratch: bool = False                            # a merge result in a scratch worktree, never in the marker

    def guarded(self):
        """True when the branch has A37-NT's no-network guard for the test run."""
        return (os.path.exists(os.path.join(self.path, "tools", "check_no_net_tests.py"))
                or os.path.exists(os.path.join(self.path, "tests", "nonet", "nonet.py")))

    def env(self, base):
        """The run's environment. Without the guard, tools/pretrip_net records each real connection to net_log."""
        if self.guarded() or not self.net_log:
            return base
        rec = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pretrip_net")
        return dict(base, PRETRIP_NET_LOG=self.net_log,
                    PYTHONPATH=os.pathsep.join(x for x in (rec, base.get("PYTHONPATH")) if x))

    def net_lines(self):
        try:
            with open(self.net_log, encoding="utf-8") as f:
                return sorted({ln.strip() for ln in f if ln.strip()})
        except OSError:
            return []


def color(red, yellow):
    """True green, None yellow, False red: only red blocks a merge."""
    return False if red else (None if yellow else True)


def hosts(lines):
    return sorted({ln.split(" | ", 1)[0].split(": ", 1)[-1].strip() for ln in lines})


def run(cmd, cwd, env=None, timeout=7200, stdin=None):
    """(exit code, stdout and stderr). A command that cannot start or runs past timeout counts as a failure."""
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, input=stdin)
        return p.returncode, p.stdout + p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, f"pretrip: {type(e).__name__} running {cmd[0]}"


def git(path, *args):
    """git's output, or "" when git fails."""
    rc, out = run(["git", *args], path)
    return out.strip() if rc == 0 else ""


def proxy_lines(text):
    return [ln.strip() for ln in text.splitlines() if PROXY in ln]


def known_failures(text):
    return set(re.findall(r"\btest_[a-z0-9_]+", text or ""))


def failed_modules(out):
    return re.findall(r"^FAIL: (test_[a-z0-9_]+) \(exit", out, re.M)


def run_tests(b, names, env, timeout):
    rc, out = run(["python3.12", "tests/run_each.py", *names], b.path, b.env(env), timeout)
    b.proxy_lines += proxy_lines(out)
    return rc, out


def item1(branches, known, mode):
    """A failure is red only when it is neither a Known failure nor in the branch's recorded baseline."""
    bad, yellow, details = [], [], []
    for b in branches:
        base = set(b.baseline.get("tests", []))
        reds = [f"check {c}" for c in b.checks_failed] + ([] if b.ruff_ok else ["ruff"])
        reds += [f"test {t}" for t in b.test_failed if t not in known and t not in base]
        if mode == "full" and b.skipped >= 43:
            reds.append(f"{b.skipped} skipped: Xvfb died")
        old = sorted(set(b.test_failed) & (known | base))
        yellow += [f"{b.name}: {t}" for t in sorted(set(b.test_failed) & base - known)]
        details.append(f"{b.name} {b.head[:7]}: checks {'pass' if not b.checks_failed else 'FAIL'}, ruff "
                       f"{'pass' if b.ruff_ok else 'FAIL'}, tests {b.tests_ran}"
                       + (f", known or baseline failures {', '.join(old)}" if old else "")
                       + (f", passed when rerun alone: {', '.join(b.flaky)}" if b.flaky else ""))
        bad += [f"{b.name}: {r}" for r in reds]
    what = "checks, ruff, " + ("full suite" if mode == "full" else "touched tests")
    line = f"{what} on {', '.join(b.name for b in branches)}"
    if bad:
        line += ": " + "; ".join(bad)
    elif yellow:
        line += ": baseline failures only, " + "; ".join(yellow)
    return Item(color(bad, yellow), line, details)


def item2(branches):
    """With A37-NT's guard, any real connection is red. Without it, only a host outside the branch's baseline is."""
    bad, yellow, details = [], [], []
    for b in branches:
        seen = hosts(b.net_lines() + b.proxy_lines)
        details += [f"{b.name}: {h}" for h in seen]
        if b.guarded():
            bad += [f"{b.name}: {h}" for h in seen]
            continue
        new = [h for h in seen if h not in set(b.baseline.get("net", []))]
        bad += [f"{b.name}: new host {h}" for h in new]
        yellow.append(f"{b.name}: no guard yet, {len(seen)} baseline hosts")
    line = "tests and checks reach no network"
    if bad:
        line += ": " + "; ".join(bad)
    elif yellow:
        line += ": A37-NT pending; " + "; ".join(yellow)
    return Item(color(bad, yellow), line, details)


def _named(branches, checks, tests, env, timeout):
    """(red, yellow) per branch: named checks from item 1 and named tests run here. A check or test the branch
    does not have yet is yellow, not red."""
    bad, yellow = [], []
    for b in branches:
        bad += [f"{b.name}: {c}" for c in checks if c in b.checks_failed]
        yellow += [f"{b.name}: no {c[:-3]} yet" for c in checks if not os.path.exists(os.path.join(b.path, "tools", c))]
        have = [t for t in tests if os.path.exists(os.path.join(b.path, "tests", t + ".py"))]
        yellow += [f"{b.name}: no {t} yet" for t in tests if t not in have]
        if have:
            rc, out = run_tests(b, have, env, timeout)
            bad += [f"{b.name}: {t}" for t in failed_modules(out)] or ([f"{b.name}: tests exit {rc}"] if rc else [])
    return bad, yellow


def _named_item(what, bad, yellow):
    return Item(color(bad, yellow), what + (": " + "; ".join(bad) if bad else ": " + "; ".join(yellow) if yellow else ""))


def item3(branches, env, timeout):
    return _named_item("input from one press only: check_input_triggers, check_tos, held-key test",
                       *_named(branches, ["check_input_triggers.py", "check_tos.py"], TRIGGER_TESTS, env, timeout))


def item4(branches, env, timeout):
    return _named_item("screen and clipboard read once per press: check_screenread",
                       *_named(branches, ["check_screenread.py"], (), env, timeout))


def item5(branches, env, timeout):
    bad, yellow = _named(branches, [], TRADE_TESTS, env, timeout)
    for b in branches:
        try:
            with open(os.path.join(b.path, "soe2", "config.py"), encoding="utf-8") as f:
                cfg = f.read()
        except OSError:
            cfg = ""
        if not re.search(r'^APP_UA\s*=.*\(contact: [^)]+@[^)]+\)', cfg, re.M):
            bad.append(f"{b.name}: APP_UA has no contact")
    return _named_item("trade site: 429 stops, 3 refusals a minute pause, User-Agent with contact", bad, yellow)


def added_lines(b):
    """{path: [added lines]} between the branch's base and head, binary files left out."""
    out, cur = {}, None
    for line in git(b.path, "diff", "--unified=0", "--no-color", b.base, b.head).splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else None
        elif cur and line.startswith("+") and not line.startswith("+++"):
            out.setdefault(cur, []).append(line[1:])
    return out


def changed_paths(b, flt="ACDMR"):
    if not b.base or b.base == b.head:
        return []
    return git(b.path, "diff", "--name-only", f"--diff-filter={flt}", b.base, b.head).splitlines()


OK_WORDS = re.compile(r"\b(owner ok|owner's ok|by owner ok|owner go|owner's go|ok'd|with the owner's)\b", re.I)
NOT_OK = re.compile(r"^\s*(leave|wait|no\b|keep|don't|skip)", re.I)


# CLAUDE.md code.md: release.yml is one of the 4 build lists, so a card about the build lists covers it
ALIASES = {"release.yml": ("release.yml", "build lists")}
SHA = re.compile(r"\b[0-9a-f]{7,40}\b")


def _file_words(path):
    base = os.path.basename(path)
    word = base.lower() if base.endswith((".yml", ".md")) else base.rsplit(".", 1)[0].lower()
    return ALIASES.get(word, (word,))


def _line_ok(line, words, sha):
    """A line names the file and the owner's OK; a line that names commits must name this one."""
    low = line.lower()
    if sha and sha[:7] in low:
        return bool(OK_WORDS.search(low))
    if SHA.search(low) and sha:
        return False
    return any(w in low for w in words) and bool(OK_WORDS.search(low))


def _card_ok(card, words):
    """The card names the file and its answer picks an option that does not say leave it, wait or no."""
    if not any(w in card.get("text", "").lower() for w in words) or not card.get("answer"):
        return False
    m = re.search(r"\b" + card["answer"] + r"[:,]\s*(.*)", card["text"].split("See:", 1)[-1])
    return not (m and NOT_OK.match(m.group(1)))


def ok_logged(path, open_md, snap=None, sha=""):
    """Where the owner's OK for a protected file is logged: OPEN.md, OWNER_OK.md, a DIGEST line or a decision card.
    The answer names the place, or "" when there is none."""
    words, snap = _file_words(path), snap or {}
    for src, text in (("OPEN.md", open_md), ("OWNER_OK.md", snap.get("owner_ok", ""))):
        if any(_line_ok(line, words, sha) for line in text.splitlines()):
            return src
    for line in snap.get("digest_tail", []):
        if _line_ok(line, words, sha):
            return "DIGEST: " + line[:40]
    newest_first = sorted(snap.get("decisions", {}).items(), key=lambda kv: -int(re.sub(r"\D", "", kv[0]) or 0))
    for name, cards in newest_first:
        for n, card in enumerate(cards, 1):
            if _card_ok(card, words):
                return f"{name[:-3]} #{n} {card['title'][:40]}, answer {card['answer']}"
    return ""


def protected_changes(b):
    """[(path, short sha)] for every commit since the base that touched a protected path."""
    if not b.base or b.base == b.head:
        return []
    out = []
    for block in git(b.path, "log", "--format=@%h", "--name-only", f"{b.base}..{b.head}").split("@")[1:]:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        out += [(p, lines[0]) for p in lines[1:] if PROTECTED.search(p)]
    return out


def item7(branches, open_md, snap=None):
    bad, details, seen = [], [], set()
    for b in branches:
        for p, sha in protected_changes(b):
            if (p, sha) in seen:
                continue
            seen.add((p, sha))
            where = ok_logged(p, open_md, snap, sha)
            (details.append(f"{sha} {p}: OK in {where}") if where else bad.append(f"{sha} {p}"))
    return Item(not bad, "protected files and .github: every change since the last pre-trip has the owner's OK logged"
                + (": no OK found for " + "; ".join(bad) if bad else ""), details)


def _when(line):
    m = re.match(r"\s*(?:- )?(\d{4}-\d{2}-\d{2})", line) or re.match(r"\s*(\d{1,2} \w{3})", line)
    return m.group(1) if m else ""


def item8(snap, now, ggg_report=None):
    lines = [ln for ln in snap.get("digest_tail", []) if "GGG pages" in ln]
    if ggg_report and os.path.exists(ggg_report):
        with open(ggg_report, encoding="utf-8", errors="replace") as f:
            text = f.read()
        failed = re.findall(r"^.*\bFAILED\b.*$", text, re.M)
        changed = re.findall(r"^.*\b(CHANGED|NEW|GONE)\b.*$", text, re.M)
        ok = not failed and (not changed or bool(snap.get("policy_changes")))
        return Item(ok, f"GGG page check {os.path.basename(os.path.dirname(ggg_report))}: "
                    + ("FAILED pages" if failed else "changed, reported" if changed else "unchanged"), failed[:5])
    if not lines:
        return Item(None, "daily GGG page check: not run yet; first run "
                           "11:17 UTC, writes a DIGEST line and private\\ggg_pages\\<date>\\REPORT.md")
    last = lines[-1].strip()
    day = _when(last)
    fresh = day in (now.strftime("%Y-%m-%d"), (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d"))
    if "could not be fetched" in last or "FAILED" in last:
        return Item(False, f"daily GGG page check failed: {last}")
    if "CHANGED" in last:
        return Item(bool(snap.get("policy_changes")) and fresh,
                    f"daily GGG page check: changed, reported in {', '.join(snap.get('policy_changes', [])) or 'nothing'}",
                    [last])
    return Item(fresh, f"daily GGG page check: {'unchanged' if 'unchanged' in last else last}"
                + ("" if fresh else f"; last run {day or 'unknown'}, older than a day"), [last])


def item9(snap):
    bad = []
    if not snap.get("claude_md") or snap.get("claude_md") != snap.get("ref", {}).get("CLAUDE.md"):
        bad.append("CLAUDE.md")
    rules, ref = snap.get("rules", {}), snap.get("ref", {}).get("rules", {})
    bad += [f"rules/{n}" for n in sorted(set(rules) | set(ref)) if rules.get(n) != ref.get(n)]
    return Item(not bad, "relay\\advisor\\ref matches CLAUDE.md and rules\\"
                + (": differs for " + ", ".join(bad) + "; refresh ref" if bad else f", {len(rules) + 1} files"))


def open_done_rows(open_md):
    """OPEN.md rows whose status cell says done, merged or the like and nothing still open."""
    rows = []
    for line in open_md.splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) < 3 or cells[0] in ("id", "") or set(line.strip()) <= set("|-: "):
            continue
        status = cells[3] if len(cells) >= 6 else " ".join(cells[1:])
        if DONE.search(status) and not STILL_OPEN.search(status):
            rows.append(cells[0])
    return rows


def rules_read_misses(snap, since):
    return sorted(n for n, r in snap.get("reports", {}).items()
                  if r.get("mtime", "") > since and not r.get("first", "").lower().startswith("rules read"))


def roadmap_line_misses(snap, since):
    """CLAUDE.md: every report ends with one line, Roadmap: <what changed> or Roadmap: no change."""
    return sorted(n for n, r in snap.get("reports", {}).items()
                  if r.get("mtime", "") > since and "last" in r and not re.match(r"[-*\s]*roadmap:", r["last"].lower()))


def item10(snap, since, counts):
    """counts: (ok, line) from A38's tools/check_roadmap_counts.py, or None while A38 is pending."""
    bad, details = [], []
    done = open_done_rows(snap.get("open_md", ""))
    if done:
        bad.append("OPEN.md done rows: " + ", ".join(done))
    misses = rules_read_misses(snap, since)
    if misses:
        bad.append("reports without Rules read: " + ", ".join(misses))
    ends = roadmap_line_misses(snap, since)
    if ends:
        bad.append("reports not ending with a Roadmap line: " + ", ".join(ends))
    if counts is None:
        bad.append("Roadmap counts: A38 pending")
    else:
        details.append(counts[1])
        if not counts[0]:
            bad.append("Roadmap counts differ")
    ok = None if bad == ["Roadmap counts: A38 pending"] else not bad
    n = len([r for r in snap.get("reports", {}).values() if r.get("mtime", "") > since])
    details.append(f"{n} reports since {since}")
    return Item(ok, "OPEN has no done rows, Roadmap counts match, reports start with Rules read and end with Roadmap"
                + (": " + "; ".join(bad) if bad else ""), details)


def newest_commit(branches):
    """(ISO UTC time, branch name) of the newest commit on any branch."""
    best = ("", "")
    for b in branches:
        t = git(b.path, "log", "-1", "--format=%ct", b.head)
        if t.isdigit():
            iso = datetime.datetime.fromtimestamp(int(t), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            best = max(best, (iso, b.name))
    return best


def item11(snap, branches):
    """A40 1: a bundle of every branch on the PC, newer than the newest commit."""
    bundle = snap.get("bundle")
    when, name = newest_commit(branches)
    if not bundle:
        return Item(False, "no bundle in Builds\\_backup\\bundles: work lives only in the cloud workspace")
    ok = bundle["mtime"] >= when
    return Item(ok, f"newest bundle {bundle['name']} {bundle['mtime']}"
                + (f" is newer than the newest commit, {name} {when}" if ok else f" is older than {name} {when}"))


def item12(branches, repo):
    """A40 3: every next-346 commit is in next-350; git cherry matches cherry-picks by their change."""
    have = {b.name: b.head for b in branches}
    for name in ("next-346", "next-350"):
        have.setdefault(name, git(repo, "rev-parse", "--verify", "--quiet", name))
    if not have["next-346"] or not have["next-350"]:
        return Item(False, "no lost fixes: next-346 or next-350 not found")
    out = git(repo, "cherry", "-v", have["next-350"], have["next-346"])
    plus = [ln[2:] for ln in out.splitlines() if ln.startswith("+ ")]
    return Item(not plus, "every next-346 commit is in next-350"
                + (f": {len(plus)} missing" if plus else ""), plus[:20])


# PC scheduled tasks that must write a started line to relay/inbox: name, words that find it, and when it runs.
# daily: the UTC time in December, Eastern standard time, and the first day it runs; once: the ISO time.
EXPECTED = (("daily GGG policy check", "ggg", ("daily", "11:17", "2026-12-10")),
            ("1.0 cut rule", "cut rule", ("once", "2026-12-10T19:02:00Z")),
            ("1.0 launch-day check", "launch", ("once", "2026-12-11T21:13:00Z")))


def due_since(when, now):
    """The last time the task should have started, or None when it has not been due yet."""
    kind, at = when[0], when[1]
    if kind == "once":
        t = datetime.datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        return t if t <= now else None
    hh, mm = map(int, at.split(":"))
    t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    t = t if t <= now else t - datetime.timedelta(days=1)
    return t if len(when) < 3 or t.strftime("%Y-%m-%d") >= when[2] else None


def item13(snap, now, grace_min=30):
    """d69 3 B: the lead checks each PC task's run record after its due time and writes it in DIGEST.
    No inbox lines, so this item only reminds; it never blocks."""
    return Item(None, "scheduled tasks on the PC ran: the lead checks each run record with list_triggers")