"""Pre-trip inspection: fourteen items, one line each, green or red. Any red: no merge, no release, until fixed or the
owner decides. Run it at every main session start, before every merge into next-346, next-350 or main, and before any
release.

    python3.12 tools/pretrip.py --quick --snapshot SNAP.json --out OUT.md
    python3.12 tools/pretrip.py --full --builds DESKTOP_BUILDS_DIR

--quick runs every tools/check_*.py, ruff and the tests a branch touched since the last pre-trip; --full runs the whole
suite. Each branch is checked in its own detached worktree beside the repo, pretrip-wt-<name>, made or moved with
git checkout --detach, so no one's work in progress is touched.

The Builds folder with CLAUDE.md, relay and HANDOVER_NOW.md is on the owner's PC. Where it is reachable, pass --builds.
From the cloud, three steps:
  1. python3.12 tools/pretrip.py --snapshot-cmd   prints a shell command; run it on the PC, device_bash, to write
     relay/advisor/from_main/PRETRIP_snapshot.json
  2. stage that file into the cloud and pass it with --snapshot
  3. --out and --marker-out under /mnt/user-data/outputs, then commit both files to relay/advisor/from_main
The marker, PRETRIP_last.json, holds each branch's head at the last pre-trip with items 6 and 7 green: items 6 and 7
look at what changed since then, item 10 at reports written since the last run.
Items 1 to 10 are A39 f; 11 to 13 are A40 1, 3 and 6: a fresh bundle on the PC, no next-346 fix missing from next-350,
and every PC scheduled task that was due wrote its started line. Item 14 is A58: no new bandit finding in the changed
Python files and no known hole in requirements-build.txt, see tools/pretrip_deps.py; install the pins in
tools/requirements-pretrip.txt first.
"""
import argparse
import datetime
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import pretrip_items as I      # noqa: E402  tools/ is not a package; the helper sits beside this file
import pretrip_merge as PM      # noqa: E402  same reason
import pretrip_scan as SC       # noqa: E402  same reason
import pretrip_deps as SE   # noqa: E402  same reason
import pretrip_snapshot as S   # noqa: E402  same reason

DEFAULT_BRANCHES = "main=origin/main,next-346,next-350"
RULE_START = "2026-12-10T07:10:00Z"     # A39 a: agent reports start with Rules read from this time on
CHECK_TIMEOUT, SUITE_TIMEOUT = 900, 3 * 3600


def parse_branches(spec, wt_root):
    out = []
    for part in [p.strip() for p in spec.split(",") if p.strip()]:
        name, _, ref = part.partition("=")
        short = name.replace("next-", "")
        out.append(I.Branch(name, ref or name, os.path.join(wt_root, f"pretrip-wt-{short}")))
    return out


def prepare(b, repo):
    """Make or move the branch's own detached worktree to the ref; never touches any other worktree."""
    if not os.path.isdir(b.path):
        rc, out = I.run(["git", "worktree", "add", "--detach", b.path, b.ref], repo, timeout=600)
    else:
        rc, out = I.run(["git", "checkout", "--detach", "--quiet", b.ref], b.path, timeout=600)
    b.head = I.git(b.path, "rev-parse", "HEAD") if os.path.isdir(b.path) else ""
    want = I.git(repo, "rev-parse", b.ref)
    return "" if rc == 0 and b.head == want else f"{b.name}: worktree not at {b.ref}: {out.strip()[:200]}"


def set_base(b, marker, repo):
    last = (marker or {}).get("branches", {}).get(b.name, {}).get("head", "")
    if last and I.run(["git", "merge-base", "--is-ancestor", last, b.head], b.path)[0] == 0:
        b.base = last
    else:
        b.base = I.git(repo, "merge-base", "origin/main", b.head) or b.head


def touched_tests(b):
    names = {os.path.basename(p)[:-3] for p in I.changed_paths(b, "AMR")
             if p.startswith("tests/test_") and p.endswith(".py")}
    return sorted(n for n in names if os.path.exists(os.path.join(b.path, "tests", n + ".py")))


def item1_run(b, mode, env):
    """Checks, ruff and tests on one branch; results go on the Branch for items 1 to 5."""
    checks = sorted(f for f in os.listdir(os.path.join(b.path, "tools")) if f.startswith("check_") and f.endswith(".py"))
    for c in checks:
        rc, out = I.run(["python3.12", os.path.join("tools", c)], b.path, b.env(env), CHECK_TIMEOUT)
        b.proxy_lines += I.proxy_lines(out)
        if rc:
            b.checks_failed.append(c)
            b.outputs[c] = out[-2000:]
    rc, out = I.run(["ruff", "check", *I.CHECK_FLAGS, "."], b.path, env, CHECK_TIMEOUT)
    b.ruff_ok = rc == 0
    names = [] if mode == "full" else touched_tests(b)
    if mode != "full" and not names:
        b.tests_ran = "none touched"
        return
    rc, out = I.run_tests(b, names, env, SUITE_TIMEOUT)
    b.test_failed = I.failed_modules(out) or ([f"exit {rc}"] if rc else [])
    ran, s = re.findall(r"^Ran (\d+) tests?", out, re.M), re.findall(r"^OK \(skipped=(\d+)\)|skipped=(\d+)\)$", out, re.M)
    b.skipped = int(next((x for x in s[-1] if x), 0)) if s else 0
    rerun_alone(b, env)
    b.tests_ran = (f"{ran[-1] if ran else '?'} ran" + (f" in {len(names)} touched modules" if names else "")
                   + f", {len(b.test_failed)} modules failed")
    b.outputs["suite"] = out[-4000:]


def rerun_alone(b, env):
    """checks.md: rerun once. A module that passes alone stays a failure but says so: flaky under load."""
    for name in list(b.test_failed):
        if not name.startswith("test_"):
            continue
        rc, _ = I.run_tests(b, [name], env, CHECK_TIMEOUT)
        if rc == 0:
            b.flaky.append(name)


def roadmap_counts(branches, env, items_file):
    for b in branches:
        tool = os.path.join(b.path, "tools", "check_roadmap_counts.py")
        if os.path.exists(tool):
            rc, out = I.run(["python3.12", tool] + (["--items", items_file] if items_file else []), b.path, env, 600)
            last = [ln for ln in out.splitlines() if ln.strip()][-1:] or [""]
            return rc == 0, f"check_roadmap_counts on {b.name}: {last[0][:200]}"
    return None


def load_snapshot(args):
    if args.builds:
        return S.snapshot(args.builds)
    if args.snapshot:
        with open(args.snapshot, encoding="utf-8") as f:
            return json.load(f)
    return {}


MARK = {True: "GREEN", None: "YELLOW", False: "RED"}


def gates(branches, items):
    """Per branch, the red items that block a merge into it: an item whose line names the branch, or names none."""
    names = [b.name for b in branches]
    out = {}
    for n, it in enumerate(items, 1):
        if it.ok is not False:
            continue
        hit = [x for x in names if f"{x}:" in it.line]
        for x in hit or names:
            out.setdefault(x, []).append(n)
    return out


def render(now, mode, branches, items, problems):
    lines = [f"# Pre-trip {now:%d %b %Y %H:%M} UTC, {mode}", ""]
    lines += ["Branches: " + ", ".join(f"{b.name} {b.head[:7]}" for b in branches), ""]
    lines += [f"{n}. {MARK[it.ok]} {it.line}" for n, it in enumerate(items, 1)]
    reds = [n for n, it in enumerate(items, 1) if it.ok is False]
    yellows = [n for n, it in enumerate(items, 1) if it.ok is None]
    lines += ["", "Result: " + ("no red" if not reds else "red items " + ", ".join(map(str, reds)))
              + (", yellow items " + ", ".join(map(str, yellows)) if yellows else "") + ". Only red blocks a merge."]
    g = gates(branches, items)
    lines += [f"Merge into {b.name}: " + ("green" if not g.get(b.name) else "red, items " + ", ".join(map(str, g[b.name])))
              for b in branches]
    lines += [""] + [f"Setup: {p}" for p in problems]
    lines += ["## Details", ""]
    for n, it in enumerate(items, 1):
        lines += [f"- {n}: {d}" for d in it.details]
    for b in branches:
        lines += [f"- {b.name} {c}: " + " / ".join(b.outputs[c].strip().splitlines()[-3:]) for c in b.checks_failed]
    return "\n".join(lines) + "\n", reds


def new_marker(marker, now, branches, items, mode):
    """Heads move only when items 6 and 7 are green. A branch's baseline is recorded once, by its first full run."""
    clean = items[5].ok is True and items[6].ok is True
    old = (marker or {}).get("branches", {})
    heads = {}
    for b in branches:
        prev = old.get(b.name, {})
        heads[b.name] = {"ref": b.ref, "head": b.head if clean else prev.get("head", ""),
                         "baseline": prev.get("baseline") or b.baseline}
    return {"time": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "mode": mode, "branches": heads,
            "items": {str(n): MARK[it.ok].lower() for n, it in enumerate(items, 1)}}


def record_baseline(b, marker, mode):
    """The branch's baseline from the marker; with none and a full run, today's failures and hosts become it."""
    prev = (marker or {}).get("branches", {}).get(b.name, {}).get("baseline")
    if prev:
        b.baseline = prev
    elif mode == "full" and not b.scratch:
        b.baseline = {"tests": sorted(set(b.test_failed) - set(b.flaky)), "net": I.hosts(b.net_lines()),
                      "recorded": b.head[:7]}


def snapshot_cmd():
    with open(os.path.join(HERE, "pretrip_snapshot.py"), encoding="utf-8") as f:
        src = f.read()
    return ('python3 - "$HOME/mnt/Builds" "$HOME/mnt/Builds/relay/advisor/from_main/PRETRIP_snapshot.json" '
            "<<'PRETRIP_EOF'\n" + src + "PRETRIP_EOF\n")


def args_parser():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = p.add_mutually_exclusive_group()
    g.add_argument("--quick", action="store_true", help="checks, ruff and touched tests; the default")
    g.add_argument("--full", action="store_true", help="checks, ruff and the whole suite")
    p.add_argument("--branches", default=DEFAULT_BRANCHES, help="name=ref,... default " + DEFAULT_BRANCHES)
    p.add_argument("--repo", default=ROOT)
    p.add_argument("--wt-root", default=None, help="folder for pretrip-wt-*; default beside the repo")
    p.add_argument("--builds", help="the Builds folder, where it is reachable")
    p.add_argument("--snapshot", help="PRETRIP_snapshot.json from tools/pretrip_snapshot.py")
    p.add_argument("--out", help="report path; default PRETRIP_<date>.md in the Builds from_main folder or here")
    p.add_argument("--marker-out", help="PRETRIP_last.json path; default beside --out")
    p.add_argument("--no-marker", action="store_true")
    p.add_argument("--since", help="reports newer than this ISO time need Rules read; default the last pre-trip")
    p.add_argument("--ggg-report", help="the daily GGG check's REPORT.md, where it is reachable")
    p.add_argument("--roadmap-items", help="Roadmap snapshot for check_roadmap_counts --items")
    p.add_argument("--display", default=os.environ.get("DISPLAY", ":88"))
    p.add_argument("--snapshot-cmd", action="store_true", help="print the PC command that writes the snapshot")
    p.add_argument("--merge", help="merge mode: the branch to merge")
    p.add_argument("--into", help="merge mode: the branch it goes into")
    return p


def default_out(args, now):
    name = f"PRETRIP_{now:%d%b}".upper() + ".md"
    base = os.path.join(args.builds, S.FROM_MAIN) if args.builds else os.getcwd()
    return os.path.join(base, name)


def run_branches(branches, args, marker, env, mode, logs):
    for b in branches:
        b.net_log = os.path.join(logs, f"{b.name}{'-merge' if b.scratch else ''}.txt")
        if not b.scratch:
            set_base(b, marker, args.repo)
        print(f"pretrip: {b.name} {b.head[:7]}{' merge result' if b.scratch else ''}, {mode} run, "
              f"{datetime.datetime.now(datetime.timezone.utc):%H:%M} UTC", flush=True)
        item1_run(b, mode, env)
        record_baseline(b, marker, mode)


def gate(branches, args, snap, marker, env, mode, now):
    known = I.known_failures(snap.get("known_failures", ""))
    since = args.since or (marker or {}).get("time") or RULE_START
    return [I.item1(branches, known, mode), I.item2(branches), I.item3(branches, env, CHECK_TIMEOUT),
            I.item4(branches, env, CHECK_TIMEOUT), I.item5(branches, env, CHECK_TIMEOUT), SC.item6(branches, args.repo),
            I.item7(branches, snap.get("open_md", ""), snap), I.item8(snap, now, args.ggg_report), I.item9(snap),
            I.item10(snap, since, roadmap_counts(branches, env, args.roadmap_items)),
            I.item11(snap, [b for b in branches if not b.scratch]), I.item12(branches, args.repo), I.item13(snap, now),
            SE.item14(branches)]


def write(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main(argv=None):
    args = args_parser().parse_args(argv)
    if args.snapshot_cmd:
        sys.stdout.write(snapshot_cmd())
        return 0
    if args.merge or args.into:
        return PM.main(args)
    now = datetime.datetime.now(datetime.timezone.utc)
    mode = "full" if args.full else "quick"
    snap = load_snapshot(args)
    marker = snap.get("last")
    env = run_env(args)
    branches = parse_branches(args.branches, args.wt_root or os.path.dirname(os.path.abspath(args.repo)))
    problems = [p for p in (prepare(b, args.repo) for b in branches) if p]
    run_branches(branches, args, marker, env, mode, tempfile.mkdtemp(prefix="pretrip-net-"))
    items = gate(branches, args, snap, marker, env, mode, now)
    if not snap:
        problems.append("no Builds folder or snapshot: items 7 to 10 read nothing")
    text, reds = render(now, mode, branches, items, problems)
    out = args.out or default_out(args, now)
    write(out, text)
    if not args.no_marker:
        mpath = args.marker_out or os.path.join(os.path.dirname(os.path.abspath(out)), "PRETRIP_last.json")
        write(mpath, json.dumps(new_marker(marker, now, branches, items, mode), indent=1))
    print(text.split("## Details")[0].rstrip())
    print(f"pretrip: report {out}")
    return 1 if reds or problems else 0


def run_env(args):
    return dict(os.environ, DISPLAY=args.display, PATH=os.pathsep.join(["/tmp/py312bin", os.environ.get("PATH", "")]))


if __name__ == "__main__":
    sys.exit(main())
