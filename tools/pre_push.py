"""Git pre-push check: local-only files and wording stay out of a push.

Blocks the push when a pushed commit adds a path or a line on the local-only lists, or when a commit message or
the branch name matches them. Merge commits are checked against their first parent. Generated data files (*.json)
skip the line check; their paths are still checked. Install: tools/install_hooks.sh.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
    bad = []
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) != 4 or parts[1] == ZERO:
            continue                                        # a deleted branch sends nothing
        bad += problems(parts[2], commits(parts[1], parts[3]))
    if bad:
        print("pre-push: blocked - local-only files or wording:\n  " + "\n  ".join(sorted(set(bad))), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
