"""Build mapdata.json - the Map library (2.32.0) - from RePoE's world_areas.json.

    py tools/build_mapdata.py [path to repoe2/data/world_areas.json]

Every endgame area the Session tracker can count, with a kind:
  Map, Tower, Unique map, Citadel (the citadels, by their name: the Jade Isles is a unique map), Pinnacle
  (Simulacrum, Arbiter, Breach, Ritual, Abyss, Expedition bosses ...), League area (Trials, Expedition logbooks, Vaal temple ...).
Hideouts, towns, the campaign and test areas are left out (the tracker never counts those). Areas the game adds later
are learned by the app the first time you enter them (maplib.learn)."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(ROOT), "repoe2", "data", "world_areas.json")
OUT = repo_file(ROOT, "mapdata.json")
BOSS_SRC = os.path.join(ROOT, "tools", "bossdata_src.json")
KINDS = ("Map", "Tower", "Unique map", "Citadel", "Pinnacle", "League area")

PINNACLE_IDS = {"BreachDomain_01", "RitualLeagueBoss", "Delirium_Act1Town", "Delirium_HungerBoss", "Abyss_Pinnacle",
                "Abyss_Boss1", "Abyss_Boss2", "ExpeditionLeagueBoss", "ChayulaLeague_TowerBoss",
                "ExpeditionSubArea_BlackKnightBoss"}
LEAGUE_PREFIX = ("Sanctum_", "Abyss_", "ExpeditionLogBook_", "ExpeditionSubArea_", "ChayulaLeague", "IncursionTemple",
                 "IncursionHubEndgame", "PrecursorVault", "Delirium_", "Abyss_Depths", "EndgameDoodad_")
SKIP = ("MapHideout", "Hideout", "MapLeaguePortal", "BossRush", "Design", "Programming", "BlackTest")


def kind_of(a):
    i, tags = a["id"], set(a.get("tags") or [])
    if a.get("is_town") or i.startswith(SKIP) or i.endswith("_Quest"):
        return None
    if a.get("area_level", 0) < 60 and i not in PINNACLE_IDS and not i.startswith(("Sanctum_", "Abyss_")):
        return None                                      # (the data gives trials and the Abyss a low level)
    if i in PINNACLE_IDS or "pinnacle_boss" in tags and not i.startswith("MapUberBoss_") or \
            i.startswith("MapUberBoss_") and "pinnacle_boss" in tags:
        return "Pinnacle"
    if i.startswith("MapUberBoss_"):
        # r191 owner: a citadel by its name. The Jade Isles' id says JadeCitadel, but it is a unique map.
        return "Citadel" if "Citadel" in (a.get("name") or "") else "Unique map"
    if i.startswith(("MapUnique", "Map_")) or i.startswith(("MapMothersoul", "MapVoid")):
        return "Unique map"
    if i.startswith("Map"):
        return "Tower" if "map_tower" in tags or i.startswith("MapPrecursorTower") else "Map"
    if i.startswith(LEAGUE_PREFIX):
        return "League area"
    return None


def load_boss_maps():
    try:
        with open(BOSS_SRC, encoding="utf-8") as f:
            return json.load(f).get("maps") or {}
    except (OSError, ValueError):
        return {}


def boss_areas(areas, boss_maps, out):
    """Adds each area the boss data names that kind_of() leaves out, so Map Library never shows one as learned.
    Atziri's Temple is level 46 and the Enigma Chamber ids end in _Quest, so the map rules miss them. The boss data's
    kind wins. Returns the names added and the boss data names with no area in the game data."""
    added, no_id = [], []
    for name, e in boss_maps.items():
        found = [i for i in e.get("ids") or [] if i in areas]
        if not found:
            no_id.append(name)
        for aid in found:
            if aid in out:
                continue
            a = areas[aid]
            kind = e.get("kind") if e.get("kind") in KINDS else kind_of(a) or "Map"
            out[aid] = {"name": (a.get("name") or name).strip(), "kind": kind, "level": a.get("area_level") or None}
            added.append(name)
    return added, no_id


def main():
    with open(SRC, encoding="utf-8") as f:
        areas = json.load(f)
    out = {}
    for a in areas.values():
        k = kind_of(a)
        if k and a.get("name") and not a["name"].startswith("["):
            out[a["id"]] = {"name": a["name"].strip(), "kind": k, "level": a.get("area_level") or None}
    added, no_id = boss_areas(areas, load_boss_maps(), out)
    if added:
        print(f"from the boss data: {', '.join(sorted(set(added)))}")
    if no_id:
        print(f"boss data names with no area in the game data: {', '.join(sorted(no_id))}")
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"version": 1, "source": "RePoE world_areas.json", "areas": dict(sorted(out.items()))}, f,
                  indent=1, ensure_ascii=False)
        f.write("\n")
    by = {}
    for v in out.values():
        by[v["kind"]] = by.get(v["kind"], 0) + 1
    print(f"mapdata.json: {len(out)} areas {by}")


if __name__ == "__main__":
    main()
