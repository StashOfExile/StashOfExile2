"""Text posted through the GitHub API is checked against the banned-name list first.

PR titles and bodies, release notes, issue and PR comments. Prints the list's line number only, never the name.
Exit 1 on a hit, or when the list is missing: then nothing is posted. Named post_check, not check_*, so the
all-checks loop doesn't run it without text.

    python3 tools/post_check.py "PR title" "PR body"
    python3 tools/post_check.py < notes.md
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pre_push as P                                       # noqa: E402


def main(argv):
    names = P.banned_list()
    if names is None:
        print("banned-name list missing, check NOT run - do not post", file=sys.stderr)
        return 1
    text = "\n".join(argv) if argv else sys.stdin.read()
    hits = P.named(text, names)
    if hits:
        print("post_check: do not post - banned name " + ", ".join(f"#{n}" for n in hits), file=sys.stderr)
        return 1
    print(f"post_check: OK ({len(names)} names)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
