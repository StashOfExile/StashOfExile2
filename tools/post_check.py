"""Text posted through the GitHub API is checked against the banned-name list and the wording rules first.

PR titles and bodies, release notes, issue and PR comments. Prints the list's line number only, never the name.
Exit 1 on a hit, on a wording problem, with no text, or when the list is missing: then nothing is posted. Named
post_check, not check_*, so the all-checks loop doesn't run it without text.

pm-1215-136, Worm, 20 Dec 2026, on PR #416's Discord post: "wtf is this wording. 'Any size, each league.' how the
fuck was this allowed to post". PR titles and descriptions are checked like player text: the Vale rules in
.vale/styles/SoE2, the banned words of tools/check_words.py, and no parenthesis asides. The fixed lines every PR
body ends with are left out.

    python3 tools/post_check.py "PR title" "PR body"
    python3 tools/post_check.py < notes.md
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pre_push as P                                       # noqa: E402


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXED = re.compile(r"^\s*(APP_VERSION:.*|🤖 Generated with \[Claude Code\]\(https://claude\.com/claude-code\))\s*$")
ASIDE = re.compile(r"[A-Za-z0-9.,'’%+?!]\s\(([A-Za-z][^()]{0,80})\)")
# A short sentence with no verb is a fragment, like #416's "Any size, each league.": say what the player sees.
VERB = re.compile(r"\b(?:is|are|was|were|be|has|have|had|can|should|will|does|do|did|gets?|shows?|opens?|adds?|"
                  r"keeps?|reads?|finds?|says?|marks?|prices?|fix(?:es)?|changes?|moves?|runs?|stays?|goes|takes?|"
                  r"sits?|lines? up|works?|loads?|\w+ed)\b", re.I)


def vale_rules(folder=None):
    """[(name, regex, exceptions)] from the Vale existence rules: the same rules CI runs with vale, read here."""
    folder = folder or os.path.join(ROOT, ".vale", "styles", "SoE2")
    out = []
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".yml"):
            continue
        tokens, exc, cur = [], [], None
        for line in open(os.path.join(folder, f), encoding="utf-8"):
            if re.match(r"^tokens:", line):
                cur = tokens
            elif re.match(r"^exceptions:", line):
                cur = exc
            elif re.match(r"^\S", line):
                cur = None
            elif cur is not None and line.strip().startswith("- "):
                cur.append(line.strip()[2:].strip().strip('"'))
        if tokens:
            out.append((f[:-4], re.compile(r"\b(?:" + "|".join(tokens) + r")\b", re.I), [e.lower() for e in exc]))
    return out


def wording(text):
    """-> [problem], one line each, for the text a PR, release or comment would post."""
    body = "\n".join(ln for ln in str(text).splitlines() if not FIXED.match(ln)).strip()
    if not body:
        return ["no text to check"]
    out = []
    for name, rx, exc in vale_rules():
        for m in rx.finditer(body):
            around = body[max(0, m.start() - 12):m.end() + 12].lower()
            if not any(e in around for e in exc):
                out.append(f"{name}: '{m.group(0)}'")
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import check_words as W
    for rx, why in W.BANNED:
        for m in rx.finditer(body):
            out.append(f"banned word '{m.group(0)}': {why}")
    for m in ASIDE.finditer(body):
        out.append(f"parenthesis aside: '({m.group(1)})'")
    for line in body.splitlines():
        for sent in re.split(r"(?<=[.!?])\s+", line.strip().lstrip("-*0123456789. ").strip()):
            words = re.findall(r"[A-Za-z][\w'’-]*", sent)
            if sent.endswith((".", "!", "?")) and 0 < len(words) <= 5 and not VERB.search(sent):
                out.append(f"fragment, no verb: '{sent}'")
    return out


def main(argv):
    names = P.banned_list()
    if names is None:
        print("banned-name list missing, check NOT run - do not post", file=sys.stderr)
        return 1
    text = "\n".join(argv) if argv else sys.stdin.read()
    if not text.strip():
        print("post_check: no text given - pass the title and body, then post", file=sys.stderr)
        return 1
    hits = P.named(text, names)
    if hits:
        print("post_check: do not post - banned name " + ", ".join(f"#{n}" for n in hits), file=sys.stderr)
        return 1
    problems = wording(text)
    if problems:
        print("post_check: do not post - wording.md:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    print(f"post_check: OK ({len(names)} names, wording)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
