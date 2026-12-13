"""Git pre-push check: local-only files and wording stay out of a push.

Blocks the push when a pushed commit adds a path or a line on the local-only lists, or when a commit message or
the branch name matches them. Merge commits are checked against their first parent. Generated data files (*.json)
skip the line check; their paths are still checked. The banned-name list, kept outside the repo, is checked
against every pushed line, path, commit message, author and branch name; without the list the push is blocked.
Install: tools/install_hooks.sh.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_banned as B                                   # noqa: E402
import check_local_only as L                               # noqa: E402

ZERO = "0" * 40
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
DATA = (".json",)                                           # generated data: path checked, lines not
MESSAGE = re.compile(r"\baudit|\bd\d\d\b|" + L.WORDS.pattern, re.I)
SKIP = {"tools/check_local_only.py", "tools/pre_push.py", ".gitignore"}  # these name the words they look for


def git(*args):
    out = subprocess.run(["git", *args], cwd=L.ROOT, capture_output=True, text=True)
    return out.stdout if out.returncode == 0 else ""


def parent(sha):
    """The first parent, so a merge commit's whole change is checked; a first commit is compared with nothing."""
    return git("rev-parse", "--verify", "--quiet", f"{sha}^1").strip() or EMPTY_TREE


def commits(local, remote):
    if remote == ZERO:
        return git("rev-list", local, "--not", "--remotes").split()
    return git("rev-list", f"{remote}..{local}").split()


def banned_list():
    """The names, lower case, or None when the list file is missing. Same file and format as tools/check_banned.py."""
    path = os.environ.get("SOE2_BANNED_NAMES") or os.path.join(os.path.dirname(L.ROOT), "private", "banned_names.txt")
    if not os.path.exists(path):
        return None
    return B.names(path)


def named(text, names):
    low = text.lower()
    return [n for n, w in enumerate(names, 1) if w in low]


def banned(ref, shas, names):
    """Hits name the list's line number only, never the name."""
    bad = [f"branch name: banned name #{n}" for n in named(ref, names)]
    for sha in shas:
        who = git("log", "-1", "--format=%an %ae %cn %ce%n%B", sha)
        bad += [f"{sha[:7]}: commit message or author: banned name #{n}" for n in named(who, names)]
        base = parent(sha)
        bad += [f"{sha[:7]}: file name: banned name #{n}" for n in named(git("diff", "--name-only", base, sha), names)]
        current = ""
        for line in git("diff", "--unified=0", base, sha).splitlines():
            if line.startswith("+++ "):
                current = line[6:] if line.startswith("+++ b/") else ""
            elif line.startswith("+"):
                bad += [f"{sha[:7]}: added line: banned name #{n}" for n in named_here(line, names, current)]
    return bad


def named_here(line, names, path):
    """As check_banned: the two link allow lists may name one forum, as part of a site address only."""
    hits = named(line, names)
    if path in B.DOMAIN_OK_IN:
        low = line.lower()
        hits = [n for n in hits if not B._domain_only(low, names[n - 1])]
    return hits


def problems(ref, shas):
    bad = []
    if MESSAGE.search(ref.rsplit("/", 1)[-1]):
        bad.append(f"branch name {ref}")
    for sha in shas:
        msg = git("log", "-1", "--format=%B", sha)
        if MESSAGE.search(msg):
            bad.append(f"{sha[:7]}: commit message")
        base = parent(sha)
        for path in git("diff", "--name-only", "--diff-filter=AR", base, sha).splitlines():
            if path not in L.ALLOW and L.PATHS.search(path):
                bad.append(f"{sha[:7]}: {path}")
        current, head = "", False
        for line in git("diff", "--unified=0", base, sha).splitlines():
            if line.startswith("diff --git "):
                current, head = line.split(" b/", 1)[-1], True
            elif line.startswith("@@"):
                head = False
            elif not head and line.startswith("+") and current not in SKIP and not current.endswith(DATA) \
                    and L.WORDS.search(line):
                bad.append(f"{sha[:7]}: {current}")
    return bad


def main():
    names = banned_list()
    if names is None:
        print("banned-name list missing, check NOT run", file=sys.stderr)
        return 1
    bad = []
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) != 4 or parts[1] == ZERO:
            continue                                        # a deleted branch sends nothing
        shas = commits(parts[1], parts[3])
        bad += problems(parts[2], shas) + banned(parts[2], shas, names)
    if bad:
        print("pre-push: blocked - local-only files or wording:\n  " + "\n  ".join(sorted(set(bad))), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
