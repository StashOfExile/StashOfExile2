"""A strat's full cost: what the waystones, tablets and fragments cost for every use of its longest-lasting item.
No UI code here.

A tablet with 10 uses and one waystone a map make 10 maps: 10 waystones and 1 tablet. An item that lasts fewer maps
is bought again until it covers them all. Prices come from the caller, so this module fetches nothing."""
import math


def _num(v, low):
    """A whole number at least low, or low when v is not one."""
    if isinstance(v, bool):
        return low
    try:
        return max(low, int(v))
    except (TypeError, ValueError):
        return low


def _label(it):
    kind = it.get("kind")
    base = str(it.get("base") or "").strip()
    if kind == "tablet":
        mech = base.replace(" Tablet", "").strip()
        return f"{mech} tablet" if mech and mech != "Tablet" else "tablet"
    if kind == "fragment":
        return base or "fragment"
    return str(kind or it.get("name") or "item")


def _short(v):
    a = abs(v)
    t = f"{v:.0f}" if a >= 10 else f"{v:.1f}" if a >= 1 else f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t


def full_cost(items, price_of):
    """items: a strat's "items". price_of: item -> (divines or None, True when the price is poe.ninja's), the shape
    of moneymakers.item_price. -> {"value", "uses", "how"}, or None when no priced item lasts more than one map,
    since Cost per map then says the same."""
    priced, ninja = [], False
    for it in items or []:
        if not isinstance(it, dict):
            continue
        p, from_ninja = price_of(it)
        if not isinstance(p, (int, float)) or isinstance(p, bool) or p < 0:
            continue
        ninja = ninja or bool(from_ninja)
        priced.append((it, float(p), _num(it.get("count"), 1), _num(it.get("lasts"), 1)))
    uses = max((lasts for _, _, _, lasts in priced), default=1)
    if uses <= 1:
        return None
    total, parts = 0.0, []
    for it, p, n, lasts in priced:
        buys = n * math.ceil(uses / lasts)
        total += p * buys
        lab = _label(it)
        word = lab + "s" if buys > 1 and (lab.endswith("tablet") or lab == "waystone") else lab
        parts.append((f"{buys} {word}" if buys > 1 else word[:1].upper() + word[1:]) + f" {_short(p)}")
    how = ", the author's prices; fragments at poe.ninja's price." if ninja else ", the author's prices."
    return {"value": total, "uses": uses, "how": f"{uses} uses: " + " + ".join(parts) + how}
