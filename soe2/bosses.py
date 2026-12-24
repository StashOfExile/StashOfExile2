"""3.3.0 owner: the boss list - which boss (or bosses) each map, citadel and pinnacle arena has, from bossdata.json
(shipped with the app; area ids from the game files, names checked by hand). One list in one place: Map Library,
the Atlas map check, Leaderboards and Farming Strategies read it here.
  info: per boss, what the over-the-game card shows - resistances, damage types and mechanics - where known."""
import difflib


FILE = "bossdata.json"
_D = {}


def data():
    if not _D:
        from .core import datafiles                    # A54: one loader for every data file
        d = datafiles.load(FILE, ok=lambda d: isinstance(d, dict) and isinstance(d.get("maps"), dict))
        if d:
            _D.update(d)
        _D.setdefault("maps", {})
        _D.setdefault("info", {})
    return _D


def maps():
    """{map name: {"bosses", "kind", "ids"}}"""
    return data()["maps"]


def chase():
    """{fight name: [chase drops]} for the Boss Ledger, from poe2db with credit (bossdata.json "chase")."""
    return {k: list(v) for k, v in (data().get("chase") or {}).items()}


def chase_items():
    """Every chase drop of every fight, once each, A to Z: the Boss Ledger's Log a drop list."""
    return sorted({i for v in chase().values() for i in v}, key=str.lower)


def chase_sources(item):
    """How many sources name this chase drop's boss: 2 (poe2db and Path of Building agree), 1, or 0 when unknown."""
    st = ((data().get("chase_meta") or {}).get(item) or {}).get("status")
    return {"verified": 2, "single": 1}.get(st, 0)


def chase_asof():
    """(game version, day checked "8 Dec") of the chase drop list; ("", "") when the data has none."""
    d = data()
    day = str(d.get("chase_checked") or "")
    try:
        import datetime
        t = datetime.date.fromisoformat(day)
        day = f"{t.day} {t.strftime('%b')}"
    except ValueError:
        day = ""
    return str(d.get("chase_game") or ""), day


def boss_page(members):
    """The first poe2db page among a fight's bosses (bossdata.json "info" page), or ""."""
    for m in members or ():
        u = str((data()["info"].get(m) or {}).get("page") or "")
        if u.startswith("https://poe2db.tw/"):
            return u
    return ""


def fights():
    """{area: fight name} for bosses fought together or as phases of one fight (Boss Ledger)."""
    return dict(data().get("fights") or {})


def bosses_for(map_name):
    e = maps().get(str(map_name or "").strip())
    return list(e["bosses"]) if e else []


def with_old_names(members):
    """These bosses and the names they had before the game renamed them: what was saved then still counts."""
    was = data().get("was") or {}
    return [n for m in members or () for n in [m] + list(was.get(m) or [])]


def maps_for(boss):
    """Every area this boss is fought in, A to Z."""
    return sorted(m for m, e in maps().items() if boss in e["bosses"])


def all_bosses():
    return sorted({b for e in maps().values() for b in e["bosses"]}, key=str.lower)


def info(boss):
    """{"resist": {...}, "damage": [...], "mechanics": [...]} - empty where nothing is known yet."""
    return dict(data()["info"].get(boss) or {})


def match_map(text):
    """A map name read off the screen ("MAP: Sump", "Sump (Tier 15)", a misread letter or two) -> its name, or None."""
    t = " ".join(str(text or "").replace("\n", " ").split())
    if not t:
        return None
    names = list(maps())
    low = {n.lower(): n for n in names}
    for n in sorted(names, key=len, reverse=True):        # a whole name inside the line first ("Sinking Spire")
        if n.lower() in t.lower():
            return n
    hit = difflib.get_close_matches(t.lower(), list(low), n=1, cutoff=0.72)
    return low[hit[0]] if hit else None


# ---------------------------------------------------------------- what bosses say (6 Dec: boss data first)
def voice(boss):
    """{"ids", "fight": [lines], "death": [lines]} from the game's voice lines, or {} for a silent boss."""
    return dict((data().get("voice") or {}).get(boss) or {})


def kind(boss):
    """How a run against this boss can be told from Client.txt: "death" when it has its own death line,
    "speaks" when it talks in the fight, "silent" when the log only shows the area entered."""
    v = voice(boss)
    return "death" if v.get("death") else "speaks" if v.get("fight") else "silent"


def says(line):
    """A Client.txt line -> (boss, "death" or "fight"), or None. The log prints the name the player sees:
    "...] Brakka, the Withered Crone: Ackhh-tack, pok ta!" """
    s = str(line or "").rstrip("\r\n")
    for b in sorted(data().get("voice") or {}, key=len, reverse=True):
        i = s.find(f"] {b}: ")
        if i < 0:
            continue
        text = " ".join(s[i + len(b) + 4:].split()).lower()
        v = voice(b)
        dead = {" ".join(t.split()).lower() for t in v.get("death") or []}
        if " " not in b and "," not in b:
            # owner, 7 Dec 2026: a player can be named like a one-word boss (Atziri) and talk in local chat, which
            # the log prints the same way. Then only the boss's own lines count. Other channels carry a mark the
            # log reader already skips; a name with a space or comma is never a player's.
            known = dead | {" ".join(t.split()).lower() for t in v.get("fight") or []}
            if text not in known:
                continue
        return b, "death" if text in dead else "fight"
    return None
