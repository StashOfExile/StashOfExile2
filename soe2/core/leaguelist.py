"""A95, Worm, 19 Dec 2026 ("1 yes, 2 yes, add the fallback"): new leagues come from poe.ninja's league list, so a new
league needs no line in the code and no release. No window code and no requests here; soe2/online/leaguefetch.py
fetches the list.

moneymakers.LEAGUE_HISTORY keeps the leagues the app shipped knowing, with their real start dates. poe.ninja's list
gives names only, so a league it adds gets the day the app first saw it as its start, and the newest game version
no earlier league names. When the list can't be had, the app keeps the last one it saved.

  live(names)                         -> the challenge leagues in a list: no Hardcore, Standard or Early Access
  learn(saved, names, today, newest)  -> the saved list with any league new to it added
  history(base, saved)                -> base and the learned leagues, in LEAGUE_HISTORY's shape, newest last
"""

_PERMANENT = {"standard", "hardcore", "early access"}


def live(names):
    out = []
    for n in names or []:
        n = str(n or "").strip()
        low = n.lower()
        if not n or low in _PERMANENT or low.startswith(("hc ", "hardcore ", "ssf ", "solo self-found ")):
            continue
        if n not in out:
            out.append(n)
    return out


def patch_line(version):
    """"1.0.0.2.4" -> "1.0"; the patch line a league's game version covers."""
    parts = str(version or "").split(".")
    return ".".join(parts[:2]) if len(parts) >= 2 else ""


def _claimed(base, saved):
    out = {patch_line(gv) for _lg, gv, *_r in base}
    out |= {patch_line(x.get("version")) for x in saved if x.get("version")}
    return out


def learn(saved, names, today, newest, base=()):
    """saved: [{"name", "first_seen", "version"}]. A league in names that neither base nor saved knows is added,
    first seen today. A learned league with no game version yet takes the newest one no league names."""
    known = {lg for lg, *_r in base}
    out = [dict(x) for x in (saved or []) if isinstance(x, dict) and x.get("name")]
    have = {x["name"] for x in out}
    for n in live(names):
        if n not in known and n not in have:
            out.append({"name": n, "first_seen": str(today), "version": ""})
            have.add(n)
    nb = patch_line(newest)
    for x in out:
        if not x.get("version") and nb and nb not in _claimed(base, out):
            x["version"] = nb + ".0"
    return out


def history(base, saved):
    """LEAGUE_HISTORY's rows, then each learned league with a game version, newest last."""
    rows = list(base)
    known = {lg for lg, *_r in rows}
    for x in saved or []:
        if isinstance(x, dict) and x.get("name") and x.get("version") and x["name"] not in known:
            rows.append((x["name"], x["version"], x["name"], x.get("first_seen", ""), ""))
            known.add(x["name"])
    return tuple(rows)
