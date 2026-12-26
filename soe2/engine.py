"""The background thread that does all network work, one request at a time.

Part of StashOfExile2. Split out of the single-file app in 1.37 (see the launcher's VERSION HISTORY)."""

import copy
import json
import os
import queue
import re
import statistics
import threading
import time
from . import buglog
from .core import searchforms, searchwhy
from .config import BASE, load_json, P, save_json, SETTINGS
from .util import mmss
from .net import call, STATUS, RateLimited, Refused
from .rates import RATES
from .mods import DUPS, OPTS, find_stat, norm, pretty, strip_markup, unmatched_text, vfilter
from . import gear, waystone
from .gear import only_source
from .trade import (FEW,
    _flt, as_base, build_sidtext, current_opts, estimate, fetch_rich, listing_rules, mod_impact, search_ids,
    unconvertible,
    uses_filter, verify_listings, collapse_sellers, more_ids, MIN_SELLERS,
)
from .searchopts_page import default_opts
from .market import MARKET, Market
from .pricefmt import confidence, fmt_div, fmt_price


def spread_of(stages, league):
    """How far apart the cheapest listings are, per search (2.3.0). Before, the cheapest 5 of SEVERAL different
    searches were thrown together - a stricter and a looser search naturally differ - and one price-fixer listing
    (1 chaos among 2-divine listings) was enough, so many jewels and tablets came out as "check by hand".
    Now each search is measured on its own, after leaving out listings far below the rest (under a fifth of their
    median) or far above them (over five times it: a jewel with better extra mods, or a "make me an offer" price).
    -> (largest ratio, cheapest kept (amount, currency), most expensive kept) or (None, None, None)."""
    worst = (None, None, None)
    for st in stages:
        vals = []
        for amt, cur in (st.get("prices") or [])[:5]:
            d = RATES.to_div(amt, cur, league)
            if d is not None and d > 0:
                vals.append((d, (amt, cur)))
        if len(vals) < 2:
            continue
        med = statistics.median(v for v, _ in vals)
        kept = [v for v in vals if med / 5 <= v[0] <= med * 5]
        if len(kept) < 2:
            kept = vals                                    # e.g. two listings, 1 chaos and 30 divine: say so
        lo, hi = min(kept), max(kept)
        r = hi[0] / lo[0]
        if worst[0] is None or r > worst[0]:
            worst = (r, lo[1], hi[1])
    return worst


# ------------------------------------------------------------------ background engine


def fewer_offer(rec, ticked):
    """3.0.6 (every price check should offer a way to broaden the search, as bases do): an item that found too few ->
    the Broaden Search step that searches without one mod, or None (fewer
    than two mods ticked). Which one: the lowest-rated ticked mod (your Rate letter, S best ... D; an unrated mod
    counts as C), the last on the card on a tie; a total (pseudo, DPS, defences) goes last."""
    from .ratemods import current, key_for
    from .mods import TIER_ORDER, tier_rank
    from .trade import ov_key
    # 3.3.0 owner (a Megalomaniac broadened down to "any Megalomaniac", 1 chaos): a mod that decides what the item
    # is - which passive a Megalomaniac allocates, a unique's choice - is never the one dropped
    mods = [m for m in ticked if m.get("sid") and not str(m["sid"]).startswith(("equip:", "map:"))
            and not (m.get("option") is not None and m.get("auto") == "high")]
    if len(ticked) < 2 or not mods:
        return None

    def rank(i_m):
        i, m = i_m
        if m.get("group") in ("total", "pseudo") or m.get("kind") == "Total":
            return (-1, i)
        k = key_for(rec, m)
        g = current([k]) if k else None
        from .mods import drop_rank                    # (the worse roll goes first: drop_rank)
        return (*drop_rank(tier_rank(g) if g in TIER_ORDER else tier_rank("C"), m), i)
    _i, worst = max(enumerate(mods), key=rank)
    shown = re.sub(r"\s+", " ", str(worst.get("shown") or worst.get("text") or "")).strip()
    return {"next": f"without {shown[:48]}", "drop": ov_key(worst), "text": worst.get("text")}

LOOSEN_STEPS = (10, 20)     # owner: loosen values and ranges first, before removing mods - 10%, then 20%


def _loose_val(v, pct, down):
    """One Min (down) or Max (up) moved pct% looser; whole numbers stay whole (a Min rounds down, a Max up)."""
    import math
    d = abs(v) * pct / 100.0
    out = v - d if down else v + d
    if float(v).is_integer():
        return float(math.floor(out) if down else math.ceil(out))
    return round(out, 2)


def loosen_vals(orig, pct):
    """{"min": .., "max": ..} -> the same, pct% looser (Min lower, Max higher)."""
    out = {}
    for k, v in (orig or {}).items():
        if k in ("min", "max") and v is not None:
            out[k] = _loose_val(float(v), pct, k == "min")
    return out


def _loosenable(m):
    """A ticked mod whose values Broaden Search may loosen: it has a number to search (not a choice, not an exact
    roll like Freedom of Faith's tribute), and you haven't typed your own since (a box you typed is yours)."""
    from .mods import vfilter
    if m.get("option") is not None or m.get("exact") or m.get("novalue"):
        return False
    if m.get("uval") is not None and m.get("uval") != m.get("loose_uval"):
        return False
    if m.get("pre_loose"):
        return True
    saved = m.pop("uval", None)
    try:
        f = vfilter(m) or {}
    finally:
        if saved is not None:
            m["uval"] = saved
    return any(f.get(k) not in (None, 0) for k in ("min", "max"))


def loosen_offer(rec, ticked):
    """3.0.6 (owner): Broaden Search's first steps for an item with mods - every ticked mod's values 10% looser, then
    20% (from your item's own values, not compounded); after that fewer_offer drops a mod. None when done or nothing
    has a number to loosen."""
    from .trade import ov_key
    lvl = int(rec.get("loosen") or 0)
    nxt = next((p for p in LOOSEN_STEPS if p > lvl), None)
    mods = [m for m in ticked if m.get("sid") and not str(m["sid"]).startswith(("equip:", "map:")) and _loosenable(m)]
    if nxt is None or not mods:
        return None
    return {"next": f"every value {nxt}% looser: Min lower, Max higher", "loosen": nxt,
            "mods": [ov_key(m) for m in mods]}


def apply_loosen(rec, offer):
    """Broaden Search's loosen step: each offered mod's boxes set pct% looser than its own values (they show in Min /
    Max, so you see what is searched). Returns how many mods changed."""
    from .mods import vfilter
    from .trade import ov_key
    keys, pct, n = set(offer.get("mods") or ()), int(offer["loosen"]), 0
    for m in (rec.get("item") or {}).get("mods") or []:
        if ov_key(m) not in keys:
            continue
        orig = m.get("pre_loose")
        if not orig:
            saved = m.pop("uval", None)
            try:
                orig = vfilter(m) or {}
            finally:
                if saved is not None:
                    m["uval"] = saved
            m["pre_loose"] = orig
        vals = loosen_vals(orig, pct)
        if vals:
            full = {"min": vals.get("min"), "max": vals.get("max")}
            m["uval"] = m["loose_uval"] = full
            n += 1
    rec["loosen"] = pct
    return n


def countable(mods):
    """The ticked mods a count search may do without one of: not a defence or DPS filter, and never a choice that decides
    what the item is, such as a Megalomaniac's passive."""
    return [m for m in mods if m.get("sid") and not str(m["sid"]).startswith(("equip:", "map:"))
            and not (m.get("option") is not None and m.get("auto") == "high")]


def count_offer(rec, ticked):
    """A158: Broaden Search's count search - all but one of the ticked mods, whichever they are. None under 3 mods, on a
    waystone, or once it is on. One press sends this one search (GGG ToS)."""
    n = len(countable(ticked))
    if n < 3 or rec.get("any_but") or not (rec.get("item") or {}).get("gear") or rec["item"].get("waystone"):
        return None
    return {"next": any_words(n), "count": 1}


def any_words(n):
    return f"any {n - 1} of your {n} mods"


def broaden_step(rec, ticked):
    """3.0.6: Broaden Search's next step for an item with mods - loosen the values (10%, then 20%), then (A158) any of them
    but one, then one mod fewer. With the count search on, a mod goes only while 3 are left: any 1 of 2 says nothing."""
    step = loosen_offer(rec, ticked) or count_offer(rec, ticked)
    if step or rec.get("any_but") and len(countable(ticked)) < 4:
        return step
    return fewer_offer(rec, ticked)


def pretty_line(m):
    return str(m.get("shown") or strip_markup(m.get("text") or ""))


def listed_offer(rec):
    """A109: Broaden Search's last step - listings from further back, the trade site's next Listed choice. None at
    its longest window, or on Any Time."""
    from .trade import LISTED_CHOICES, LISTED_HOURS, listed_default
    now = (rec.get("opts") or {}).get("listed") or listed_default()
    h = LISTED_HOURS.get(now)
    if h is None:
        return None
    nxt = min(((v, LISTED_HOURS[v]) for _w, v in LISTED_CHOICES if LISTED_HOURS.get(v) and LISTED_HOURS[v] > h),
              key=lambda x: x[1], default=None)
    if nxt is None:
        return None
    word = next(w for w, v in LISTED_CHOICES if v == nxt[0])
    return {"next": f"listings {word.lower()}", "listed": nxt[0]}


def broaden_any(rec, ticked):
    """Every price check's next Broaden Search step: looser values, one mod fewer, then further back in time."""
    return broaden_step(rec, ticked) or listed_offer(rec)


def pick_choices(item):
    """B-10, Pale Sovereign's Demand: the trade site lists each affinity as one choice of a stat, "stat_1867001943|3".
    Which ones a unique has sets its price, so each is searched, like a Mageblood's Legacies."""
    if item.get("rarity") != "Unique":
        return
    for m in item.get("mods") or ():
        choice = str(m.get("sid") or "").partition("|")[2]
        if choice and m.get("option") is None and m.get("value") is None and \
                m.get("kind") not in ("Implicit", "Rune", "Enchant"):      # (a timeless jewel's seed is a number)
            m.update(option=int(choice) if choice.isdigit() else choice, novalue=True, auto="high", covered=None,
                     note="which one it has decides the price - searched")


def comes_with_base(m):
    """B-7: a skill written with no level comes with the base (every trap weapon: Shrapnel Trap)."""
    return bool(m.get("skill") and not m.get("sid") and not re.search(r"\bLevel \d", m["text"]))


def low_only(rec):
    """B-7: a rare or magic item with mods the app itself leaves unticked, each low tier or one that rarely pays. Its
    price is its base's. Not in Bulk Pricing, and not when you unticked a mod yourself."""
    from .gear import AFFIX_KINDS
    from .trade import SINGLE_SRC, ov_key
    item, ov = rec["item"], rec.get("ov") or {}
    own = [m for m in item["mods"] if m.get("kind") in AFFIX_KINDS and not comes_with_base(m)]
    return bool(rec.get("src") in SINGLE_SRC and (item.get("search") or {}).get("type")
                and any(m.get("low_tier") for m in own)
                and all(m.get("auto") == "ignore" and ov_key(m) not in ov for m in own))


def one_stat_once(must, opt):
    """r237: mods that share a stat. A normal id counts every mod of its stat, crafted.stat_3917489142 only the
    crafted one. So beside their ticked total a normal mod adds nothing and is left out, and a crafted, desecrated
    or fractured one is searched on its own id. (B-2)"""
    ticked = must + opt
    totals = {i for m in ticked if m.get("same_stat") for i in m["ids"]}

    def flag(m):
        return next((f for f in ("crafted", "desecrated", "fractured") if f in (m.get("flags") or ())), None)
    plain = {i for m in ticked if not flag(m) and m.get("kind") != "Total" for i in m.get("ids") or ()}
    for lst in (must, opt):
        lst[:] = [m for m in lst if not m.get("joined")]    # (a mod's further lines: its first line is searched)
        for m in list(lst):
            ids = set(m.get("ids") or ())
            if m.get("same_stat") or not ids & (totals | plain):
                continue
            f = flag(m)
            own = [i for i in m.get("search_ids") or m.get("ids") or () if f and str(i).startswith(f + ".")]
            if own:
                m["search_ids"] = own[:1]
            elif ids & totals:
                lst.remove(m)


class Superseded(Exception):
    """(2.87.0) A Price Checks item's Search was pressed again: this pricing stops; the newer one runs."""


class Preempted(Exception):
    """(2.87.0) A Bulk Pricing item steps aside for a Price Checks item; it goes back in line."""

_LEARNED = {}


def _learned_id(text, table):
    """A60: a mod players' apps couldn't match, mapped by hand to a trade-site id in learnedmods.json, or None.
    The id counts only while it's in the trade list the app has now."""
    try:
        from .core import learnedmods as LM
        from .mods import norm
        if "data" not in _LEARNED:
            from .config import APP_DIR, RESOURCE_DIR
            from .core import datafiles                  # A118: data/ first, one list of places
            path = datafiles.path("learnedmods.json")
            _LEARNED["data"] = {}
            if path:
                with open(path, encoding="utf-8") as f:
                    _LEARNED["data"] = json.load(f)           # data only; a broken file is caught below
        if "ids" not in _LEARNED or _LEARNED.get("table") is not table:
            _LEARNED["ids"] = {sid for e in (table or {}).values() if isinstance(e, dict) for sid in e.values()}
            _LEARNED["table"] = table
        return LM.lookup(text, _LEARNED["data"], _LEARNED["ids"], norm)
    except Exception:
        buglog.caught()
        return None


def _game_data_id(text):
    """2.121.0: a mod the trade site's list didn't match -> the trade-site id the game data gives its wording, or None.
    (Gear already reads mods this way; tablets, jewels and waystones only used the trade site's list.)"""
    try:
        from . import gamedata
        stat, _neg = gamedata.stat_for(text)
        if not stat:
            return None
        tr = stat.get("trade") or {}
        ids = tr.get("explicit") or next(iter(tr.values()), [])
        return ids[0] if ids else None
    except Exception:
        buglog.caught()
        return None


BUILTIN_LEAGUES = ("Standard", "Hardcore")      # 3.4.0 owner: when the trade site's list can't be had
STATS_FRESH_S = 600                              # 1.0 launch: a refused search gets a new mod list at most this often
LEAGUE_KEEP_S = 3600                             # 1.0 launch: a saved league list is asked again at start after 1 hour


def fetch_leagues():
    """3.4.1: the trade site's league list, asked now (the league box was opened, its saved list over an hour old)
    -> [league ids] or [] (one try; the saved list stays)."""
    try:
        data = call("GET", BASE + "/data/leagues")
        ids = [l["id"] for l in data.get("result") or [] if l.get("id")]
        if ids:
            save_json("trade_leagues.json", data)
        return ids
    except Exception:
        return []


LIST_AGE = 2 * 3600                  # seconds: how old the trade site's mod list may be when a mod isn't on it

class Engine(threading.Thread):
    """One background thread does all network work. Lower priority number = sooner."""

    def __init__(self, records, ui_q):
        super().__init__(daemon=True)
        self.records, self.ui_q = records, ui_q
        self.jobs = queue.PriorityQueue()
        self.seq = 0
        self.table = None
        self.logged_unmatched = set()
        self.list_asked, self.no_net = 0.0, False
        self.paused = False
        self.rate_stopped = False                  # 3.0.7: paused by a 429 (a new Search goes on)
        self.lock = threading.Lock()

    def add(self, prio, *job):
        with self.lock:
            self.seq += 1
            self.jobs.put((prio, self.seq, job))
            if job and job[0] in self.ITEM_JOBS and len(job) > 1:    # 2.73.2: the newest copy is the one that runs
                old = self.latest.get((job[0], job[1]))
                self.latest[(job[0], job[1])] = (self.seq, prio, (old[2] if old else 0) + 1)   # (newest, prio, copies)

    # 2.73.2: one item's pricing can wait (pause) or jump the queue (price next / last)
    ITEM_JOBS = ("resolve", "price")

    @property
    def latest(self):
        d = self.__dict__.get("_latest")
        if d is None:
            d = self.__dict__["_latest"] = {}
        return d

    @property
    def held(self):
        d = self.__dict__.get("_held")
        if d is None:
            d = self.__dict__["_held"] = {}           # rid -> [(prio, job)] parked while paused
        return d

    def hold(self, rid):
        with self.lock:
            self.held.setdefault(rid, [])

    def unhold(self, rid):
        with self.lock:
            parked = self.held.pop(rid, None)
        for prio, job in parked or []:
            self.add(prio, *job)
        return parked is not None

    def bump(self, rid, prio):
        """Queue this item's waiting job again at `prio` (0: next, 90: last); its older copy is skipped."""
        with self.lock:
            parked = self.held.get(rid)
            if parked:
                self.held[rid] = [(prio, job) for _p, job in parked]
                return True
            mine = [(k, v) for k, v in self.latest.items() if k[1] == rid and v[0] > 0]
        if not mine:
            return False
        for (kind, _r), _v in mine:
            self.add(prio, kind, rid)
        return True

    def drain(self):
        """Drop every waiting item job, parked ones too -> their record ids. Other jobs stay in the queue."""
        rids, keep = set(), []
        with self.lock:
            while True:
                try:
                    prio, seq, job = self.jobs.get_nowait()
                except queue.Empty:
                    break
                if job and job[0] in self.ITEM_JOBS and len(job) > 1:
                    rids.add(job[1])
                else:
                    keep.append((prio, seq, job))
            for item in keep:
                self.jobs.put(item)
            for (_kind, rid) in list(self.latest):
                rids.add(rid)
            self.latest.clear()
            rids.update(self.held)
            self.held.clear()
        return rids

    def take(self, timeout=2):
        """The next job to run, or None (nothing waiting, an older copy of a moved job, or a paused item's job -
        parked until Resume). 2.73.2."""
        try:
            prio, seq, job = self.jobs.get(timeout=timeout)
        except queue.Empty:
            return None
        if job and job[0] in self.ITEM_JOBS and len(job) > 1:
            key = (job[0], job[1])
            with self.lock:
                newest = self.latest.get(key)
                if newest is not None:
                    left = newest[2] - 1                           # copies still in the queue
                    stale = newest[0] != seq
                    if left <= 0:
                        self.latest.pop(key, None)
                    else:                                          # seq 0: the newest one has left the queue
                        self.latest[key] = (0 if not stale else newest[0], newest[1], left)
                    if stale:
                        return None                                # an older copy (it was moved): skip it
                if job[1] in self.held:
                    self.held[job[1]].append((prio, job))          # paused: parked until Resume
                    return None
                self._running = job                                # (busy() sees it with no gap after the pop)
        return job

    def busy(self, rid):
        """This item's search is waiting in the queue or running now: another Search press for it does nothing
        (online/searchgate.py). A paused item's parked job doesn't count."""
        with self.lock:
            run = self.__dict__.get("_running")
            if run and len(run) > 1 and run[0] in self.ITEM_JOBS and run[1] == rid:
                return True
            return any(k[1] == rid and v[2] > 0 for k, v in self.latest.items())

    def run_one(self, job):
        self._running = job
        try:
            getattr(self, "do_" + job[0])(*job[1:])
        except RateLimited as e:                           # 3.0.7: stop - the person presses Resume / Search again
            self.paused = self.rate_stopped = True
            self.ui_q.put(("error", job[0], str(e), job[1] if len(job) > 1 else None))
            self.ui_q.put(("rate_stop", str(e)))
        except Exception as e:
            self.ui_q.put(("error", job[0], str(e), job[1] if len(job) > 1 else None))
        finally:
            self._running = None
        self.ui_q.put(("queue",))

    def run(self):
        while True:
            while self.paused:
                time.sleep(0.3)
            job = self.take()
            if job is None:
                continue
            self.run_one(job)

    # ---- jobs
    def _load_leagues(self):
        """The trade site's league list: once per start, kept on disk for 1 hour (3.0.7: the one automatic request
        at the start, like the other lists). One try: failing or a 429, the saved list, else BUILTIN_LEAGUES - never
        empty, so Setup and Settings always have a league to pick. leagues_listed: False when it is BUILTIN_LEAGUES,
        so nobody's league is set from it but a new install's, until the next start gets the real list."""
        got = self._load_leagues_once()
        self.leagues_listed = bool(got)
        return got or list(BUILTIN_LEAGUES)

    def _load_leagues_once(self):
        cache = P("trade_leagues.json")
        try:
            if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < LEAGUE_KEEP_S:
                data = load_json("trade_leagues.json", {})
                if data.get("result"):
                    return [l["id"] for l in data["result"]]
            data = call("GET", BASE + "/data/leagues")
            save_json("trade_leagues.json", data)
            return [l["id"] for l in data["result"]]
        except Exception:
            data = load_json("trade_leagues.json", {})
            try:
                return [l["id"] for l in data.get("result") or []]
            except Exception:
                return []

    def do_init(self):
        leagues = self._load_leagues()
        self.ui_q.put(("leagues", leagues))
        try:
            self.table = self._load_stats()
        except Exception as e:
            self.ui_q.put(("error", "init", f"Couldn't download the trade site's mod list ({e}). Check your internet.", None))
        self._load_static()
        self._load_items()
        self._load_filters()
        self.ui_q.put(("ready",))

    def _load_items(self):
        """2.121.0 (items pass): the trade site's list of every base type and unique, once a day like the mod list -
        bases and unique names newer than the game data (gamedata.set_trade_items). Never stops the app."""
        from . import gamedata as _gd
        try:
            cache = P(_gd.TRADE_ITEMS_FILE)
            if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < 86400:
                data = load_json(_gd.TRADE_ITEMS_FILE, {})
            else:
                STATUS("Downloading the trade site's item list...")
                data = call("GET", BASE + "/data/items")
                save_json(_gd.TRADE_ITEMS_FILE, data)
            _gd.set_trade_items(data)
        except Exception:
            buglog.caught()
            _gd.load_trade_items()

    def _load_filters(self):
        """Owner decision C: the trade site's own filter list (ids and names of every filter the item card offers),
        once a day like the mod list (trade.set_trade_filters). Never stops the app: without it every filter the
        app knows is offered."""
        from .trade import set_trade_filters
        try:
            cache = P("trade_filters.json")
            if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < 86400:
                data = load_json("trade_filters.json", {})
            else:
                data = call("GET", BASE + "/data/filters")
                save_json("trade_filters.json", data)
            set_trade_filters(data)
        except Exception:
            buglog.caught()
            if os.path.exists(P("trade_filters.json")):
                set_trade_filters(load_json("trade_filters.json", {}))

    def _load_static(self):
        """2.16.0: the trade site's static list (waystone tier pictures: pricecheck_page.waystone_tier_icons), once a
        day like the mod list. Never stops the app."""
        try:
            cache = P("trade_static.json")
            if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < 86400:
                data = load_json("trade_static.json", {})
            else:
                data = call("GET", BASE + "/data/static")
                save_json("trade_static.json", data)
        except Exception:
            buglog.caught()

    def _load_stats(self, force=False):
        cache = P("stats_cache.json")
        if not force and os.path.exists(cache) and os.path.exists(P("stats_dups.json")) and os.path.exists(P("stats_options.json")) \
                and time.time() - os.path.getmtime(cache) < 86400:
            DUPS.clear()
            DUPS.update(load_json("stats_dups.json", {}))
            OPTS.clear()
            OPTS.update(load_json("stats_options.json", {}))
            table = load_json("stats_cache.json", {})
            build_sidtext(table)
            return table
        STATUS("Downloading the trade site's mod list...")
        data = call("GET", BASE + "/data/stats")
        table, same, opts = {}, {}, {}
        for group in data["result"]:
            for e in group["entries"]:
                k = norm(e["text"])
                table.setdefault(k, {}).setdefault(group.get("id"), e["id"])
                same.setdefault((k, group.get("id")), []).append(e["id"])
                for o in ((e.get("option") or {}).get("options") or []):     # 2.74.1: "Legacy of #" -> "Legacy of Gold"
                    if "#" in e["text"] and o.get("text") is not None:
                        k2 = norm(e["text"].replace("#", str(o["text"]), 1))
                        table.setdefault(k2, {}).setdefault(group.get("id"), e["id"])
                        opts.setdefault(e["id"], {})[k2] = o.get("id")
        dups = {}
        for ids in same.values():
            if len(ids) > 1:
                for i in ids:
                    dups[i] = ids
        save_json("stats_cache.json", table)
        save_json("stats_dups.json", dups)
        save_json("stats_options.json", opts)
        DUPS.clear()
        DUPS.update(dups)
        OPTS.clear()
        OPTS.update(opts)
        build_sidtext(table)
        return table

    def do_resolve(self, rid):
        rec = self.records.get(rid)
        if not rec:
            return
        self.resolve_rec(rec)
        self.ui_q.put(("resolved", rid))
        self.add(0 if rec.get("src") in ("pc", "fav") else 2, "price", rid)     # 2.80.0: Price Checks jump the queue

    def resolve_rec(self, rec):
        """Match every mod of a record's item to its trade-site stat (2.0: also used for Wealth items)."""
        if self.table is None:
            self.table = self._load_stats()      # first attempt failed (no internet?) - try once more
        item = rec["item"]
        if item.get("gear"):                     # 1.41: gear mods were matched from the game-data library already
            from .gear import relink
            relink(item)                          # 2.79.0: what the library didn't know - the trade site's own list
            if any(self.unknown(m) for m in item["mods"]) and self.newer_list():
                relink(item)
            pick_choices(item)
            for m in item["mods"]:
                # r238: one with an id the site doesn't list was marked "not on the trade site" and never written down
                if self.unknown(m):
                    self.log_unmatched(m["text"], f"{item.get('name')} ({item.get('base')})")
                m["key"] = f"{item['base']}|{m['sid']}" if m.get("sid") else None
            rec["resolved"] = True
            return
        if any(not find_stat(m["text"], m["flags"], self.table)[0] and not _game_data_id(m["text"]) for m in item["mods"]):
            self.newer_list()
        for m in item["mods"]:
            m["sid"], m["group"], flipped, info = find_stat(m["text"], m["flags"], self.table, ranged=m["lo"] is not None)
            own = searchforms.own_wording(norm(m["text"]), searchforms.item_word(item), self.table.get)
            if own and (own.get("explicit") or m["group"] in own):     # B-13: "... on Kill (Jewel)" is another stat
                m["group"] = m["group"] if m["group"] in own else "explicit"      # than the gear's, and jewels had
                m["sid"], flipped, info = own[m["group"]], False, None             # the gear's
            if m["sid"] and m["group"] in searchforms.ADDED:           # (a fractured mod is listed as explicit too)
                m["ids"] = [m["sid"], "explicit." + m["sid"].split(".", 1)[1]]
            else:
                m["ids"] = [m["sid"]] if m["sid"] else []
            if not m["sid"]:                     # A60: a line players sent, mapped by hand
                lid = _learned_id(m["text"], self.table)
                if lid:
                    m["sid"], m["group"], flipped, info = lid, lid.split(".", 1)[0], False, "matched by a mapped line"
            if not m["sid"]:                     # 2.121.0 (unmatched_mods.txt: "#% chance to Daze on Hit" on a jewel):
                gid = _game_data_id(m["text"])   # the game data's wordings know it - their trade-site id
                if gid:
                    m["sid"], m["group"], flipped, info = gid, gid.split(".", 1)[0], False, "matched by the game data"
            m["ids"] = m["ids"] or ([m["sid"]] if m["sid"] else [])
            m["guess"], m["note"] = (None, info) if m["sid"] else (info, None)
            m["key"] = f"{item['base']}|{m['sid']}" if m["sid"] else None
            m["novalue"] = bool(m["sid"] and info and info.startswith("singular wording"))   # no number to filter on
            if flipped and m["value"] is not None:
                m["value"] = -m["value"]
                if m["lo"] is not None and m["hi"] is not None:
                    m["lo"], m["hi"] = -m["hi"], -m["lo"]
            if not m["sid"]:
                self.log_unmatched(m["text"], f"closest on trade site: {m['guess']}")
        from .core import legacy_mods
        legacy_mods.mark(item, SETTINGS.get("league"))
        rec["resolved"] = True

    @staticmethod
    def unknown(m):
        """A mod of gear the trade site's list doesn't have, as far as this PC's copy of the list goes."""
        from .gear import on_site
        return m["kind"] not in ("Total", "Rune") and not m.get("skill") and not (m.get("sid") and on_site(m))

    def newer_list(self):
        """Owner, 25 Dec 2026: before a mod is called "not on the trade site", the site's own mod list is asked for once
        more when this PC's copy is over LIST_AGE old. Only as part of the player's own price check. -> True when a
        newer list came."""
        try:
            if time.time() - max(os.path.getmtime(P("stats_cache.json")), self.list_asked) < LIST_AGE:
                return False
        except OSError:
            return False                             # (never downloaded: the ordinary download does it)
        from . import net
        st = net.LIMITER.state()
        if self.no_net or st["blocked"] > 0 or st["wait"] > 0:   # (as _stats_refresh: a list request would wait out a
            return False                                         # block, and the search would follow with no new press)
        self.list_asked = time.time()
        try:
            self.table = self._load_stats(force=True)
            return True
        except RateLimited:
            raise
        except Exception:                            # no internet: the copy stays, and is asked again in LIST_AGE
            buglog.caught()
            return False

    def log_unmatched(self, text, where):
        """A mod the trade site's list didn't match -> one line in unmatched_mods.txt, once per session.
        Headers, separators and empty lines are never written; a roll range is dropped first (mods.unmatched_text)."""
        t = unmatched_text(text)
        if not t or t in self.logged_unmatched:
            return
        self.logged_unmatched.add(t)
        try:
            with open(P("unmatched_mods.txt"), "a", encoding="utf-8") as f:
                f.write(f"{t}\t| {where}\n")
        except Exception:
            buglog.caught()

    # ---- 2.87.0 (feedback: single price checks take priority over bulk pricing; changing one and hitting search
    # again refreshes it, removes its own single searches and starts a new one): between
    # searches, a Bulk Pricing item steps aside (back in line) while a Price Checks item waits, and a Price Checks
    # item whose Search was pressed again stops - its newer search runs instead.
    URGENT = ("pc", "fav")

    def urgent_waiting(self):
        """A Price Checks / Favorites job really waiting in the queue (first in line, priority 0). 2.88.1: not "any
        such item marked queued" - a favorite that was never opened stays "queued" with no job, and Bulk Pricing then
        stepped aside forever (feedback: Ctrl+Alt+C did not work for bulk pricing)."""
        with self.lock:
            return any(v[0] > 0 and v[1] == 0 and self.records.get(k[1], {}).get("src") in self.URGENT
                       for k, v in self.latest.items())

    def _turn(self, rec):
        """Called before each search of an item's pricing."""
        cur = self.__dict__.get("_cur")
        if cur is not None and cur[0] is rec and rec.get("gen", 0) != cur[1]:
            raise Superseded()
        if rec.get("src") not in self.URGENT and self.urgent_waiting():
            raise Preempted()

    def do_price(self, rid):
        rec = self.records.get(rid)
        if not rec:
            return
        self._cur = (rec, rec.get("gen", 0))
        try:
            self.price_rec(rec, lambda: self.ui_q.put(("priced", rid)))
        except Superseded:
            pass                                          # its newer search is in the queue (first in line)
        except Preempted:                                 # a Price Checks item first; this one back in line
            rec["state"] = "queued"
            self.add(1 if rec.get("resolved") else 2, "price", rid)
            self.ui_q.put(("priced", rid))
        finally:
            self._cur = None

    def price_rec(self, rec, tell=lambda: None):
        """Price a record (its mods resolved first). tell() is called whenever its state changes.
        2.4.1: the item's own search filters (rec["opts"], set in the item panel) apply to every search for it."""
        from .trade import listing_rules, use_opts
        self._stats_refresh(rec)
        use_opts(rec.get("opts"))
        try:
            return self._price_rec(rec, tell)             # one press, one search: older listings are the Listed pick
        except Refused as e:
            if e.status == 400 and e.code == 2:           # GGG's code 2, an invalid query: a stat id the site
                self._stats_stale = True                  # dropped, or too many filters. Nothing is sent again now
            raise
        finally:
            use_opts(None)

    def query_of(self, rec):
        """What a Search would send for this item with your picks now, or None. Nothing is sent: it is for the
        browser link, so an item the app won't price, one with nothing ticked too, still opens on the trade site."""
        from .trade import built_by, use_opts
        r = dict(rec, item=copy.deepcopy(rec["item"]), src="pc", open_any=True)
        if rec.get("changed"):
            r.pop("any_but", None)                                   # (your picks changed: they count as they are)
        item = r["item"]
        if not rec.get("resolved") and self.table is not None:       # still in the queue: its mods have no ids yet
            self.no_net = True                                       # (the link never sends a request)
            try:
                self.resolve_rec(r)
            finally:
                self.no_net = False

        def build():
            if item.get("gear"):
                return self._price_gear(r, 0, 1)
            pick = [(m, i) for m, i in ((m, mod_impact(r, m)) for m in item["mods"]) if i != "ignore"]
            valid = self._valid_ids()
            r["left_out"] = [pretty_line(m) for m, _i in pick if searchforms.fit(m, item, valid) == searchforms.NONE]
            pick = [(m, i) for m, i in pick if m.get("search_ids")]
            extra = uses_filter(self.table, item.get("class") == "Tablet", item.get("uses"))[0]
            if not pick and item.get("class") == "Tablet":
                return self._price_tablet_base(r, extra, 0, 1)
            return self._price_item(r, pick, extra, 0, 1)
        use_opts(rec.get("opts"))
        try:
            return built_by(build)
        finally:
            use_opts(None)
            rec["left_out"] = r.get("left_out") or []

    def _stats_refresh(self, rec):
        """After a search refused with code 2, this Search press first downloads the trade site's mod list again,
        unless it is under STATS_FRESH_S old, and matches the item's mods to it. A stat the site no longer knows is
        then left out of the search with its note."""
        if not getattr(self, "_stats_stale", False):
            return
        from . import net
        st = net.LIMITER.state()
        if st["blocked"] > 0 or st["wait"] > 0:           # compliance review: a list request would wait out the
            return                                        # block and the search would follow with no new press
        self._stats_stale = False
        try:
            if time.time() - os.path.getmtime(P("stats_cache.json")) < STATS_FRESH_S:
                return
        except OSError:
            buglog.caught()                               # no saved list: download it
        try:
            self.table = self._load_stats(force=True)
        except RateLimited:
            raise
        except Exception:
            buglog.caught()                               # offline: the saved list stays, the search goes on
            return
        self.resolve_rec(rec)

    @staticmethod
    def _none_found(rec):
        """Priced, and no listing at all (not skipped, by hand, under the floor or an error)."""
        return (rec.get("state") == "done" and not rec.get("prices") and rec.get("est") is None
                and not (rec.get("total") or 0) and not rec.get("manual") and not rec.get("skip")
                and not rec.get("floor"))                  # ("floor": a record from before 2.125.5's removal)

    def _price_rec(self, rec, tell):
        item, league = rec["item"], SETTINGS["league"]
        if not league:
            rec.update(state="error", label="pick a league first", total=0, prices=[], est=None, qid=None)
            tell()
            return
        from .core import legacy_mods
        from .trade import GEAR_SINGLE, SINGLE_SRC, bulk_gear
        if not item.get("gear") and legacy_mods.mark(item, league) and rec.get("src") not in SINGLE_SRC:
            # Bulk Pricing: a jewel with a mod 1.0 removed, outside Standard, is not guessed at
            rec.update(state="done", total=0, prices=[], est=None, qid=None, manual=False, nomatch=False, stages=[],
                       partial=False, skip=True, thin=False, single_only=True, label=legacy_mods.UNKNOWN_BULK,
                       priced_at=time.time())
            tell()
            return
        if bulk_gear(rec):                       # Bulk Pricing: rare and unique gear goes to a single price check
            rec.update(state="done", total=0, prices=[], est=None, qid=None, manual=False, nomatch=False, stages=[],
                       partial=False, skip=True, thin=False, single_only=True, label=GEAR_SINGLE,
                       priced_at=time.time())
            tell()
            return
        rec.pop("single_only", None)             # (priced after all: a league switch, a rarity set to a base)
        rec["state"] = "pricing"
        tell()
        lost = [m for m in item["mods"] if m.get("skill") and not m.get("sid")
                and not comes_with_base(m)] if item.get("gear") else []
        if lost:                                 # 2.79.0: the skill sets the price - the base alone would mislead
            rec.update(state="done", total=0, prices=[], est=None, qid=None, manual=True, nomatch=False, stages=[],
                       manual_why=f"its skill ({lost[0]['skill']}) isn't on the trade site's list, and the price "
                                  "depends on it", label="check by hand", priced_at=time.time())
            tell()
            return
        if item.get("gear"):
            _status, _age, hours = listing_rules()
            out = self._price_gear(rec, hours, SETTINGS["min_results"])
            out.setdefault("model", "")
            rec.update(state="done", priced_at=time.time(), **out)
            tell()
            return
        impacts = [(m, mod_impact(rec, m)) for m in item["mods"]]
        valid = self._valid_ids()
        rec["left_out"] = [pretty_line(m) for m, i in impacts if i != "ignore" and
                           searchforms.fit(m, item, valid) == searchforms.NONE]
        ignored = sum(1 for m, i in impacts if i == "ignore" and not m.get("unknown"))
        searchable = [(m, i) for m, i in impacts if i != "ignore" and m.get("search_ids")]
        unmatched = len(rec["left_out"])
        note = f" · {ignored} low-impact mod{'s' if ignored != 1 else ''} ignored" if ignored else ""
        if not searchable and item.get("class") == "Tablet":
            # 3.0.6 (owner): every tablet gets a price - a white one, or one with nothing worth a mod search, is
            # searched by its base: same rarity, 10+ uses
            _status, _age, hours = listing_rules()
            extra, uses_note = uses_filter(self.table, True, item.get("uses"))
            out = self._price_tablet_base(rec, extra, hours, SETTINGS["min_results"])
            out.setdefault("model", "")
            self._scale_for_uses(item, out)
            label = out.pop("label")
            rec.update(state="done", label=label + note + uses_note, priced_at=time.time(), skip=False, **out)
            tell()
            return
        if not searchable and not rec.get("open_any"):
            low = bool(ignored) and not unmatched
            rec.update(state="done", total=0, prices=[], est=None, qid=None, partial=False, skip=low, thin=False,
                       nomatch=False, stages=[], priced_at=time.time(),
                       label="only low-impact mods - not worth a search" if low else "no searchable mods")
            tell()
            return
        # 2.125.5 (feedback: Skip cheap items added nothing or did not work): 2.96.0's Bulk Pricing floor
        # is gone - every item with a searchable mod is searched
        rec["skip"] = False
        _status, _age, hours = listing_rules()
        extra, uses_note = uses_filter(self.table, item["class"] == "Tablet", item.get("uses"))
        note += uses_note
        need = SETTINGS["min_results"]
        out = self._price_item(rec, searchable, extra, hours, need)
        out.setdefault("model", "")
        self._scale_for_uses(item, out)
        label = out.pop("label")
        if unmatched:
            label += f" · {unmatched} mod{'s' if unmatched != 1 else ''} not on the trade site"
            out["partial"] = True
        rec.update(state="done", label=label + note, priced_at=time.time(), **out)
        tell()

    def _price_item(self, rec, searchable, extra, hours, need):
        """Tablets and jewels, same flow:
             search 1: every affix that counts
             then, tablets: one search per prefix, each with ALL the suffixes (2+ prefixes needed)
                  jewels:  one search per affix left out (3+ affixes needed), the other affixes all kept
             price = plain average of the searches that found listings; none found = NO MATCH.
        A hybrid mod has several lines but is ONE affix."""
        item, league = rec["item"], SETTINGS["league"]
        groups, by = [], {}
        for pos, (m, imp) in enumerate(searchable):
            k = (m["kind"], m.get("mid", f"line{pos}"))
            if k not in by:
                by[k] = {"kind": m["kind"], "mods": [], "impact": imp}
                groups.append(by[k])
            by[k]["mods"].append(m)
            if imp == "high":
                by[k]["impact"] = "high"

        def worth(g):
            return max((MARKET.mod_median(item["base"], m.get("sid")) or 0) for m in g["mods"])

        def short(g):                                       # "#% increased Pack Size in Map" -> "Pack Size"
            t = re.sub(r"^[+\-#%\s]*(?:increased |reduced |more |less )?", "", pretty(g["mods"][0]["text"]), flags=re.I)
            return re.sub(r"\s+(?:found )?in Map$", "", t, flags=re.I)[:28]
        seen_sid, doubled = {}, []                          # one trade stat must not stand for two different mods:
        for g in groups:                                    # 2.3.0: search on it once (it used to stop the price check)
            keep = []
            for m in g["mods"]:
                other = seen_sid.setdefault(m["sid"], g)
                if other is not g:
                    doubled.append(pretty(m["text"]))
                else:
                    keep.append(m)
            g["mods"] = keep
        groups = [g for g in groups if g["mods"]]
        suffixes = [g for g in groups if g["kind"] == "Suffix"]
        prefixes = sorted([g for g in groups if g["kind"] != "Suffix"], key=lambda g: (g["impact"] != "high", -worth(g)))
        # 3.4.1 owner (compliance: one press, one search): exactly the ticked mods, one search. Too few listings:
        # the card offers Broaden Search, one search per click - nothing is dropped or retried by itself
        plan = [("all mods", suffixes + prefixes)]
        vals = {m["sid"]: m["value"] for g in groups for m in g["mods"] if m.get("sid")}
        mem = MARKET.lower_bound(item["base"], vals, SETTINGS.get("memory_hours", 24) or 24)
        filt_all = Market.filters_of([m for g in plan[0][1] for m in g["mods"]])
        # owner decision A: a flagged item (corrupted ...) is compared with listings that have the same flags; an
        # item without any: Corrupted / Fractured / Desecrated = Any, as before
        flags = set(item.get("flags") or ()) or None
        n_item_mods = len(item["mods"])
        # 2.125.6 (feedback): no shortcuts - every item is searched (1.21's "from memory" and 1.23's "from model"
        # skipped a search; both were off unless turned on in Settings, which few understood)
        stages, verify_tot = [], {"bad": 0, "unverifiable": False}
        for name, gs in plan:
            self._turn(rec)
            fs = [_flt(m) for m, _i in searchable]             # (two mods of one stat: search_ids adds them up)
            total, ids, qid = search_ids(league, item["base"], fs + extra, None, flags)
            st = self._stage(item["base"], name, gs, total, ids, qid, hours, league, verify_tot)
            stages.append(st)
        found = [s for s in stages if s["n"]]
        any_roll = False
        relaxed = None
        alone = None
        used = [s for s in stages if s["weight"]]
        if not found:
            return dict(label="no listings carry these mods - not priced", total=0, prices=[], est=None,
                        qid=stages[0]["qid"], partial=False, thin=False, nomatch=True, stages=stages,
                        conf="-", conf_why=[], memory=self._mem_text(mem))
        est = sum(s["est"] for s in used) / len(used) if used else None
        wide, ratio = False, None
        primary = found[0]
        thin = not any(s["n"] >= need for s in found)
        if relaxed:
            label = ("no listing has all these mods together - left out the "
                     + "; ".join(f"{t}-tier {', '.join(n)}" for t, n in relaxed)
                     + ", so it's a floor: those mods add to it")
        elif alone:
            label = (f"no listing has all these mods together - priced on {alone} alone, so it's a floor (the other "
                     f"mods add to it)")
        elif any_roll:
            label = ("nothing found at your rolls. Searched with ANY roll, so the price is a floor: a high roll can be worth more")
        elif len(stages) == 1:
            label = stages[0]["name"] + (" (enough listings, other searches skipped)" if len(plan) > 1 else "")
        else:
            label = f"average of {len(used)} of {len(stages)} searches: " + "  |  ".join(f"{s['name']} ({s['n']})" for s in used)
        if thin:
            label += " · few listings"
        skipped = sorted({c for s_ in stages for c in s_.get("unk", ())})
        if skipped:
            label += " · ⚠ listings priced in " + ", ".join(skipped) + " left out: no exchange rate"
        spread = SETTINGS.get("spread_warn") or 0
        rough = False
        if used:
            ratio, lo, hi = spread_of(used, league)
            if spread and ratio and ratio >= spread:          # 2.3.0: a rough price instead of no price
                label = (f"ROUGH PRICE: the listings that match range from {fmt_price(lo)} to {fmt_price(hi)}, so "
                         f"worth a look by hand · " + label)
                rough = True
        if doubled:
            label += " · " + ", ".join(doubled[:2]) + " is the same trade-site stat as another mod: searched as one total"
        conflict = bool(mem and est is not None and est < 0.5 * mem["floor"])
        if conflict:
            label += f" · ⚠ earlier searches for these mods found listings from {fmt_div(mem['floor'])}"
        model_txt, model_conflict = self._model_review(item, filt_all, n_item_mods, stages, need, any_roll, est, wide)
        conflict = conflict or model_conflict
        ages = [s_["age_h"] for s_ in used if s_.get("age_h") is not None]
        conf, why = confidence(max((s_["n"] for s_ in used), default=0), len(used) > 1 and not any_roll, any_roll, ratio,
                               verify_tot["unverifiable"], verify_tot["bad"], max(ages) if ages else None, conflict, skipped)
        if rough:
            conf = "Low"
            why = ["matching listings are priced far apart"] + [w for w in why if "apart" not in w]
        return dict(label=label, total=primary["total"], prices=primary["prices"], qid=primary["qid"], est=est,
                    partial=any_roll or bool(relaxed), thin=thin, nomatch=False, stages=stages, wide=wide, manual=wide,
                    conf=conf, conf_why=why, memory=self._mem_text(mem), model=model_txt, spread=ratio)

    def _price_tablet_base(self, rec, extra, hours, need):
        """3.0.6: a tablet with no mod worth searching (a white one, or only low-impact mods) -> one search for its
        base, same rarity, 10+ uses. The price is the floor for that base."""
        item, league = rec["item"], SETTINGS["league"]
        rar = {"Normal": "normal", "Magic": "magic", "Rare": "rare"}.get(item.get("rarity"))
        flags = set(item.get("flags") or ()) or None
        verify_tot = {"bad": 0, "unverifiable": False}
        self._turn(rec)
        total, ids, qid = search_ids(league, item["base"], extra, None, flags, rarity=rar)
        kind = (item.get("rarity") or "").lower() or "any"
        st = self._stage(item["base"], f"{kind} {item['base']}", [], total, ids, qid, hours, league, verify_tot,
                         record=False)
        if not st["n"]:
            return dict(label=f"no {kind} {item['base']} listed right now - not priced", total=total, prices=[],
                        est=None, qid=qid, partial=False, thin=False, nomatch=True, stages=[st], conf="-", conf_why=[])
        ratio = None
        try:
            ratio, _lo, _hi = spread_of([st], league)
        except Exception:
            buglog.caught()
        conf, why = confidence(st["n"], False, False, ratio, verify_tot["unverifiable"], verify_tot["bad"],
                               st.get("age_h"), False, st.get("unk") or ())
        thin = st["n"] < need
        label = f"searched the base: {kind} {item['base']}" + (" · few listings" if thin else "")
        return dict(label=label, total=total, prices=st["prices"], qid=qid, est=st["est"], partial=False, thin=thin,
                    nomatch=False, stages=[st], conf=conf, conf_why=why, spread=ratio)

    FULL_USES = 10

    def _scale_for_uses(self, item, out):
        """1.45: a used tablet. The search is for full 10-use tablets; the price is scaled by the uses left
        (5 of 10 uses -> 50% of the 10-use price), and the record says so."""
        out["uses_note"] = ""
        uses = item.get("uses")
        if item.get("class") != "Tablet" or uses is None or uses >= self.FULL_USES or out.get("est") is None:
            return
        share = max(0, uses) / self.FULL_USES
        full = out["est"]
        out["full_est"] = full
        out["est"] = full * share
        out["uses_note"] = (f"Your tablet has {uses} of {self.FULL_USES} uses left, so it is priced at {share:.0%} of a "
                            f"full {self.FULL_USES}-use tablet ({fmt_div(full)} × {share:.0%} = {fmt_div(out['est'])}). "
                            f"The listings below are {self.FULL_USES}-use tablets.")
        out["label"] = f"{uses}/{self.FULL_USES} uses: {share:.0%} of the {self.FULL_USES}-use price ({fmt_div(full)}) · " + out["label"]

    def _price_gear(self, rec, hours, need):
        """1.41: any piece of gear. ★ mods and totals are always searched; ☑ mods may be dropped one or two at a time
        (a "count" search: at least N of them) until enough listings are found. At most 3 searches."""
        item, league = rec["item"], SETTINGS["league"]
        valid = self._valid_ids()
        must, opt, unknown, ignored = [], [], 0, 0
        out_ = rec["left_out"] = []
        for m in item["mods"]:
            imp = mod_impact(rec, m)
            if imp == "ignore":
                ignored += 1
                continue
            m.pop("search_ids", None)                       # (worked out fresh each time - ticks change)
            if searchforms.fit(m, item, valid) == searchforms.NONE:      # A158: the one ladder (core/searchforms.py)
                if not comes_with_base(m):
                    unknown += 1
                    out_.append(pretty_line(m))
                continue
            src = only_source(rec, m)
            if src:                                          # 2.93.0: this mod as fractured / desecrated only
                ids = searchforms.only_as(m, src, valid)
                if ids:
                    m["search_ids"] = ids
            (must if imp == "high" else opt).append(m)
        one_stat_once(must, opt)
        blank = dict(total=0, prices=[], est=None, qid=None, partial=False, thin=False, nomatch=False, stages=[],
                     wide=False, manual=False, conf="-", conf_why=[], memory="", skip=False, broaden=None)
        if not must and not opt and item["rarity"] not in ("Unique", "Normal", "Currency", "Gem") and not (
                item["rarity"] == "Magic" and (item.get("search") or {}).get("ilvl_min")) and not as_base(rec) and \
                not rec.get("open_any") and not searchwhy.picked(rec) and (
                unknown or not low_only(rec)):
            # (2.114.0: a magic base; Item rarity Normal / Magic on a rare: searched as its base, no mods)
            # (B-7: a low trap weapon, every mod low tier so none ticked: searched by its base type)
            return dict(blank, label="nothing ticked to search on" + (f" · {unknown} mods not on the trade site" if unknown else ""))
        values = {id(m): vfilter(m) for m in must + opt}
        check = [m for m in must if m.get("group") not in ("total", "pseudo") and m.get("option") is None]
        # (listings' mod lines are checked for these; 2.74.1: an option's own filter already makes sure)
        stages, verify_tot = [], {"bad": 0, "unverifiable": False}
        # 3.4.1 owner (compliance: one press, one search): what's ticked, in one search - no ladder, no waystone
        # plan steps, no base ladder. Too few listings: the card offers Broaden Search (one search per click)
        it_one = item
        base_o = current_opts()
        base_steps = gear.base_ladder(item)
        if base_steps:
            it_one = base_steps[0][1]
        steps = [("what you ticked", must, opt, len(opt), values, it_one)]
        ticked = must + opt
        ticked_n = len(countable(ticked))
        any_one = bool(rec.get("any_but")) and ticked_n >= 3 and not item.get("waystone")
        if any_one:                                             # Broaden Search's count search: any of them but one
            pool = countable(ticked)
            keep = [m for m in ticked if not any(m is x for x in pool)]
            steps, check = [("what you ticked", keep, pool, len(pool) - 1, values, it_one)], []
            opt = pool
        if item.get("waystone"):                                # (a waystone: its first step, your exact numbers)
            steps = [tuple(waystone.first_search(must, opt)) + (it_one,)]
        for step_ in steps:
            name, must_s, opt_s, k, vals = step_[:5]
            it_ = step_[5] if len(step_) > 5 else item
            self._turn(rec)
            q = gear.build_query(it_, must_s, opt_s, k, vals)
            total, ids, qid = gear.run_search(league, q)      # (3.4.1 owner: a refusal is shown, never retried)
            st = self._stage(item["base"], name, [{"mods": check}], total, ids, qid, hours, league, verify_tot,
                             record=False, pool_base=item.get("name") if item.get("rarity") == "Unique" else None)
            st["k"] = k
            stages.append(st)
            if st["n"] >= need:
                break
        if not check:                       # nothing to check the listings' mod lines against (totals only): not a warning
            verify_tot["unverifiable"] = False
        enough = [s_ for s_ in stages if s_["n"] >= need and s_["est"] is not None]
        some = [s_ for s_ in stages if s_["n"] and s_["est"] is not None]
        how = waystone.summary(item) if item.get("waystone") else gear.summary(item)
        if as_base(rec):                                     # (Item rarity Normal / Magic: no mods, the base only)
            how = f"Searched as a {(rec.get('opts') or {})['rarity']} base, no mods"
        widened, broaden = gear.widen_state(item, base_o, default_opts(item), hours, not enough)   # owner: the card's
        # Widened line, and its Broaden Search (the ladder's next step - one search a click) while too few are found
        if broaden is None and not enough and not base_steps:
            broaden = broaden_any(rec, ticked)            # 3.0.6 (owner): every item - values looser, a mod out,
            # then A109: further back in time, so a rare unique with nothing ticked can still find a price
        if not widened and rec.get("loosen") and not base_steps:   # (the card says how far the values were loosened)
            widened = f"values {int(rec['loosen'])}% looser than your item's"
        if any_one:
            widened = ", ".join(x for x in (widened, any_words(ticked_n)) if x)
        if not some:
            return dict(blank, label=f"no listings match - not priced ({how.lower()})", widened="", broaden=broaden,
                        qid=stages[0]["qid"] if stages else None, nomatch=True, stages=stages)
        chosen = (enough or some)[0]
        step = stages.index(chosen)
        for s_ in stages:
            s_["weight"] = 1 if s_ is chosen else 0
        thin = chosen["n"] < need
        dropped = len(opt) - chosen["k"]
        label = chosen["name"] if len(steps) > 1 or opt else "search"
        if item.get("waystone") and step > 0:
            label = chosen["name"] + " (your exact values found too few)"
        elif base_steps:
            label = chosen["name"]
        elif dropped:
            label = f"{len(opt) - dropped} of {len(opt)} ☑ mods had to match: the exact search found too few"
        label += f" · {how.lower()}"
        if thin:
            label += " · few listings"
        if unknown:
            label += f" · {unknown} mod{'s' if unknown != 1 else ''} not on the trade site"
        if ignored:
            label += f" · {ignored} line{'s' if ignored != 1 else ''} not searched"
        skipped = sorted(set(chosen.get("unk", ())))
        if skipped:
            label += " · ⚠ listings priced in " + ", ".join(skipped) + " left out (no exchange rate)"
        ratio, lo, hi = spread_of([chosen], league)
        est, wide = chosen["est"], False
        if chosen["prices"] and len(chosen["prices"]) < FEW and est is not None:   # 3.3.0: trade.estimate
            label += " · priced from the cheapest"
        status_any = SETTINGS.get("status") == "Any"               # 2.41.0: say when offline sellers count
        if status_any:
            label += " · Listings: Any counts offline and whisper-only sellers. Instant Buyout is closer to real sales."
        spread = SETTINGS.get("spread_warn") or 0
        rough = bool(spread and ratio and ratio >= spread)
        if rough:                                          # 2.3.0: a rough price instead of no price
            label = (f"ROUGH PRICE: the listings that match range from {fmt_price(lo)} to {fmt_price(hi)}, so worth a "
                     f"look by hand · " + label)
        conf, why = confidence(chosen["n"], step > 0, False, ratio, verify_tot["unverifiable"], verify_tot["bad"],
                               chosen.get("age_h"), False, skipped)
        if status_any and conf == "High":
            conf = "Medium"
        if status_any:
            why = list(why) + ["Listings: Any - offline sellers' asks count too"]
        if item.get("waystone") and thin and conf == "High":         # (a handful of listings is never "High")
            conf = "Medium"
        if rough or not (must or opt) and (low_only(rec) or rec.get("open_any")):      # (the base's price: this item's mods weren't searched)
            conf = "Low"
        out = dict(blank, label=label, total=chosen["total"], prices=chosen["prices"], qid=chosen["qid"], est=est,
                   partial=False, thin=thin, stages=stages, wide=wide, manual=wide, conf=conf, conf_why=why,
                   spread=ratio, widened=widened, broaden=broaden)
        return out

    def _valid_ids(self):
        """Every stat id on the trade site's downloaded list (empty if it couldn't be downloaded: then don't filter)."""
        if getattr(self, "_valid", None) is None or getattr(self, "_valid_for", None) is not self.table:   # (2.108.0: no list yet)
            ids = set()
            for groups in (self.table or {}).values():
                ids.update(groups.values())
            for i, same in DUPS.items():
                ids.add(i)
                ids.update(same)
            if len(ids) < 500:              # a partial / odd list: filtering by it would throw away good mods
                ids = set()
            self._valid, self._valid_for = ids, self.table
        return self._valid

    @staticmethod
    def _model_review(item, filt_all, n_item_mods, stages, need, any_roll, est, wide):
        """After the real search: what would the stored listings have said? Keep score, and return
        (plain text for the side panel, True if the model clearly disagrees and has earned some trust)."""
        base = item["base"]
        seen_ids = {i for s in stages for i in s.get("ids", [])}
        comp = MARKET.comparables(base, filt_all, n_item_mods, exclude=seen_ids, days=2)
        pred = Market.guess(comp)
        bits = []
        conflict = False
        first = stages[0] if stages else None
        if pred is not None and not any_roll and first and first["n"] >= need and first.get("est"):
            MARKET.log_prediction(base, pred, first["est"], len(comp))        # guess vs the real all-mods search
        if pred is not None:
            bits.append(f"Model: {len(comp)} similar stored listings from the last 2 days would have said about {fmt_div(pred)}.")
            n_, hits_, _r = MARKET.accuracy(base)
            if est is not None and not wide and n_ >= 20 and hits_ / n_ >= 0.7 and est < 0.5 * pred:
                conflict = True
                bits.append("⚠ The model has been mostly right lately and expected much more than this search found.")
        elif len(comp) > 0:
            bits.append(f"Model: only {len(comp)} similar stored listing{'s' if len(comp) != 1 else ''} - too few to guess from.")
        mine = MARKET.my_listed(base, filt_all, n_item_mods)
        if mine:
            bits.append(f"You listed similar items at {fmt_div(mine[0])}" + (f" to {fmt_div(mine[-1])}" if len(mine) > 1 and mine[-1] != mine[0] else "") + ".")
        return " ".join(bits), conflict

    @staticmethod
    def _mem_text(mem):
        if not mem:
            return ""
        return (f"Memory: an earlier search ({mmss(time.time() - mem['ts'])} ago, {mem['n']} listings, {mem['mods']} of these mods) "
                f"found listings from {fmt_div(mem['floor'])}.")

    def _stage(self, base, name, gs, total, ids, qid, hours, league, verify_tot, record=True, pool_base=None):
        """One search -> fetch -> check the listings really carry the mods -> remember it."""
        mods = [m for g in gs for m in g["mods"]]
        rich = fetch_rich(qid, ids, hours) if total > 0 else []
        rich = collapse_sellers(rich)                 # 2.113.0 (core): one row per seller, their cheapest
        more_at = 0                                   # r130 owner: one button, one action - the next 10 listings
        #                                               load only from Show 10 more, never by themselves
        lab = getattr(MARKET, "lab", None)            # 3.0.6: the owner's Mod Lab copy (off unless modlab_record)
        if lab is not None:
            lab(rich)
        kept, info = verify_listings(rich, mods)
        if not info["unverifiable"]:
            verify_tot["bad"] += info["bad"]
        if info["unverifiable"] or (info["unknown"] and not info["ok"]):     # we couldn't confirm what these listings carry
            verify_tot["unverifiable"] = True
        prices = [r["price"] for r in kept]
        st = {"name": name, "total": total, "n": len(prices), "qid": qid, "prices": prices, "est": estimate(prices, league),
              "verify": info, "unk": unconvertible(prices, league)}
        st["weight"] = 1 if st["n"] and st["est"] is not None else 0
        st["ids"] = [r["id"] for r in rich if r.get("id")]            # so the model's guess can't peek at these listings
        st["more_at"] = more_at                                         # (r75: Show 10 more goes on from here)
        ages = sorted((time.time() - r["ts"]) / 3600 for r in kept)
        st["age_h"] = ages[len(ages) // 2] if ages else None
        from .trade import current_opts
        if record and not current_opts():          # 2.4.1: a search narrowed by hand doesn't teach the Mod book
            MARKET.record(base, Market.filters_of(mods), name, total, kept, st["est"])
        return st
