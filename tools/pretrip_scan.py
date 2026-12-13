"""Item 6 of tools/pretrip.py: no game art, banned names or secrets in what changed since the last pre-trip.

Each commit that is not a merge is read on its own: its message from git log -1 --format=%B and the lines it adds
against its parent. Merges are left out, since every commit they bring in is in the range too. A banned name may
appear only in the link allow lists and their tests, owner d64 #1; anywhere else it is red, commit messages included.
Hits name the list's line number, never the name. The list lives outside git: SOE2_BANNED_NAMES or
../private/banned_names.txt beside the repo; without it the item is red, as the pre-push check is.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_banned            # noqa: E402  the private name list, read the same way as the release check
import pretrip_items as I      # noqa: E402  shared run and git helpers

NAME_OK = re.compile(r"^(soe2/core/linkallow\.py|board/src/linkallow\.js|tests/[^/]*link[^/]*|board/test/[^/]*link[^/]*)$")


def names_path(repo):
    return os.environ.get("SOE2_BANNED_NAMES") or os.path.join(os.path.dirname(os.path.abspath(repo)), "private",
                                                                "banned_names.txt")


def named(text, names):
    low = text.lower()
    return [n for n, w in enumerate(names, 1) if w in low]


def commit_hits(path, sha, names):
    """Red reasons for one commit."""
    bad = [f"{sha[:7]} message: banned name #{n}" for n in named(I.git(path, "log", "-1", "--format=%B", sha), names)]
    cur = None
    for line in I.git(path, "diff", "--unified=0", "--no-color", f"{sha}^", sha).splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else None
            if cur:
                bad += [f"{sha[:7]} file name {cur}: banned name #{n}" for n in named(cur, names)]
        elif cur and line.startswith("+") and not line.startswith("+++"):
            if I.SECRET.search(line):
                bad.append(f"{sha[:7]} secret-like line in {cur}")
            if not NAME_OK.match(cur):
                bad += [f"{sha[:7]} {cur}: banned name #{n}" for n in named(line, names)]
    return sorted(set(bad))


def item6(branches, repo):
    path = names_path(repo)
    names = check_banned.names(path) if os.path.exists(path) else None
    bad, details = [], []
    if names is None:
        bad.append("banned-name list missing beside the repo")
    for b in branches:
        if not b.base or b.base == b.head:
            details.append(f"{b.name}: nothing new since {b.base[:7] or 'the last pre-trip'}")
            continue
        pics = [p for p in I.changed_paths(b, "AMR") if I.PICTURE.search(p) and not I.PICTURE_OK.match(p)]
        bad += [f"{b.name}: picture {p}" for p in pics]
        shas = I.git(b.path, "rev-list", "--no-merges", f"{b.base}..{b.head}").split()
        for sha in shas if names is not None else []:
            bad += [f"{b.name}: {h}" for h in commit_hits(b.path, sha, names)]
        details.append(f"{b.name}: {len(shas)} commits {b.base[:7]}..{b.head[:7]} scanned, merges left out")
    return I.Item(not bad, "no game art, banned names or secrets in the diff since the last pre-trip"
                  + (": " + "; ".join(sorted(set(bad))[:12]) if bad else ""), details)
