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


def trade_stats():
    """The trade site's mod list, made from the game data the app ships (as the tests do), so mods resolve offline."""
    from soe2 import gamedata as GD
    groups = {}
    for st in GD.load()["stats"]:
        for grp, ids in (st.get("trade") or {}).items():
            for i in ids[:1]:
                groups.setdefault(grp, {})[i] = {"id": i, "text": st["ref"], "type": grp}
    return {"result": [{"id": g, "label": g.title(), "entries": list(e.values())} for g, e in groups.items()]}


RING_MODS = [["+95 to maximum Life", "+60 to maximum Mana", "+32% to Fire Resistance", "+22% to Lightning Resistance"],
             ["+88 to maximum Life", "+38% to Fire Resistance", "+25% to Cold Resistance"],
             ["+91 to maximum Life", "+57 to maximum Mana", "+29% to Lightning Resistance"],
             ["+79 to maximum Life", "+34% to Fire Resistance", "+30% to Lightning Resistance", "+12% to Chaos Resistance"],
             ["+97 to maximum Life", "+61 to maximum Mana", "+18% to Cold Resistance"]]
# Three sets of asking prices, taken in turn, so items priced one after another differ.
PRICE_SETS = [[(1, "divine"), (1, "divine"), (95, "exalted"), (2, "divine"), (2, "divine"), (120, "exalted"),
               (3, "divine"), (3, "divine"), (4, "divine"), (5, "divine")],
              [(18, "exalted"), (20, "exalted"), (22, "exalted"), (25, "exalted"), (25, "exalted"), (30, "exalted"),
               (35, "exalted"), (40, "exalted"), (45, "exalted"), (50, "exalted")],
              [(6, "divine"), (7, "divine"), (7, "divine"), (8, "divine"), (9, "divine"), (10, "divine"),
               (12, "divine"), (12, "divine"), (15, "divine"), (18, "divine")]]


def trade_fetch(prices, k=0):
    """Ten made-up listings for a rare Sapphire Ring, cheapest first. Seller names are made up."""
    out = []
    for i, (amt, cur) in enumerate(prices):
        out.append({"id": f"demo{k}{i:02d}", "listing": {
            "indexed": f"@ago:{3600 * (i + 1) + 600 * i}@", "account": {"name": NAMES[i % len(NAMES)]},
            "price": {"type": "~price", "amount": amt, "currency": cur}},
            "item": {"name": ["Doom", "Storm", "Rune", "Pain", "Grim"][i % 5] + " " + ["Loop", "Band", "Coil"][i % 3],
                     "typeLine": "Sapphire Ring", "baseType": "Sapphire Ring", "rarity": "Rare", "frameType": 2,
                     "ilvl": 78 + i % 6, "identified": True, "implicitMods": ["+18% to Cold Resistance"],
                     "explicitMods": RING_MODS[i % len(RING_MODS)]}})
    return {"result": out}


def trade_search(k=0):
    return {"id": f"demoquery{k}", "complexity": 6, "result": [f"demo{k}{i:02d}" for i in range(10)], "total": 10}


def strats():
    """Five sample strats by made-up authors, as the board lists them."""
    rows = [("Breach in T15 maps", "Breach", "Steady", 2, (8, 15), (6, 12)),
            ("Ritual and Abyss, alch and go", "Ritual", "Chill", 1, (2, 5), (3, 7)),
            ("Delirium splinters", "Delirium", "Busy", 3, (15, 25), (8, 18)),
            ("Expedition logbooks", "Expedition", "Steady", 2, (5, 10), (4, 9)),
            ("Abyss depths", "Abyss", "Frantic", 3, (10, 20), (9, 20))]
    posts = []
    for i, (name, typ, clicks, tpc, cost, prof) in enumerate(rows):
        data = {"id": f"board-{i + 1}", "name": name, "author": NAMES[(i + 3) % len(NAMES)],
                "updated": time.strftime("%Y-%m-%d", time.gmtime(NOW - i * DAY)), "patch": "0.4", "league": LEAGUE,
                "category": "Mapping", "type": typ, "summary": f"Sample strat for demo mode: {typ} in maps.",
                "thoughts_per_click": tpc, "clicks_per_hour": clicks, "tags": [typ, "Juiced maps"],
                "waystone_tiers": {"min": 14, "max": 16}, "est_cost": {"amount": cost[0], "unit": "div"},
                "est_profit": {"low": prof[0], "high": prof[1], "unit": "div"},
                "steps": ["Run the map with the mechanic.", "Sell the loot."], "loot": ["Divine Orb", "Exalted Orb"]}
        posts.append({"id": i + 1, "kind": "strat", "data": data, "score": 40 - i * 7, "created": NOW - i * DAY,
                      "updated": NOW - i * DAY, "promoted": i == 0, "hidden": False, "author": {"name": data["author"]},
                      "voted": False, "mine": False, "based_on": None, "pending": 0})
    return {"posts": posts, "total": len(posts)}


def routes():
    """Every web request demo mode answers; anything else fails as offline."""
    return [
        {"method": "GET", "url": r"soe2-board.*/lb\?(?!.*key=)", "file": "lb_keys.json"},
        {"method": "GET", "url": r"soe2-board.*/lb\?.*key=", "file": "lb_rows.json"},
        {"method": "GET", "url": r"raw\.githubusercontent\.com/.*/moneymakers\.json", "file": "moneymakers.json"},
        {"method": "GET", "url": r"soe2-board.*/posts\?.*kind=one", "json": {"posts": [], "total": 0}},
        {"method": "GET", "url": r"soe2-board.*/posts", "file": "posts.json"},
        {"method": "GET", "url": r"pathofexile\.com/api/trade2/data/stats", "file": "trade_stats.json"},
        {"method": "GET", "url": r"pathofexile\.com/api/trade2/data/leagues",
         "json": {"result": [{"id": LEAGUE, "realm": "poe2", "text": LEAGUE}]}},
        {"method": "POST", "url": r"pathofexile\.com/api/trade2/search/",
         "files": [f"trade_search_{i}.json" for i in range(len(PRICE_SETS))]},
        {"method": "GET", "url": r"pathofexile\.com/api/trade2/fetch/",
         "files": [f"trade_fetch_{i}.json" for i in range(len(PRICE_SETS))]},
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
    write("net/trade_stats.json", trade_stats())
    for i, prices in enumerate(PRICE_SETS):
        write(f"net/trade_search_{i}.json", trade_search(i))
        write(f"net/trade_fetch_{i}.json", trade_fetch(prices, i))
    write("net/posts.json", strats())
    import shutil
    shutil.copy(os.path.join(ROOT, "moneymakers.json"), os.path.join(OUT, "net", "moneymakers.json"))
    print("demo pack written:", OUT)


if __name__ == "__main__":
    sys.path.insert(0, ROOT)
    main()
