"""Boss Ledger - the numbers behind the Boss Ledger page (3.3.0 start; the page from 3.4.5, BETA).

Per pinnacle arena: how many runs, the fastest, the usual time, deaths, runs without a death and the last run - all
from the runs the Session timer already counted (leaderboard.map_entries), so nothing new is read from the game or
its log. Chase drops are yours to log: "the Voices jewel on run 650" is the run count at the moment you logged it.

Ideas credit: Solo Self Tracking (github.com/ggw1776/SoloSelfTracking, MIT) tracks runs and drops per kind of content;
no code or data of it is used here.

A run is a run, not a kill: the game's log names the arena you entered. Owner, 7 Dec 2026: an encounter is a run where
the log shows one of the fight's bosses speak (tracker.py keeps who spoke per map run, the "bosses" field). The log
can't prove a kill.

GGG ToS: reads nothing by itself. All of it stays on this PC (boss_ledger.json)."""
import time

from .config import load_json, save_json

FILE = "boss_ledger.json"


def arenas():
    """[arena] - the pinnacle fights the Map Library knows, by name."""
    from .maplib import library
    return sorted(n for n, e in library().items() if (e or {}).get("kind") == "Pinnacle")


def boss_of(arena):
    """Who you fight there, when the app knows it by name - else the arena's own name."""
    from .focus import boss_of
    who = boss_of(arena)
    return (who[4:] if who.startswith("the ") else who) if who else arena


def stats(entries, league=None):
    """entries: leaderboard.map_entries(...) -> {arena: {"runs", "best", "usual", "deaths", "clean", "last"}} for
    the boss runs in them (one league, or all). usual: the middle run time. clean: runs without a death."""
    out = {}
    for e in entries:
        if e.get("cat") != "boss" or (league and e.get("league") != league):
            continue
        out.setdefault(e["key"], []).append(e)
    done = {}
    for arena, runs in out.items():
        secs = sorted(r["secs"] for r in runs)
        n = len(secs)
        mid = secs[n // 2] if n % 2 else (secs[n // 2 - 1] + secs[n // 2]) / 2
        done[arena] = {"runs": n, "best": secs[0], "usual": round(mid, 1),
                       "deaths": sum(int(r.get("deaths") or 0) for r in runs),
                       "clean": sum(1 for r in runs if not r.get("deaths")),
                       "last": max(int(r.get("at") or 0) for r in runs)}
    return done


def rows(entries, league=None):
    """Every arena the Map Library knows, run or not -> [{"arena", "boss", "runs", ...stats, "drops": [..]}],
    the ones you ran first, most runs first."""
    st, logged = stats(entries, league), drops()
    out = []
    for arena in sorted(set(arenas()) | set(st)):
        s = st.get(arena) or {"runs": 0, "best": None, "usual": None, "deaths": 0, "clean": 0, "last": 0}
        out.append(dict(s, arena=arena, boss=boss_of(arena),
                        drops=[d for d in logged if d.get("arena") == arena and (not league or d.get("league") == league)]))
    out.sort(key=lambda r: (-r["runs"], r["arena"]))
    return out


# ---------------------------------------------------------------- chase drops: logged by you
def drops():
    d = load_json(FILE, {})
    got = d.get("drops") if isinstance(d, dict) else None
    return [x for x in got if isinstance(x, dict) and x.get("arena") and x.get("item")] if isinstance(got, list) else []


def log_drop(arena, item, run_no, league="", now=None, boss=""):
    """You say an item dropped there: kept with the run it was (your run count at that moment). -> the entry."""
    entry = {"arena": str(arena), "item": str(item).strip()[:80], "run": max(0, int(run_no or 0)),
             "league": str(league or ""), "at": int(now or time.time())}
    if boss:
        entry["boss"] = str(boss)
    if not entry["item"]:
        return None
    all_ = drops() + [entry]
    save_json(FILE, {"v": 1, "drops": all_})
    return entry


def forget_drop(entry):
    """Take one logged drop out again. -> True when it was there."""
    all_ = drops()
    if entry not in all_:
        return False
    all_.remove(entry)
    save_json(FILE, {"v": 1, "drops": all_})
    return True


def drop_words(d):
    """"Voices on run 650" - how a logged drop reads."""
    return f"{d['item']} on run {d['run']:,}" if d.get("run") else str(d["item"])


def runs_between(d, earlier=None):
    """How many runs a drop took since the one before it in the same arena (or since the first run)."""
    return max(0, int(d.get("run") or 0) - int((earlier or {}).get("run") or 0))


# ---------------------------------------------------------------- per boss: the Boss Ledger page (owner, 6 Dec 2026)
GROUPS = (("Pinnacle", ("Pinnacle",)), ("Special maps", ("Citadel", "Unique map", "Anomaly map", "League area")),
          ("Map bosses", ("Map",)), ("Towers", ("Tower",)))
_GROUP_OF = {k: g for g, kinds in GROUPS for k in kinds}
# Owner, 7 Dec 2026: chase drops come from pinnacles, citadels, anomaly maps like the Jade Isles, unique maps and
# league areas, never from a regular map's boss or a tower's. An area with "chase": false has none either (Castaway);
# "chase": true gives one anyway (Styrn's Tomb of the Fallen Knight, owner 8 Dec).
CHASE_KINDS = ("Pinnacle", "Citadel", "Unique map", "Anomaly map", "League area")


def _maps():
    from .bosses import maps
    return maps()


def _fights():
    """{area: fight name}: bosses fought together or as phases of one fight (bossdata.json "fights")."""
    from .bosses import fights
    return fights()


def with_old_names(members):
    from .bosses import with_old_names as names
    return names(members)


def _kind(boss):
    from .bosses import kind
    return kind(boss)


def boss_list():
    """One row per fight -> [{"boss", "members", "areas", "group", "chase"}], A to Z. "boss" is the fight's name: the
    boss's own, or the name bossdata.json gives a fight of several bosses or phases. A fight in areas of more than one
    kind takes the first group of GROUPS that one of its areas has."""
    fights, rows = _fights(), {}
    for area, e in _maps().items():
        bosses = list(e.get("bosses") or [])
        kind = e.get("kind") or "Map"
        chase = e.get("chase") is True or (kind in CHASE_KINDS and e.get("chase", True) is not False)
        for name, members in ([(fights[area], bosses)] if area in fights else [(b, [b]) for b in bosses]):
            r = rows.setdefault(name, {"boss": name, "members": [], "areas": [], "kinds": set(), "chase": False})
            r["members"] += [m for m in members if m not in r["members"]]
            r["areas"].append(area)
            r["kinds"].add(kind)
            r["chase"] = r["chase"] or chase
    order = [g for g, _k in GROUPS]
    out = []
    for r in rows.values():
        groups = {_GROUP_OF.get(k, "Map bosses") for k in r.pop("kinds")}
        out.append(dict(r, areas=sorted(r["areas"]), group=min(groups, key=order.index)))
    return sorted(out, key=lambda x: x["boss"].lower())


def boss_runs(entries, boss, league=None, areas=None, members=None):
    """Every run of this fight's areas, of one league ("" or None: every league). A trial counts for its own boss:
    the Trial of the Sekhemas for Zarokh, the Trial of Chaos for the Trialmaster (owner, 8 Dec 2026)."""
    members = list(members or [boss])
    areas = set(areas if areas is not None else (n for n, e in _maps().items()
                                                   if set(members) & set(e.get("bosses") or [])))
    return [e for e in entries if e.get("key") in areas and (not league or e.get("league") == league)]


def boss_stats(runs, boss, members=None):
    """{"runs", "best", "usual", "deaths", "clean", "last", "encounters"}. Owner, 7 Dec 2026: the log can't prove a
    kill, so an encounter is a run where the log shows one of the fight's bosses speak. None for a silent fight."""
    members = list(members or [boss])
    secs = sorted(float(r["secs"]) for r in runs)
    n = len(secs)
    usual = None if not n else secs[n // 2] if n % 2 else round((secs[n // 2 - 1] + secs[n // 2]) / 2, 1)
    met = None
    tracked = [r for r in runs if "bosses" in r]        # runs from before 3.4.5 kept no voice lines: not counted
    if tracked and any(_kind(m) != "silent" for m in members):
        said = with_old_names(members)
        met = sum(1 for r in tracked if any(m in (r.get("bosses") or {}) for m in said))
    return {"runs": n, "best": secs[0] if n else None, "usual": usual,
            "deaths": sum(int(r.get("deaths") or 0) for r in runs),
            "clean": sum(1 for r in runs if not r.get("deaths")),
            "last": max((int(r.get("at") or 0) for r in runs), default=0), "encounters": met}


def recent(runs, n=20):
    """The newest runs first, each with its number: run 1 is the first."""
    by_time = sorted(runs, key=lambda r: int(r.get("at") or 0))
    out = [dict(r, no=i) for i, r in enumerate(by_time, 1)]
    return out[::-1][:n]


def ledger(entries, league=None):
    """Every boss -> [{"boss", "areas", "group", ...boss_stats, "drops", "runs_list"}]: the ones you ran first, most
    runs first, then A to Z."""
    logged = drops()
    out = []
    for b in boss_list():
        rs = boss_runs(entries, b["boss"], league, b["areas"], b["members"])
        mine = [d for d in logged if (d.get("boss") in with_old_names([b["boss"]] + b["members"])
                                      or (not d.get("boss") and d["arena"] in b["areas"]))
                and (not league or d.get("league") == league)]
        out.append(dict(b, **boss_stats(rs, b["boss"], b["members"]), drops=mine, runs_list=rs))
    out.sort(key=lambda r: (-r["runs"], r["boss"].lower()))
    return out


def csv_rows(rows):
    """The page's CSV: a header, then one row per boss."""
    out = [["boss", "group", "areas", "runs", "encounters", "fastest_seconds", "usual_seconds", "deaths",
            "runs_without_a_death", "last_run", "drops"]]
    for r in rows:
        last = time.strftime("%Y-%m-%d %H:%M", time.localtime(r["last"])) if r["last"] else ""
        out.append([r["boss"], r["group"], "; ".join(r["areas"]), r["runs"], "" if r["encounters"] is None else r["encounters"],
                    "" if r["best"] is None else round(r["best"]), "" if r["usual"] is None else round(r["usual"]),
                    r["deaths"], r["clean"], last, "; ".join(drop_words(d) for d in r["drops"])])
    return out


SORT_COLS = {"boss": False, "area": False, "runs": True, "drops": True}     # column: is it a number


def sort_rows(rows, col, desc=None):
    """The list sorted by a clicked column. Words go A to Z, numbers high to low; desc flips that."""
    num = SORT_COLS[col]
    if col == "boss":
        key = lambda r: r["boss"].lower()
    elif col == "area":
        key = lambda r: (r["areas"][0].lower() if r["areas"] else "\uffff")
    elif col == "runs":
        key = lambda r: r["runs"] or 0
    else:
        key = lambda r: len(r["drops"]) if r["chase"] else -1
    down = num if desc is None else desc
    return sorted(sorted(rows, key=lambda r: r["boss"].lower()), key=key, reverse=down)
