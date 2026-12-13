"""New strat's numbered parts, the Loot to sell choices and the money a strat's author types in. No UI code here.

PARTS is the one list of New strat's parts, in page order. A part's key names the methods that draw it and its
Parts line in soe2/stratnew.py, _nw_part_<key> and _nw_line_<key>. A new mechanic's part is one more entry here
and those two methods.

The author's own numbers keep the fields strats have always had, so every board takes them: est_profit, the
Profit Per Hour, and est_cost, the cost of one run, used when no waystone, tablet or fragment has a price."""

PARTS = (
    {"key": "what", "title": "What you farm"},
    {"key": "device", "title": "In your map device"},
    {"key": "masters", "title": "Atlas master"},
    {"key": "trees", "title": "Atlas Tree"},
    {"key": "how", "title": "How it goes"},
    {"key": "notes", "title": "Notes"},
    {"key": "cost", "title": "Cost per run"},
)

UNITS = ("div", "ex", "chaos")              # the units a strat's own numbers keep; others become divines
LOOT_SKIP = ("QuestItem",)                  # game data kinds that never sell on the Currency Exchange


def part_keys():
    return [p["key"] for p in PARTS]


def exchange_names(currency):
    """The Currency Exchange items the app knows, A to Z: every game data currency entry with a trade id.
    currency: gamedata's {"name": {"trade": id, "category": kind}}."""
    out = {str(name).strip() for name, v in (currency or {}).items()
           if isinstance(v, dict) and v.get("trade") and v.get("category") not in LOOT_SKIP and str(name).strip()}
    return sorted(out, key=str.lower)


def money_field(est, div_of):
    """A typed price {"amount", "unit"} -> what a strat keeps: the same in div, ex or chaos; another currency turned
    into divines by div_of; None when there is no number or no rate."""
    if not isinstance(est, dict) or not isinstance(est.get("amount"), (int, float)) or isinstance(est["amount"], bool):
        return None
    if est["amount"] < 0:
        return None
    unit = est.get("unit", "div")
    if unit in UNITS:
        return {"amount": est["amount"], "unit": unit}
    v = div_of(est)
    return {"amount": round(v, 3), "unit": "div"} if isinstance(v, (int, float)) else None


def tracked(strat, mine=None):
    """Has anyone tracked runs for this strat: your Strat Tracker runs, or the author's Strat Tracker numbers."""
    if (mine or {}).get("per_hour") is not None:
        return True
    lg = (strat or {}).get("ledger")
    return isinstance(lg, dict) and isinstance(lg.get("div_per_hour"), (int, float))


def profit_verified(strat, mine=None):
    """The Profit Per Hour shown is backed by tracked runs. A number the author typed with no runs is not."""
    return tracked(strat, mine)
