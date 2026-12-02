"""Make demo-pack/ for demo mode (soe2/demo.py): sample data and canned web answers, every name made up.

Run from the app folder: py tools/make_demo_pack.py. Writes demo-pack/data (the data folder demo mode copies) and
demo-pack/net (routes.json and the answers it points at). Dates are written relative to now; demo mode moves them
to the day it starts (demo.freshen).
"""
import json
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "demo-pack")
DAY = 86400
LEAGUE = "Standard"
NOW = int(time.time())
RNG = random.Random(341)

# Made-up account names for listings and leaderboards. None is a real player's.
NAMES = ["Ashen_Wanderer", "QuietLantern", "MireStrider", "Velvet_Cartographer", "OrbOfPatience", "TidecallerVex",
         "Hollow_Bram", "SaltAndSigil", "LastLightLira", "CinderPilgrim", "Mossback_Oren", "GlassMarrow"]
MAPS = ["Savannah", "Hidden Grotto", "Burial Bog", "Forge", "Sandspit", "Steaming Springs", "Willow", "Lofty Summit"]
CLASSES = ["Monk", "Ranger", "Sorceress", "Warrior", "Mercenary", "Witch"]


def write(rel, data, jsonl=False):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        if jsonl:
            f.writelines(json.dumps(r) + "\n" for r in data)
        else:
            json.dump(data, f, indent=1)


def settings():
    # (the start-up questions are marked answered, sharing and error reports off: nothing covers the shots)
    return {"league": LEAGUE, "pc_popup": True, "pc_card_layout": "compact", "features_asked": "done",
            "share_asked": True, "error_asked": True, "error_reports": False, "lb_name_asked": True,
            "dash_usage_asked": True, "dash_share_asked": True, "drawer": {"first_run_done": True, "shape": "full"}}


# Sample prices in divines (poe.ninja's primary currency). Round numbers for the shots, not a market report.
PRICES = {"divine": 1.0, "exalted": 0.0125, "chaos": 0.031, "regal": 0.0042, "vaal": 0.0065, "annul": 0.09,
          "alch": 0.0021, "greater-jewellers-orb": 0.05, "lesser-jewellers-orb": 0.006, "wisdom": 0.0002}


def ninja():
    with open(os.path.join(ROOT, "tests", "fixtures", "ninja_parts.json"), encoding="utf-8") as f:
        parts = json.load(f)
    cur = parts["Currency"]
    cur["lines"] = [[i, n, PRICES.get(i, v), c] for i, n, v, c in cur["lines"]]
    from soe2.wealth import PRICES_VERSION
    return {"v": PRICES_VERSION, "league": LEAGUE, "src": LEAGUE, "ts": NOW - 600, "parts": parts, "etags": {}}


HOLD = {"Divine Orb": 38, "Exalted Orb": 412, "Chaos Orb": 96, "Regal Orb": 55, "Vaal Orb": 31,
        "Orb of Annulment": 7, "Orb of Alchemy": 140, "Greater Jeweller's Orb": 12}


def wealth():
    holdings = {n: {"qty": q, "cls": "Currency", "ts": NOW - 3600, "src": "count"} for n, q in HOLD.items()}
    snaps, total = [], 21.0
    for d in range(30, -1, -1):
        total = max(5.0, total + RNG.uniform(-0.8, 1.6))
        snaps.append({"ts": NOW - d * DAY, "league": LEAGUE, "total": round(total, 2), "by_tab": {},
                      "by_cat": {"currency": round(total, 2)}, "n": len(HOLD), "priced": len(HOLD), "why": "counted"})
    return {"tabs": [], "items": {}, "snapshots": snaps, "results": {}, "last_sync": 0, "rare_prices": {},
            "holdings": holdings}


LOOT = [("Exalted Orb", 0.012), ("Chaos Orb", 0.03), ("Regal Orb", 0.004), ("Vaal Orb", 0.006),
        ("Orb of Alchemy", 0.002), ("Divine Orb", 1.0)]


def map_runs():
    out = []
    for i in range(60):
        t = NOW - (60 - i) * 3 * 3600 + RNG.randint(0, 1800)
        rows = []
        for name, each in LOOT:
            got = RNG.choice([0, 0, 1, 2, 3, 5]) if name != "Divine Orb" else RNG.choice([0] * 9 + [1])
            if got:
                b = RNG.randint(0, 40)
                rows.append([name, b, b + got, each])
        div = round(sum((a - b) * e for _n, b, a, e in rows), 3)
        out.append({"t": t, "map": RNG.choice(MAPS), "secs": RNG.randint(140, 420), "div": div, "unknown": 0,
                    "rows": rows})
    return out


def lb_keys():
    keys = [{"key": m, "players": RNG.randint(4, 40), "best": RNG.randint(60, 140)} for m in MAPS]
    return {"keys": keys, "classes": CLASSES, "leagues": [LEAGUE], "league_players": {LEAGUE: len(NAMES)}}


def lb_rows():
    rows, secs = [], 70
    for i, n in enumerate(NAMES):
        secs += RNG.randint(2, 14)
        rows.append({"id": 1000 + i, "name": n, "secs": secs, "cls": RNG.choice(CLASSES), "league": LEAGUE,
                     "level": RNG.randint(88, 97), "deaths": 0, "at": (NOW - RNG.randint(0, 9) * DAY) // DAY * DAY,
                     "rank_in_player": 1, "mine": i == 4, "hidden": False})
    return {"rows": rows}


def routes():
    """Every web request demo mode answers; anything else fails as offline."""
    return [
        {"method": "GET", "url": r"soe2-board.*/lb\?(?!.*key=)", "file": "lb_keys.json"},
        {"method": "GET", "url": r"soe2-board.*/lb\?.*key=", "file": "lb_rows.json"},
        {"method": "GET", "url": r"raw\.githubusercontent\.com/.*/moneymakers\.json", "file": "moneymakers.json"},
    ]


def main():
    write("data/pack.json", {"made": NOW, "note": "Demo mode sample data. Every name is made up."})
    write("data/settings.json", settings())
    write("data/wealth.json", wealth())
    write("data/wealth_prices.json", ninja())
    write("data/map_profit.jsonl", map_runs(), jsonl=True)
    write("net/lb_keys.json", lb_keys())
    write("net/lb_rows.json", lb_rows())
    write("net/routes.json", routes())
    import shutil
    shutil.copy(os.path.join(ROOT, "moneymakers.json"), os.path.join(OUT, "net", "moneymakers.json"))
    print("demo pack written:", OUT)


if __name__ == "__main__":
    sys.path.insert(0, ROOT)
    main()
