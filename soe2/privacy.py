"""2.89.2: never let personal details out. Error logs, problem reports and bug reports name files by their path, and
on Windows a path holds your user name (C:\\Users\\<you>\\...). scrub() swaps your home folder and user name for
neutral words before anything is written to a log or leaves the computer."""
import getpass
import os
import re


def _names():
    out = set()
    try:
        out.add(getpass.getuser())
    except Exception:
        pass
    for k in ("USERNAME", "USER", "LOGNAME"):
        if os.environ.get(k):
            out.add(os.environ[k])
    home = os.path.expanduser("~")
    if home and home != "~":
        out.add(os.path.basename(home.rstrip("\\/")))
    return {n for n in out if n and len(n) >= 2 and n.lower() not in ("root", "user", "admin", "public", "default")}


def scrub(text):
    """-> text with your home folder as ~ and your user name as <you> (any case, either slash)."""
    if not text:
        return text
    s = str(text)
    home = os.path.expanduser("~")
    for h in {home, home.replace("\\", "/"), home.replace("/", "\\")}:
        if h and h not in ("~", "/", "\\"):
            s = re.sub(re.escape(h), "~", s, flags=re.I)
    s = re.sub(r"([\\/](?:Users|home|Documents and Settings)[\\/])[^\\/\r\n\"']+", r"\1<you>", s, flags=re.I)
    for n in _names():
        s = re.sub(r"(?<![A-Za-z0-9])" + re.escape(n) + r"(?![A-Za-z0-9])", "<you>", s, flags=re.I)
    return s


# ---------------------------------------------------------------- 2.89.3: names that point at a person
def known_names():
    """Every character name the app has seen (from the game's log) -> {name: placeholder}. Read only from this PC's
    settings; used to keep them out of logs, reports and exported strats. (3.0.7: the app keeps no account name -
    anything shaped like one, Name#1234, is taken out by scrub_names.)"""
    out = {}
    try:
        from .config import SETTINGS
        chars = set()
        tr = SETTINGS.get("tracker") or {}
        chars |= {tr.get("character") or "", tr.get("character_guess") or ""}
        st = (SETTINGS.get("focus") or {}).get("state") or {}
        chars |= {st.get("last_char") or ""} | set((st.get("levels") or {}).keys()) | set((st.get("classes") or {}).keys())
        chars |= set(((SETTINGS.get("campaign") or {}).get("chars") or {}).keys())
        from . import identity as ID                    # 3.3.0: yours, and the players seen in your areas (memory)
        chars |= set((ID.cfg().get("mine") or {}).keys()) | set(ID.OTHERS)
        for c in chars:
            if isinstance(c, str) and c.strip():
                out.setdefault(c.strip(), "<character>")
    except Exception:
        pass
    return {k: v for k, v in out.items() if len(k) >= 3}


ACCOUNT_TAG = re.compile(r"[^\W_][\w]{1,39}#\d{4}\b")
# a chat line's other player: "@From <GUILD> Name:", "@To Name:" - the name goes, the guild tag too
CHAT_NAME = re.compile(r"(@(?:From|To) )(?:<[^>\n]{0,40}> )?([^:\n]{1,60})(:)")


_NAMES_RX = (frozenset(), None)


def _names_rx(names):
    """One pattern for every known name, longest first, made again only when the names change. A pattern per name
    made a bug report take seconds once hundreds of names were known."""
    global _NAMES_RX
    key = frozenset(names)
    if _NAMES_RX[0] != key:
        order = sorted(key, key=lambda n: (-len(n), n.lower()))
        rx = re.compile(r"(?<![\w])(?:" + "|".join(map(re.escape, order)) + r")(?![\w])", re.I) if order else None
        _NAMES_RX = (key, rx)
    return _NAMES_RX[1]


def scrub_names(text, names=None):
    """scrub() and also your character names and anything shaped like an account name (Name#1234). names: the
    {name: placeholder} to take out; None reads the names this PC has seen."""
    s = scrub(text)
    if not s:
        return s
    names = known_names() if names is None else names
    rx = _names_rx(names)
    if rx is not None:
        low = {k.lower(): v for k, v in names.items()}
        s = rx.sub(lambda m: low.get(m.group(0).lower(), "<character>"), s)
    s = CHAT_NAME.sub(lambda m: m.group(1) + "<player>" + m.group(3), s)
    return ACCOUNT_TAG.sub("<account>", s)


PRIVATE_LEAGUE = re.compile(r"\(PL\d+\)", re.I)


def is_private_league(league):
    """A private league (its owner named it; "(PL12345)") - its name can point at people, so it never goes public."""
    return bool(PRIVATE_LEAGUE.search(str(league or "")))


def public_league(league):
    return "Private league" if is_private_league(league) else (league or "")


# 2.131.1 (feedback: encourage users not to use personally identifiable names, and never their Path of Exile
# account or character names): the one line every community-name ask shows, and its ⓘ
# r93 (owner, 2026-11-30): shown as a line, not only on hover
NAME_RULE = "Choose a name that is not your in-game account or character name to prevent potential abuse."   # r97 owner
NAME_TIP = "Shown beside your strats and leaderboard times: 2-24 letters, numbers, spaces, _ . or -."
