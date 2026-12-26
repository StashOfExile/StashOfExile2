"""The trade site's address for an item with your picks in it (?q=). It opens in your browser: the app sends nothing."""
import json
from urllib.parse import quote

PAGE = "https://www.pathofexile.com/trade2/search/poe2"
LONGEST = 2000                     # Windows opens no longer address


def url(league, query):
    body = json.dumps({"query": query, "sort": {"price": "asc"}}, separators=(",", ":"))
    return f"{PAGE}/{quote(league)}?q=" + quote(body, safe="{}[]:,.")


def of(engine, rec, league):
    """-> (the address, how many mods were left out to fit in it). Always an address: with nothing to put in it, the
    trade site's own first page. The mods the site doesn't list are in rec["left_out"]."""
    from .. import buglog
    if not league:
        return PAGE, 0
    try:
        query = engine.query_of(rec)
    except Exception:
        buglog.caught()
        query = None
    if not query:
        return f"{PAGE}/{quote(league)}", 0
    got, left = url(league, query), 0
    while len(got) > LONGEST:
        group = next((g for g in reversed(query.get("stats") or []) if g.get("filters")), None)
        if group is None:
            return f"{PAGE}/{quote(league)}", left
        if group.get("type") == "count" and (group.get("value") or {}).get("min") == 1:
            query["stats"].remove(group)                       # one mod under all its ids
        else:
            group["filters"].pop()
        left += 1
        got = url(league, query)
    return got, left
