"""Checklist wording gate: each step of an owner checklist against claude/rules/wording.md, checks.md and CLAUDE.md.

    python tools/pretrip_words.py relay/checklist/r193.md [more files]

A step fails when:
  * it has no Do part or no See part: the owner needs one action and what he should see;
  * its Do part holds more than one action: more than 2 action verbs, as "press X, then press it again" is one;
  * its See part asks the owner to check more than 2 things;
  * it uses a word from JARGON, a filler word from wording.md, or a banned app word such as "Look key";
  * it asks for something the owner never does: Linux, drafts, a fresh league, unplugging, planted data, files.
Exit code 1 when any step fails; each hit names the file, the step and the rule.
Reads the two log formats in relay/checklist: "Do: ..." and "- Do: ...".
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_banned   # noqa: E402  the private name list, read the same way as the release check
import check_words    # noqa: E402  one home for the owner's banned words

WORD_RULES = [rx for rx, _ in check_words.BANNED]


def _names():
    path = os.environ.get("SOE2_BANNED_NAMES") or check_banned.DEFAULT
    return check_banned.names(path) if os.path.exists(path) else []


NAMES = _names()

STEP = re.compile(r"^##\s+(\d+)\.\s*(.*)$")
PART = re.compile(r"^\s*-?\s*(Do|See)\s*:\s*(.*)$", re.I)

# words a player who is not a developer does not know; whole words, case ignored
JARGON = ("commit", "branch", "merge", "worktree", "repo", "git", "pytest", "unittest", "xvfb", "tkinter", "widget",
          "callback", "thread", "traceback", "stack trace", "json", "config", "api", "endpoint", "cache", "md5",
          "refactor", "regression", "fixture", "debounce", "payload", "toggle state", "dpi", "hwnd", "env var",
          "terminal", "command line", "powershell", "cmd", "appdata", "registry", "sha", "hash", "pid", "localhost")
# wording.md: filler and hype
FILLER = ("one click:", "click to", "please note", "simply", "just", "easily", "seamless", "robust", "powerful",
          "it is important to note")
# wording.md: words never written; check_words.py's own list and the private banned-name list are added below
BANNED = ("calm", "look key", "on the bar")
# CLAUDE.md round size rule, 9 Dec: never ask the owner for these
NEVER = {"linux": "Linux", "draft": "drafts", "fresh league": "a fresh league", "new league": "a fresh league",
         "unplug": "unplugging", "plant": "planted data", "fake ": "planted data", "rename the file": "file edits",
         "delete the file": "file edits", "edit the file": "file edits", "settings file": "file edits"}
# a Do part names one action: navigating with › and one press or click is fine, a third verb is a second action
ACTION = re.compile(r"(?<![a-z-])(click|right-click|double-click|press|hold|open|close|pick|choose|select|copy|paste|type|"
                    r"move|hover|drag|scroll|run|start|restart|wait|set|put|switch|look|rate|save|delete|search)"
                    r"(?![a-z])", re.I)
MAX_ACTIONS, MAX_SEE = 2, 2


def steps(text):
    """[(number, title, do, see)] from one checklist log."""
    out, cur = [], None
    for line in text.splitlines():
        m = STEP.match(line)
        if m:
            cur = [m.group(1), m.group(2).strip(), "", ""]
            out.append(cur)
            continue
        p = PART.match(line)
        if cur and p:
            cur[2 if p.group(1).lower() == "do" else 3] = p.group(2).strip()
    return [tuple(s) for s in out]


def _words(text, words):
    low = text.lower()
    return [w for w in words if re.search(r"(?<![a-z])" + re.escape(w.strip()) + r"(?![a-z])", low)]


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip()) if s]


def actions(do):
    """Action verbs in a Do part. A verb right after click, press, the or a is a button or item name: press Search."""
    out = []
    for m in ACTION.finditer(do):
        before = do[:m.start()].rstrip().lower()
        if not re.search(r"(?<![a-z])(click|press|the|a|on)$", before):
            out.append(m.group(1).lower())
    return out


def check_step(do, see, title=""):
    """The rules one step breaks, as short reasons; empty when the step passes."""
    bad = []
    if not do:
        bad.append("no Do part")
    if not see:
        bad.append("no See part: what you should see")
    acts = actions(do)
    if len(acts) > MAX_ACTIONS:
        bad.append(f"more than one action: {len(acts)} verbs, " + ", ".join(acts))
    if len(sentences(see)) > MAX_SEE:
        bad.append(f"See checks {len(sentences(see))} things")
    text = " ".join((title, do, see))
    bad += [f"jargon: {w}" for w in _words(text, JARGON)]
    bad += [f"filler: {w}" for w in _words(text, FILLER)]
    bad += [f"banned word: {w}" for w in _words(text, BANNED)]
    bad += [f"banned word: {rx.search(text).group(0).lower()}" for rx in WORD_RULES if rx.search(text)]
    low_text = text.lower()
    bad += [f"banned name #{n}" for n, w in enumerate(NAMES, 1) if w in low_text]
    low = text.lower()
    bad += sorted({f"never ask the owner for {v}" for k, v in NEVER.items() if k in low})
    return bad


def check_text(text, name="checklist"):
    """[(name, step number, title, reason)] for every hit in one checklist log."""
    hits = []
    for num, title, do, see in steps(text):
        hits += [(name, num, title, r) for r in check_step(do, see, title)]
    return hits


def main(argv):
    hits, total = [], 0
    for path in argv:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
        total += len(steps(text))
        hits += check_text(text, path.replace("\\", "/").rsplit("/", 1)[-1])
    for name, num, title, reason in hits:
        print(f"{name} step {num} {title}: {reason}")
    steps_hit = len({(h[0], h[1]) for h in hits})
    print(f"{steps_hit} of {total} steps break a wording rule, {len(hits)} hits")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
