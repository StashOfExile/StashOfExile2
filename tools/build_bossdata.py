"""Build bossdata.json: every map and arena boss, their stats and what they say.

    py tools/build_bossdata.py <RePoE poe2/data> [--log Client.txt] [--out bossdata.json]

Sources:
  tools/bossdata_src.json   boss per arena, stats with their source, and each boss's speakers: the game's
                            monster ids whose voice lines the boss speaks. Edit this file, never bossdata.json.
                            "monsters": a boss monster id -> its name, for maps the game adds later.
  RePoE world_areas.json    each area's boss monster ids: a map the list above lacks gets its boss from them.
  RePoE audio.json (MIT)    every voice line with its speaker's id.
  --log Client.txt          optional, for a new patch: finds the speakers of bosses heard in the log and adds
                            them to bossdata_src.json. Only monster ids and counts are kept, never a log line.

A map boss often speaks another monster's lines under its own name: Brakka speaks the Bog Witch's. The log prints
the name the player sees, so the speakers come from the log; a boss whose name matches a speaker's name in the
game files is found without it.

Per boss, bossdata.json gets "voice": {"ids", "fight": [lines], "death": [lines]}. A boss with no voice entry is
silent: its runs count from the area entered."""
import argparse
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
SRC = os.path.join(ROOT, "tools", "bossdata_src.json")

# A death line's id: Boss_Death_2, SirenBoss_Death_01, ForsakenSonDeathLine, YamaBoss_CombatDefeat_1.
# Not a taunt when the player dies, and not a fight line such as VoranaToTheDeath.
DEATH_ID = re.compile(r"(?:^|_|[a-z])(?:Death|Defeat(?:ed)?)(?=_|\d|Random|Line|Sequence|First|Second|Third|Alt|"
                      r"Misc|$)")
NOT_DEATH = re.compile(r"Player|Kill|ToThe", re.I)
MAX_SHARED = 3          # a line more than this many monsters speak says nothing about who is speaking
LOG_LINE = re.compile(r"\] (?:: )?([^:\[\]]{3,60}): (.+)$")


def clean(text):
    """A voice line as the log prints it: no markup."""
    return " ".join(re.sub(r"<[^>]*>|[{}]", " ", str(text or "")).split())


def read(path, default=None):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def lines_by_speaker(audio):
    """{monster id: [(line id, text)]}, {speaker name: {monster ids}}, {text lower: {monster ids}}"""
    by_id, by_name, by_text = collections.defaultdict(list), collections.defaultdict(set), collections.defaultdict(set)
    for key, v in (audio or {}).items():
        if not isinstance(v, dict):
            continue                                  # a row of another shape: skipped, never a crash
        text = clean(v.get("text"))
        for n in v.get("npcs") or []:
            if not isinstance(n, dict) or not n.get("id"):
                continue
            by_id[n["id"]].append((str(key), text))
            if n.get("name"):
                by_name[str(n["name"])].add(n["id"])
            if text:
                by_text[text.lower()].add(n["id"])
    return by_id, by_name, by_text


def speakers_from_log(log_path, bosses, by_text):
    """{boss: [monster ids]} from the bosses' own lines in a Client.txt."""
    seen = collections.defaultdict(collections.Counter)
    with open(log_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = LOG_LINE.search(line.rstrip("\n"))
            if not m or m.group(1) not in bosses:
                continue
            ids = by_text.get(clean(m.group(2)).lower(), ())
            if 0 < len(ids) <= MAX_SHARED:
                for i in ids:
                    seen[m.group(1)][i] += 1
    tops = {b: c.most_common(1)[0][0] for b, c in seen.items()}
    out = {}
    for b, c in seen.items():
        top = c.most_common(1)[0][1]
        out[b] = sorted(i for i, k in c.items() if k >= max(2, 0.3 * top) and i.startswith(("Metadata/Monsters/",
                        "Metadata/NPC/")) and (i == tops[b] or i not in set(tops.values())))
    return {b: ids for b, ids in out.items() if ids}


def voice(ids, by_id):
    fight, death = [], []
    for i in ids:
        for key, text in by_id.get(i, ()):
            if not text:
                continue
            (death if DEATH_ID.search(key) and not NOT_DEATH.search(key) else fight).append(text)
    return {"ids": list(ids), "fight": sorted(set(fight)), "death": sorted(set(death))}


def boss_ids(area):
    """An area's boss monster ids, the game's placeholder NPCs left out."""
    return [b for b in (area or {}).get("bosses") or [] if isinstance(b, str) and "/NPC/" not in b]


def boss_names(src, areas):
    """{monster id: boss name}: from each one-boss map bossdata_src.json lists, through its area ids, then the hand
    table "monsters" on top. A monster two listed maps name differently is left out."""
    seen = collections.defaultdict(set)
    for e in (src.get("maps") or {}).values():
        if len(e.get("bosses") or []) != 1:
            continue
        for aid in e.get("ids") or []:
            ids = boss_ids(areas.get(aid))
            if len(ids) == 1:
                seen[ids[0]].add(e["bosses"][0])
    out = {k: next(iter(v)) for k, v in seen.items() if len(v) == 1}
    out.update({k: v for k, v in (src.get("monsters") or {}).items() if isinstance(v, str) and v})
    return out


def with_new_areas(src, areas, kinds):
    """r223 owner: a map the game added gets its boss from the game files, so Map Library never shows a dash for
    it. -> (maps, [(area id, name, monster ids)] still unnamed). A new id under a listed map's name joins that map.
    bossdata_src.json itself is never changed."""
    maps = {k: dict(v, ids=list(v["ids"])) if "ids" in v else dict(v) for k, v in (src.get("maps") or {}).items()}
    names, unknown = boss_names(src, areas), []
    for aid, name, ids in new_areas(src, areas):
        if name in maps:
            maps[name].setdefault("ids", []).append(aid)
        elif all(i in names for i in ids):
            maps[name] = {"bosses": list(dict.fromkeys(names[i] for i in ids)), "kind": kinds.get(aid) or "Map",
                          "ids": [aid], "from": "game files"}
        else:
            unknown.append((aid, name, ids))
    return maps, unknown


def map_kinds():
    """{area id: Map Library kind} from mapdata.json, which tools/update_game_data.py builds first."""
    d = read(repo_file(ROOT, "mapdata.json"), {}) or {}
    return {k: v.get("kind") for k, v in (d.get("areas") or {}).items() if isinstance(v, dict)}


def build(src, audio, areas=None, kinds=None):
    by_id, by_name, _t = lines_by_speaker(audio)
    src = dict(src, maps=with_new_areas(src, areas or {}, kinds or {})[0])
    bosses = sorted({b for e in src.get("maps", {}).values() for b in e.get("bosses", [])})
    speakers = src.get("speakers") or {}
    out_voice = {}
    for b in bosses:
        ids = list((speakers.get(b) or {}).get("ids") or []) or sorted(by_name.get(b, ()))
        v = voice(ids, by_id) if ids else None
        if v and (v["fight"] or v["death"]):
            out_voice[b] = v
    info = {b: dict({k: x for k, x in i.items() if k != "source"}, **page_of(i)) for b, i in (src.get("info") or {}).items()}
    return {"version": 2, "game": src.get("game", ""), "info_game": src.get("info_game", ""),
            "note": "Built by tools/build_bossdata.py from tools/bossdata_src.json and the game's voice lines.",
            "maps": src.get("maps", {}), "fights": src.get("fights") or {}, "chase": src.get("chase") or {}, "chase_meta": src.get("chase_meta") or {},
            "chase_game": src.get("chase_game", ""), "chase_checked": src.get("chase_checked", ""), "info": info,
            "was": src.get("was") or {}, "voice": out_voice}


def page_of(i):
    """{"page": link} when the boss's source is its poe2db page: the Boss Ledger's link."""
    u = str(i.get("source") or "")
    return {"page": u} if u.startswith("https://poe2db.tw/") else {}


def new_areas(src, areas):
    """Map areas in the game files with a boss monster that tools/bossdata_src.json doesn't list: the 1.0 pass.
    -> [(area id, area name, [boss monster ids])]. with_new_areas names their bosses."""
    known = {i for e in (src.get("maps") or {}).values() for i in e.get("ids") or []} | set(src.get("not_bosses") or [])
    out = []
    for k, v in sorted((areas or {}).items()):
        if not isinstance(v, dict) or not k.startswith("Map") or k in known:
            continue
        ids = [b for b in v.get("bosses") or [] if isinstance(b, str) and "/NPC/" not in b]
        if ids:
            out.append((k, str(v.get("name") or k), ids))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("repoe", help="RePoE's poe2/data folder")
    ap.add_argument("--log", help="a Client.txt, to find the speakers of bosses heard in it")
    ap.add_argument("--out", default=repo_file(ROOT, "bossdata.json"))
    a = ap.parse_args(argv)
    src = read(SRC)
    audio = read(os.path.join(a.repoe, "audio.json"))
    if not isinstance(src, dict) or not isinstance(audio, dict):
        print("build_bossdata: missing tools/bossdata_src.json or audio.json")
        return 1
    if a.log:
        _i, _n, by_text = lines_by_speaker(audio)
        bosses = {b for e in src.get("maps", {}).values() for b in e.get("bosses", [])}
        found = speakers_from_log(a.log, bosses, by_text)
        sp = src.setdefault("speakers", {})
        new = [b for b in found if b not in sp]
        for b in new:                                 # adds only: a speaker set by hand stays
            sp[b] = {"ids": found[b], "from": "lines in a Client.txt"}
        with open(SRC, "w", encoding="utf-8") as f:
            json.dump(src, f, indent=1, ensure_ascii=False)
        print(f"build_bossdata: {len(new)} new speakers from the log: {', '.join(new) or 'none'}")
    areas = read(os.path.join(a.repoe, "world_areas.json"), {}) or {}
    data = build(src, audio, areas, map_kinds())
    for k, name, ids in with_new_areas(src, areas, {})[1]:
        print(f"NEW area with a boss no one has named: {name} ({k}): {', '.join(ids)}. Add each id to "
              f"\"monsters\" in bossdata_src.json")
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    n = len({b for e in data["maps"].values() for b in e["bosses"]})
    print(f"build_bossdata: {n} bosses, {len(data['voice'])} speak, "
          f"{sum(1 for v in data['voice'].values() if v['death'])} with a death line")
    return 0


if __name__ == "__main__":
    sys.exit(main())
