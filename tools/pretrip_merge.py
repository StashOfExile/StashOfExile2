"""Merge mode of tools/pretrip.py: may this branch go into that one?

    python3.12 tools/pretrip.py --quick --merge a37-nt --into next-350 --snapshot SNAP.json --out OUT.md

The gate runs twice: on the target as it is, and on the merge result, made in the scratch worktree pretrip-wt-merge
as a detached merge commit that no branch points to. The merge passes when no item goes from green or yellow to red,
so a merge that turns a red item green, and nothing else red, is allowed. A merge with conflicts fails; the lead
merges by hand. The marker is never written in this mode. --into NAME=REF checks a merge already made: REF is the target before it.
"""
import datetime
import os
import tempfile

import pretrip_items as I

MARK = {True: "GREEN", None: "YELLOW", False: "RED"}


def scratch_merge(repo, path, target_head, ref):
    """Make the merge result in the scratch worktree; (head, problem)."""
    if not os.path.isdir(path):
        rc, out = I.run(["git", "worktree", "add", "--detach", path, target_head], repo, timeout=600)
    else:
        I.run(["git", "merge", "--abort"], path, timeout=60)
        rc, out = I.run(["git", "checkout", "--detach", "--force", "--quiet", target_head], path, timeout=600)
    if rc:
        return "", f"scratch worktree: {out.strip()[:200]}"
    rc, out = I.run(["git", "-c", "user.name=pretrip", "-c", "user.email=pretrip@localhost", "merge", "--no-ff",
                     "--no-edit", "-m", "pretrip merge result", ref], path, timeout=600)
    if rc:
        I.run(["git", "merge", "--abort"], path, timeout=60)
        return "", f"merge of {ref} has conflicts or failed: {out.strip().splitlines()[-1][:200] if out.strip() else ''}"
    return I.git(path, "rev-parse", "HEAD"), ""


LOST_FIXES = 12      # item 12: every next-346 commit is in next-350
BUNDLE = 11          # item 11: a bundle newer than the newest commit


def compare(before, after, into=""):
    """Item numbers that go from green or yellow to red. A merge into next-346 always puts next-346 ahead of
    next-350 until next-346 goes into next-350, so item 12 is judged at that merge, not this one."""
    skip = {LOST_FIXES} if into == "next-346" else set()
    return [n for n, (a, b) in enumerate(zip(before, after), 1) if a.ok is not False and b.ok is False and n not in skip]


def render(now, mode, args, target, merged, before, after, worse):
    lines = [f"# Pre-trip merge check {now:%d %b %Y %H:%M} UTC, {mode}", "",
             f"Merge {args.merge} into {args.into}: {args.into} {target.head[:7]}, merge result {merged.head[:7]}", ""]
    lines += [f"{n}. {MARK[a.ok]} -> {MARK[b.ok]} {b.line}" for n, (a, b) in enumerate(zip(before, after), 1)]
    lines += ["", "Result: " + ("PASS, no item turns red" if not worse else
                                 "FAIL, items turn red: " + ", ".join(map(str, worse))), "", "## Details", ""]
    for n, it in enumerate(after, 1):
        lines += [f"- {n}: {d}" for d in it.details]
    return "\n".join(lines) + "\n"


def main(args):
    import pretrip as P
    if not (args.merge and args.into):
        print("pretrip: --merge and --into go together")
        return 2
    now = datetime.datetime.now(datetime.timezone.utc)
    mode = "full" if args.full else "quick"
    snap = P.load_snapshot(args)
    marker = snap.get("last")
    env = P.run_env(args)
    root = args.wt_root or os.path.dirname(os.path.abspath(args.repo))
    spec = args.into if "=" in args.into else f"{args.into}={'origin/main' if args.into == 'main' else args.into}"
    target = P.parse_branches(spec, root)[0]
    args.into = target.name
    problem = P.prepare(target, args.repo)
    head, problem2 = scratch_merge(args.repo, os.path.join(root, "pretrip-wt-merge"), target.head, args.merge)
    out = args.out or os.path.join(os.path.dirname(P.default_out(args, now)),
                                   f"PRETRIP_MERGE_{args.merge}_INTO_{args.into}_{now:%H%M}.md")
    if problem or problem2:
        P.write(out, f"# Pre-trip merge check {now:%d %b %Y %H:%M} UTC\n\nFAIL: {problem or problem2}\n")
        print(f"pretrip: FAIL {problem or problem2}")
        return 1
    merged = I.Branch(args.into, head, os.path.join(root, "pretrip-wt-merge"), head=head, base=target.head, scratch=True)
    logs = tempfile.mkdtemp(prefix="pretrip-net-")
    P.run_branches([target], args, marker, env, mode, logs)
    P.run_branches([merged], args, marker, env, mode, logs)
    before = P.gate([target], args, snap, marker, env, mode, now)
    after = P.gate([merged], args, snap, marker, env, mode, now)
    after[BUNDLE - 1] = before[BUNDLE - 1]     # a scratch merge is never in a bundle: item 11 is the target's own
    worse = compare(before, after, args.into)
    text = render(now, mode, args, target, merged, before, after, worse)
    P.write(out, text)
    print(text.split("## Details")[0].rstrip())
    print(f"pretrip: report {out}")
    return 1 if worse else 0
