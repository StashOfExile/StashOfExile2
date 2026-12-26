"""Wealth › Scan stash: one line under the stash, a price over each item, and the check-before-saving window.

Owner, 25 Dec 2026 (canvas "Scan stash, any tab"): open any stash tab in any order and press the Read Key; its items get
their prices (pricetags) and the line adds the tab up. The guide that asked for 13 tabs in order is gone. GGG policy (Nov
2026, the strictest reading): a click is not a key press - Scan stash only gets the scan ready (armed); each press of your
Read Key in the game reads what shows, one picture a press, kept in memory, then dropped. Finish at any time: a window in
the app lists the counts; fix any number (double-click), drop rows (Delete), then Save sets them in Wealth › Counted by
hand. Nothing is saved before you press Save. The prices go before the next picture is taken, the line covers no item,
and neither takes the keyboard from the game."""
import threading
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import simpledialog, ttk

from . import buglog
from . import stashread as SR
from .config import SETTINGS, save_json
from .pricefmt import fmt_div, fmt_short
from .stashlayouts import ORDER, TABS, tab_title
from .style import C
from .ui.sortable import sortable


def gone_rows(ss):
    """3.4.1 owner (net worth didn't go down after losing everything): a slot on a tab that was read, now empty, of
    an item Wealth still counts -> (tab, name, 0). Shown in the check window as 0; Save takes it off Wealth. A slot
    whose number couldn't be read is never one of them."""
    from .wealth import WEALTH
    out, seen = [], set()
    for tab in ORDER:
        if tab not in ss["got"]:
            continue                                  # (not read this time: left as it was)
        found = {n for n, _q in ss["got"][tab]} | set(ss["unread"].get(tab, []))
        for name, _box in TABS[tab]["slots"]:
            if name not in found and name not in seen and name not in LEFT_OUT and WEALTH.holding(name) > 0:
                found_elsewhere = any(name in {n for n, _q in ss["got"].get(t, [])} | set(ss["unread"].get(t, []))
                                      for t in ss["got"])
                if not found_elsewhere:
                    out.append((tab, name, 0))
                    seen.add(name)
    return out


def own_tab_unread(ss):
    """Items a grid or the inventory showed whose own tab (Currency, Essence ...) wasn't read this time, with more of
    them in Wealth: a few in the inventory must not replace the count of the tab. -> {name}"""
    from .wealth import WEALTH
    home = {}
    for tab in TABS:
        for name, _box in TABS[tab]["slots"]:
            home.setdefault(name, set()).add(tab)
    sums = {}
    for place, got in ss["got"].items():
        for n, q in got:
            sums[n] = sums.get(n, 0) + q
    return {n for n, q in sums.items() if n in home and not home[n] & set(ss["got"]) and WEALTH.holding(n) > q}


def _cls(name):
    if name.startswith("Omen of"):
        return "Omen"
    if name in ("Simulacrum", "Raven's Reflection", "Breachstone", "Kulemak's Invitation"):
        return "Map Fragments"
    return "Stackable Currency"


WILD_NAME = "? - wildcard slot"
PLACES = {"tab": "Stash tab", "quad": "Quad tab", "bag": "Inventory", "chest": "Extra inventory"}
LINE = (22.5, 1015.0, 841.0, 42.0)                # the line under the stash at 1440 px high: left, top, width, height
LOADING = "Item pictures loading. Press again in a minute."
LEFT_OUT = ("Scroll of Wisdom",)                  # owner, 25 Dec 2026: "Wisdom scrolls should not be counted"
NEXT = "Move to the next tab, or press Finish."
NOTHING = "Nothing to read."
SECS_NEXT = 4.0
FRESH = .26                                       # how much orange fills the line before the first tab is read
TAGS_S = 8.0                                      # the prices over the stash go by themselves after this


def place_name(ss, place):
    return tab_title(place) if place in TABS else (ss.get("names") or {}).get(place, str(place))


def pictures(parts):
    """(a background thread) The pictures that name an item in a grid: poe.ninja's exchange items and uniques, those
    already in the art cache. -> (anytab.Pictures, which(names, cell), the picture links not downloaded yet)"""
    from . import anytab as AT
    from . import favours as FV
    from . import gameart as GA
    from . import mapprofit as MP
    by, uniques = {}, FV.unique_icons(parts)
    for name, path in FV.ninja_items(parts).values():
        if name and GA.url(path):
            by.setdefault((GA.url(path), 1, 1, False), set()).add(name)
    from .pricecheck_page import static_icons
    for name, link in static_icons().items():        # (an item with no price is still known: never named as another)
        if not name.startswith("Waystone"):
            by.setdefault((GA.url(link), 1, 1, False), set()).add(name)
    for name, link in uniques.items():
        if GA.url(link):
            by.setdefault((GA.url(link), *FV.icon_size(link), True), set()).add(name)
    out, missing, known = AT.Pictures(), [], set()
    for (link, w, h, unique), names in sorted(by.items(), key=lambda kv: (kv[0][3], sorted(kv[1]))):
        known |= set() if unique else names
        f = GA.cache_file(link)
        if f is None:
            missing.append(link)
        else:
            out.add(sorted(names), f, w, h, unique)

    def which(names, cell):
        import cv2
        small = min(cell.shape[:2]) < 45
        mark = AT.small_mark(cell) if small else None
        big = cv2.resize(cell, (70, 70), interpolation=cv2.INTER_CUBIC)
        name = MP._resolve(min(names, key=len), list(names), big)
        return MP.grade([name], mark if small else MP.tier_letters(big, white=True), known)[0] if name else None
    return out, which, missing


def rows_of(res, price, unique_price):
    """What a press read -> [{"place", "name", "n", "each", "box", "unique"}]: n is None where a number shows that couldn't
    be read, name None for an item it isn't sure of. price(name), unique_price(name) -> divines or None."""
    out = []
    for kind, found in res.get("grids") or ():
        for f in found:
            if f.name in LEFT_OUT:
                continue
            each = None if f.name is None else (unique_price if f.unique else price)(f.name)
            out.append({"place": kind, "name": f.name, "n": 1 if f.count is None else f.count or None, "each": each,
                        "box": f.box, "unique": f.unique})
    tab = res.get("tab")
    if tab:
        for name, n, box in tab["placed"]:
            if name in LEFT_OUT:
                continue
            out.append({"place": tab["tab"], "name": name, "n": n, "each": price(name), "box": tuple(box),
                        "unique": False})
    return out


def worth(rows):
    return sum(r["each"] * r["n"] for r in rows if r["each"] is not None and r["n"])


def same_tab(a, b):
    """Is this the tab read before? Nearly every item in the same place."""
    few = min(len(a), len(b)) < 4                      # (a tab with one item: the count too)
    x, y = ({(r["name"], r["box"], r["n"] if few else 0) for r in v} for v in (a, b))
    return bool(x and y) and len(x & y) >= .8 * max(len(x), len(y))


class StashScanPage:
    ss_tags = ss_said = ss_tags_off = None

    # ---------------------------------------------------------------- start / stop
    def stash_scan_start(self):
        why = SR.available()
        if why:
            self._w_tell(f"Scan stash can't run here: {why}.")
            return
        key = f"Open a stash tab, then press {self.look_key_label()}." if self.look_key_set() else "Set the Read Key first."
        self._w_tell(f"Scan stash is on. {key}", "note")       # B-12: a press always answers in the app too
        if getattr(self, "ss", None):
            self.stash_scan_card()
            return
        self.ss = {"got": {}, "unread": {}, "names": {}, "read": {}, "last": None, "busy": False, "note": "", "kind": ""}
        self.stash_scan_pictures()
        if not self.stash_scan_read():
            self.stash_scan_card()

    def stash_scan_cancel(self):
        self.ss = None
        self.stash_scan_untag()
        self._ss_say("")
        self._ss_close()

    def _ss_close(self):
        w = getattr(self, "ss_win", None)
        self.ss_win = None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass

    def stash_scan_pictures(self):
        """Gets the pictures items are named with ready on a background thread, and asks for the ones not on this PC yet:
        one at a time from the game's image server, kept for good (rates_view.Icons). No screen read."""
        from .wealth import WPRICES
        parts = getattr(WPRICES, "parts", None)
        if not parts or getattr(self, "_ss_pics_busy", False):
            return
        self._ss_pics_busy = True

        def done(got):
            self._ss_pics_busy = False
            if not got:
                return
            self.ss_pics = got
            if got[2] and getattr(self, "_ss_art", None) is None and getattr(self, "root", None) is not None:
                from .mapprofit_page import ART_GAP
                from .rates_view import Icons
                self._ss_art = Icons(self.root, lambda: None)
                self._ss_art.gap = ART_GAP
                for link in got[2]:
                    self._ss_art.get(link)
        try:
            self.run_bg(lambda: pictures(parts), done)
        except Exception:
            self._ss_pics_busy = False
            buglog.caught()

    def _ss_pics_new(self):
        """Have pictures arrived since the set was made? A160: a few never do, and all 1,057 were loaded again on every
        press for them, while the press was being read."""
        got = getattr(self, "ss_pics", None)
        if not got:
            return True
        from . import gameart as GA
        return any(GA.cache_file(link) is not None for link in got[2])

    def stash_scan_untag(self):
        wins, self.ss_tags = self.ss_tags, None
        for w in wins or ():
            try:
                w.destroy()
            except tk.TclError:
                pass
        job, self.ss_tags_off = self.ss_tags_off, None
        if job:
            try:
                self.root.after_cancel(job)
            except tk.TclError:
                pass

    def stash_scan_moved(self):
        """The prices go: Esc or Space, a click anywhere over the game (pricetags._catcher: it takes that click, none is
        listened for), or TAGS_S after they show. The line says what's next."""
        if not self.ss_tags:
            return
        self.stash_scan_untag()
        if self.ss and not self.ss["busy"]:
            self.ss["note"], self.ss["kind"] = NEXT, ""
            self.stash_scan_card()

    def _ss_say(self, text):
        """A short note at the top of the game after a read, like the read mark's. "" takes it off."""
        row, self.ss_said = getattr(self, "ss_said", None), None
        if row is not None:
            try:
                row.destroy()
            except tk.TclError:
                pass
        if not text:
            return
        try:
            from . import alertcard
            from .alerts_page import game_rect
            self.ss_said = alertcard.show(self.root, text, "", color=C["accent"], mark="▶", secs=SECS_NEXT, game=game_rect(),
                                          tag="Scan stash", rank=8)
            from .readmark import ReadMark
            ReadMark._quiet(self.ss_said.card.win)
        except Exception:
            buglog.caught()

    def stash_scan_by_pic(self):
        """3.0.6 (owner's scan: 5 wildcard slots held Vaal currencies no tab has a slot for): a wildcard slot's
        picture -> the exchange item it is (Map Profit's naming: poe.ninja's pictures from the art cache, drawn as
        the game draws a slot - nothing downloaded here), or None. None when there are no prices yet."""
        try:
            from PIL import Image
            from . import mapprofit as MP
            from .wealth import WPRICES
            parts = getattr(WPRICES, "parts", None)
            if not parts:
                return None
            refs = MP.build_refs(parts)
        except Exception:
            buglog.caught()
            return None
        return lambda bgr: MP.fv_match(Image.fromarray(bgr[:, :, ::-1].copy()), refs)

    def stash_scan_finish(self):
        ss = self.ss
        if ss and ss["busy"]:
            return                                    # (a press is being read: its counts belong in the list)
        self.stash_scan_cancel()
        if ss is not None:                          # 2.114.3: wildcard slots matched against every tab read
            left = []
            icons = {**SR.learned_icons(), **(ss.get("icons") or {})}
            wpics = {}
            by_pic = self.stash_scan_by_pic() if ss.get("wild") else None
            for tab, wild in (ss.get("wild") or {}).items():
                got, unk = SR.match_wild(wild, icons, keep=True, pics=wpics, by_pic=by_pic)
                ss["got"].setdefault(tab, []).extend(got)
                left += [(tab, n, ic) for n, ic in unk]
            ss["wild_left"] = left                  # (named in the check window - then remembered)
            if wpics:                               # 3.0.6: a wildcard item known by its picture teaches Map Profit
                try:
                    from . import favours as FV
                    FV.learn_many(wpics)
                except Exception:
                    self.log_error("Favours pictures from the stash scan")
            ss.pop("icons", None)                   # (the tabs' pictures are dropped now)
            ss.pop("wild", None)
        if ss is None:
            return
        # 2.114.3 (feedback: it led through all the prompts and then did nothing): the check window opened behind
        # the game. The app comes to the front with it, and it's put on top once, focused, centered on the app.
        try:
            self.app_show("wealth", focus=True, why="scan")
        except Exception:
            buglog.caught()
        if ss["got"] or ss["unread"]:
            # 3.0.6 (the check window went behind the app again): the app slides into place for 0.6 s and comes to
            # the front as it does - the check window opens once it's there (and is put in front again below)
            self.root.after(700, lambda: self.stash_scan_review(ss))
        else:
            self.app_toast("Scan stash: nothing was read - no numbers were found on the tabs you opened.",
                           "Scan stash", kind="warning")

    # ---------------------------------------------------------------- reading
    def stash_scan_read(self):
        """Your click on Scan stash gets the scan ready - nothing is read. Each Read Key press in the
        game then reads the tab that shows (look_jobs -> stash_scan_job). -> True when armed."""
        if not self.ss or self.ss["busy"] or not self.look_key_set():
            return False
        self.ss["armed"] = True
        self.ss["note"], self.ss["kind"] = "", ""
        self.stash_scan_card()
        return True

    def stash_scan_job(self, ctx):
        """A Read Key press while the scan is on: the tab and the inventory that show, from the press's one picture."""
        ss = self.ss
        if not ss or ss["busy"] or not ss.get("armed"):
            return None
        ss["busy"] = True
        self._ss_say("")
        if self.ss_tags:                     # (the prices of the last press: off the screen before
            self.stash_scan_untag()                            # this press's picture is taken)
            self.root.update_idletasks()
            time.sleep(.04)
        if self._ss_pics_new():                                # (this press still uses the old set, the next has them)
            self.stash_scan_pictures()
        self.stash_scan_card()
        rect = ctx["rect"]
        pics, which = (getattr(self, "ss_pics", None) or (None, None))[:2]

        def work():
            t0 = time.perf_counter()
            try:
                from .anytab import Pictures
                res = SR.scan(rect, Pictures() if pics is None else pics, which)
            except Exception as e:
                res = {"ok": False, "why": f"Couldn't read: {e.__class__.__name__}."}
                self.log_error("Scan stash")
            buglog.debug("Scan stash", f"read in {time.perf_counter() - t0:.1f} s")
            return res or {"ok": False, "why": "Couldn't read: no picture for this press - try again."}
        ss["rect"] = rect
        return "Scan stash", work, lambda res: self.ss is ss and self.ev_stash_scan_done(res)

    def ev_stash_scan_done(self, res):
        ss = self.ss
        if not ss:
            return
        ss["busy"] = False
        self.stash_scan_untag()
        if not res.get("ok") and not len((getattr(self, "ss_pics", None) or ("",))[0]):
            res["why"] = LOADING                               # (the first run on this PC: nothing to name items with yet)
        if not res.get("ok"):
            ss["note"], ss["kind"] = res.get("why") or "Couldn't read that.", "bad"
            return self.stash_scan_card()
        ss["note"] = ss["kind"] = ""
        tab = res.get("tab")
        if tab:
            self._ss_keep_tab(ss, tab)
        from .core import uniqueprice as UP
        from .wealth import WPRICES

        def unique(name):
            got = UP.lookup(WPRICES, name) if SETTINGS.get("ninja_uniques", True) else None
            return got["div"] if got else None
        rows, by = rows_of(res, WPRICES.named, unique), {}
        for r in rows:
            by.setdefault(r["place"], []).append(r)
        for kind, _found in res.get("grids") or ():
            by.setdefault(kind, [])                            # (an empty one is read too)
        ss["last"] = None
        for kind, got in by.items():
            place = kind if kind in TABS or kind in ("bag", "chest") else self._ss_place(ss, kind, got)
            ss["read"][place] = got
            if kind not in ("bag", "chest"):
                ss["last"] = place
            if place not in TABS:
                ss["names"].setdefault(place, PLACES[kind])
                named = [r for r in got if r["name"] and not r["unique"]]
                ss["got"][place] = [(r["name"], r["n"]) for r in named if r["n"]]
                ss["unread"][place] = [r["name"] for r in named if not r["n"]]
        stash = tab or res.get("empty") or any(k in ("tab", "quad") for k in by)
        known = any(r["name"] is not None for r in rows)
        if not rows and not stash:
            ss["note"], ss["kind"] = SR.NOT_FOUND, "bad"       # (only an empty inventory: say so, never nothing)
        elif not known:
            ss["note"] = NOTHING
        self.stash_scan_card()
        if rows:
            self.stash_scan_tags(rows)
        if ss["kind"] != "bad":
            self._ss_say(NEXT if known else f"{NOTHING} {NEXT}")

    def _ss_place(self, ss, kind, rows):
        """Which tab this is: one read before (its new counts replace the old), else the next number."""
        for place, old in ss["read"].items():
            if place.startswith(kind + " ") and same_tab(old, rows):
                return place
        n = sum(1 for p in ss["read"] if p.startswith(("tab ", "quad "))) + 1
        ss["names"][f"{kind} {n}"] = f"{PLACES[kind]} {n}"
        return f"{kind} {n}"

    def _ss_keep_tab(self, ss, res):
        """A tab with fixed slots: what the check window needs, and its slots' pictures for the Ritual prices."""
        tab = res["tab"]
        if res.get("pics"):                                  # 2.129.0 (feedback: the omen pictures come from the stash
            try:                                             # scan): each slot's picture teaches Favours prices that item
                from . import favours as FV
                if FV.learn_many(res["pics"]):
                    threading.Thread(target=lambda: self.favours_refs(fetch=False), daemon=True).start()
            except Exception:
                self.log_error("Favours pictures from the stash scan")
        ss["got"][tab] = [r for r in res["items"] if r[0] not in LEFT_OUT]
        ss["unread"][tab] = [n for n in res["unread"] if n not in LEFT_OUT]
        if res["unread"]:                                    # 3.0.6: which slots, to fix the number reader (item
            buglog.debug("Scan stash", f"{tab}: number not read - " + ", ".join(res["unread"]))   # names only)
        ss.setdefault("icons", {}).update(res.get("icons") or {})        # 2.114.3: wildcards - in memory only
        ss.setdefault("wild", {})[tab] = list(res.get("wild") or [])

    # ---------------------------------------------------------------- over the game
    def stash_scan_tags(self, rows):
        """A box and a price on each item read, until your next key or click."""
        from . import pricetags as PT
        from . import screenread as SCR
        from .alerts_page import game_rect
        g = game_rect()
        if self.ss.get("rect"):                              # (the game's inside, which the picture was taken of)
            r = SCR.to_ui(self.ss["rect"])
            g = (r[0], r[1], r[2] - r[0], r[3] - r[1])
        if not g or getattr(self, "root", None) is None:
            return
        ex, tags = PT.exalted(), []
        k = SCR.to_ui((0, 0, 1000, 1000))                    # (read in the game's own pixels, shown in the app's)
        k = (k[2] - k[0]) / 1000 or 1
        for r in rows:
            if r["name"] is None or r["each"] is None:
                text, kind = "?", "unsure"
            else:
                text = fmt_short(r["each"] * (r["n"] or 1)) + ("" if r["n"] else "+")
                kind = PT.look(r["name"], r["each"], r["unique"], ex)
            x, y, w, h = (int(round(v * k)) for v in r["box"])
            tags.append((x, y, w, h, text, kind))
        if not tags:
            return
        x0, y0 = min(t[0] for t in tags), min(t[1] for t in tags)
        x1, y1 = max(t[0] + t[2] for t in tags), max(t[1] + t[3] for t in tags)
        self.ss_tags = PT.sheet(self.root, g[0] + x0, g[1] + y0, x1 - x0, y1 - y0,
                                [(x - x0, y - y0, w, h, text, kind) for x, y, w, h, text, kind in tags],
                                max(11, int(18 * g[3] / 1440)), click=self.stash_scan_moved, area=g)
        self.ss_tags_off = self.root.after(int(TAGS_S * 1000), self.stash_scan_moved)

    def stash_scan_words(self):
        """The line's words -> (main, detail, right)"""
        ss = self.ss
        tabs = {p: r for p, r in ss["read"].items() if p not in ("bag", "chest")}
        right = f"{len(tabs)} tab{'s' if len(tabs) != 1 else ''} read"
        if worth([r for got in tabs.values() for r in got]):
            right += f", ≈ {fmt_div(sum(worth(r) for r in tabs.values()))}"
        if not self.look_key_set():
            return "No Read Key yet", "", right
        if ss["busy"]:
            return "Reading…", "", right
        if ss["note"]:
            return ss["note"], "", right
        bags = [r for p in ("bag", "chest") for r in ss["read"].get(p, ())]
        place = ss.get("last")
        rows = ss["read"].get(place, []) if place else bags
        if not place and not bags:
            return f"Open any tab, then press {self.look_key_label()}", "", right
        sure = sum(1 for r in rows if r["each"] is not None and r["n"])
        detail = f"{sure} of {len(rows)} items have a price"
        art = getattr(self, "_ss_art", None)
        if art is not None and art.wait - art.done and art.misses < art.GIVE_UP:
            detail = f"Item pictures loading: {len(art.wait - art.done)} left"
        elif place and worth(bags):
            detail += f" · inventory ≈ {fmt_div(worth(bags))}"
        return f"{'This tab' if place else 'Inventory'} ≈ {fmt_div(worth(rows))}", detail, right

    def stash_scan_card(self):
        self._ss_close()
        ss = self.ss
        if not ss:
            return
        from .overlaywin import pal, skinned
        P = pal()
        BG, TXT, MUT = (P["bg"], P["text"], P["muted"]) if skinned() else ("#101826", "#e8eefc", "#9aa6bd")
        EDGE_ = P["leather"] if skinned() else "#5b77ad"
        from .alerts_page import game_rect
        gx, gy, _gw, gh = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        k = gh / 1440.0
        wide, high = int(LINE[2] * k), max(26, int(LINE[3] * k))
        w = tk.Toplevel(self.root)
        w.withdraw()
        w.overrideredirect(True)
        try:
            w.attributes("-topmost", True)
        except tk.TclError:
            pass
        # A157: "a little difficult to see the first time": the app's own orange round it, and filled until a tab is read
        HOT = C["accent"]
        fresh = not ss["read"] and not ss["busy"] and not ss["note"] and self.look_key_set()
        if fresh:
            from .style import mix                           # A160: "a bit too intense": dark orange, light words
            BG, TXT, MUT, EDGE_ = mix("#14100a", HOT, FRESH), "#fff4e2", "#fff4e2", "#14100a"
        box = tk.Frame(w, bg=BG, highlightthickness=max(2, int(3 * k)), highlightbackground=HOT, width=wide, height=high, padx=8)
        box.pack()
        box.pack_propagate(False)
        px = max(11, int(17 * k))
        main, detail, right = self.stash_scan_words()
        x = tk.Label(box, text="✕", bg=BG, fg=MUT, cursor="hand2", font=("Segoe UI", -px))
        x.pack(side="right", padx=(8, 0))
        x.bind("<Button-1>", lambda _e: self.stash_scan_cancel())
        if not self.look_key_set():                          # (the empty state: no Read Key, nothing can read)
            act = ("Set the Read Key", self.look_key_open)
        else:
            act = ("Finish", self.stash_scan_finish)
        done = tk.Label(box, text=act[0], bg=EDGE_, fg=TXT, cursor="hand2", padx=8, font=("Segoe UI", -px, "bold"))
        done.pack(side="right", padx=(8, 0))
        done.bind("<Button-1>", lambda _e: act[1]())
        room = wide - done.winfo_reqwidth() - x.winfo_reqwidth() - 40
        color = C.get("red", "#e06c6c") if ss["kind"] == "bad" else TXT
        fonts = {n: tkfont.Font(root=w, family="Segoe UI", size=-s, weight=b) for n, s, b in
                 (("name", max(8, px - 4), "bold"), ("main", px, "bold"), ("small", max(10, px - 2), "normal"))}
        w._fonts = fonts
        parts = [("main", main, color, "left"), ("small", right, MUT, "right"), ("small", detail, MUT, "left"),
                 ("name", "STASH OF EXILE 2", MUT, "left")]
        lead = None
        for i, (f, text, fg, side) in enumerate(parts):      # what fits, the most needed first
            need = fonts[f].measure(text) + 16
            if need > room and " · " in text:            # (no room for the inventory's sum too)
                text = text.partition(" · ")[0]
                need = fonts[f].measure(text) + 16
            if not text or need > room and i:
                continue
            room -= need
            lab = tk.Label(box, text=text, bg=BG, fg=fg, font=fonts[f])
            if f == "name":
                lab.pack(side=side, padx=(0, 16), before=lead)
            else:
                lab.pack(side=side, padx=(0, 16) if side == "left" else 0)
            lead = lead or lab
        w.update_idletasks()
        x0, y0 = gx + int(LINE[0] * k), gy + int(LINE[1] * k)
        spot = SETTINGS.get("stash_scan_line") or {}         # 2.135.0 (feedback): where you dragged it last time
        if isinstance(spot.get("x"), int) and isinstance(spot.get("y"), int):
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            x0 = max(gx - sw, min(spot["x"], gx + max(_gw, sw) - 40))
            y0 = max(gy - sh, min(spot["y"], gy + max(gh, sh) - 40))
            # B-12: a place dragged to on a monitor that is gone left it off every screen, and the button seemed dead
            from .style import _point_on_screen
            if not all(_point_on_screen(w, int(x0) + a, int(y0) + high // 2) for a in (wide // 4, wide - 12)):
                x0, y0 = gx + int(LINE[0] * k), gy + int(LINE[1] * k)
        w.geometry(f"+{int(x0)}+{int(y0)}")
        self._ss_drag_bind(w, box)
        w.deiconify()
        try:
            from .alerts_page import force_topmost
            from .toasts import no_activate
            no_activate(w)                           # clickable, but the game keeps the keyboard (and its stash)
            force_topmost(w)
        except Exception:
            buglog.caught()
        from .remnant_page import no_capture
        no_capture(w)                                # (the one capture switch)
        self.ss_win = w

    def _ss_drag_bind(self, w, box):
        """2.135.0 (feedback: this window must be movable and remember its position): drag it by anything but its buttons; where you drop it is kept."""
        st = {}

        def press(e):
            st.update(x=e.x_root - w.winfo_x(), y=e.y_root - w.winfo_y())

        def move(e):
            if st:
                w.geometry(f"+{e.x_root - st['x']}+{e.y_root - st['y']}")

        def drop(_e):
            if not st:
                return
            st.clear()
            SETTINGS["stash_scan_line"] = {"x": int(w.winfo_x()), "y": int(w.winfo_y())}
            save_json("settings.json", SETTINGS)

        def walk(wd):
            if isinstance(wd, (ttk.Button, tk.Button)) or str(wd.cget("cursor") if "cursor" in wd.keys() else "") == "hand2":
                return
            wd.bind("<ButtonPress-1>", press, add="+")
            wd.bind("<B1-Motion>", move, add="+")
            wd.bind("<ButtonRelease-1>", drop, add="+")
            try:
                if "cursor" in wd.keys():
                    wd.config(cursor="fleur")
            except tk.TclError:
                pass
            for c in wd.winfo_children():
                walk(c)
        walk(box)
        self.ss_drag = (press, move, drop)               # (tests drive these)

    # ---------------------------------------------------------------- check before saving
    def stash_scan_review(self, ss):
        places = [t for t in ORDER if t in ss["got"]] + [p for p in ss["got"] if p not in TABS]
        rows = []
        for place in places:                             # (stacks of one item in a tab are one row)
            sums = {}
            for n, q in ss["got"][place]:
                sums[n] = sums.get(n, 0) + q
            rows += [(place, n, q) for n, q in sums.items()]
        rows += gone_rows(ss)
        kept = own_tab_unread(ss)
        rows = [r for r in rows if r[1] not in kept]
        unread = [(p, n) for p in places for n in ss["unread"].get(p, []) if n not in kept]
        par = self.dlg_parent()
        dlg = tk.Toplevel(par)
        dlg.title("Scan stash - check the numbers")
        dlg.configure(bg=C["panel2"], padx=16, pady=12)
        dlg.transient(par)
        tk.Label(dlg, text="Check what was read; double-click a number to fix it, Delete drops a row. Save replaces "
                           "these counts in Wealth › Counted by hand.",
                 bg=C["panel2"], fg=C["text"], justify="left", anchor="w", wraplength=520).pack(fill="x")
        f = tk.Frame(dlg, bg=C["panel2"])
        f.pack(fill="both", expand=True, pady=(8, 0))
        tv = ttk.Treeview(f, columns=("item", "qty", "tab"), show="headings", height=min(18, max(6, len(rows))),
                          selectmode="extended")
        for cid, title, wd, anc in (("item", "Item", 280, "w"), ("qty", "Count", 90, "e"), ("tab", "Tab", 100, "w")):
            tv.heading(cid, text=title)
            tv.column(cid, width=wd, anchor=anc, stretch=cid == "item")
        sortable(tv, {"item": "word", "qty": "number", "tab": "word"})
        sb = ttk.Scrollbar(f, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        for tab, n, q in rows:
            tv.insert("", "end", values=(n, f"{q:,}", place_name(ss, tab)))
        for tab, n in unread:
            tv.insert("", "end", values=(n, "?", place_name(ss, tab)), tags=("unread",))
        tv.tag_configure("unread", foreground=C.get("red", "#e06c6c"))
        wild_rows = {}
        for tab, n, ic in ss.get("wild_left") or []:     # 2.114.3: "? (wildcard)" - double-click to name it
            iid = tv.insert("", "end", values=(WILD_NAME, f"{n:,}" if n else "?", place_name(ss, tab)), tags=("unread",))
            wild_rows[iid] = ic
        if wild_rows:
            u = len(wild_rows)
            tk.Label(dlg, text=f"{u} wildcard slot{'s' if u != 1 else ''} held something not on the "
                               "tabs read. Double-click to type its name, or leave it out.",
                     bg=C["panel2"], fg=C["muted"], justify="left", anchor="w", wraplength=520).pack(fill="x",
                                                                                                   pady=(8, 0))
        if kept:
            tk.Label(dlg, text=f"{len(kept)} item{'s keep their counts' if len(kept) != 1 else ' keeps its count'}: "
                               f"{'their' if len(kept) != 1 else 'its'} own tab wasn't read.",
                     bg=C["panel2"], fg=C["muted"], justify="left", anchor="w", wraplength=520).pack(fill="x", pady=(8, 0))
        if unread:
            tk.Label(dlg, text=f"{len(unread)} slot{'s' if len(unread) != 1 else ''} had something with an unreadable "
                               "number. Double-click to type it, or leave it out.",
                     bg=C["panel2"], fg=C["muted"], justify="left", anchor="w", wraplength=520).pack(fill="x",
                                                                                                   pady=(8, 0))

        def edit(_e=None):
            iid = tv.focus()
            if not iid:
                return
            name, q, tabl = tv.item(iid, "values")
            if iid in wild_rows and name == WILD_NAME:
                nm = simpledialog.askstring("Wildcard slot", "What is it? Its name, as Ctrl+C shows it.", parent=dlg)
                if not nm or not nm.strip():
                    return
                name = nm.strip()
                tv.item(iid, values=(name, q, tabl))
                if str(q).replace(",", "").isdigit():
                    tv.item(iid, tags=())
                    return
            cur = int(str(q).replace(",", "")) if str(q).replace(",", "").isdigit() else None
            n = simpledialog.askinteger("Count", f"How many {name}?", parent=dlg, initialvalue=cur, minvalue=0)
            if n is not None:
                tv.item(iid, values=(name, f"{n:,}", tabl), tags=())

        def drop(_e=None):
            for iid in tv.selection():
                tv.delete(iid)

        def save():
            got = []
            for iid in tv.get_children():
                name, q, _t = tv.item(iid, "values")
                q = str(q).replace(",", "")
                if name == WILD_NAME:
                    continue                             # (never named: left out)
                if iid in wild_rows:
                    SR.learn_icon(name, wild_rows[iid])  # next time it's known by its picture
                if q.isdigit():                          # (0: gone from the tab - Save takes it off Wealth)
                    got.append((name, int(q)))
            dlg.destroy()
            self.stash_scan_save(got)
        tv.bind("<Double-1>", edit)
        tv.bind("<Delete>", drop)
        btns = tk.Frame(dlg, bg=C["panel2"])
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="Save", style="Primary.TButton", command=save).pack(side="right")
        ttk.Button(btns, text="Discard", command=dlg.destroy).pack(side="right", padx=(0, 8))
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        self.ss_review = dlg
        try:
            from .style import center_over               # (over the app, on its monitor - feedback: it came up on
            center_over(dlg, self.dlg_parent())          # the other screen)
            from .ratemods_page import on_top
            keep = getattr(self, "drawer_topmost_wanted", None) or (lambda: False)
            on_top(dlg, keep)                                # (in front, focused - and as on top as the app, so the
            dlg.after(900, lambda: dlg.winfo_exists() and on_top(dlg, keep))   # app can't cover it; again after the
            #                                                                    app's own raise when it slides in)
        except Exception:
            buglog.caught()

    def stash_scan_save(self, got):
        from .wealth import WEALTH
        total = {}                                   # 2.114.2: one item in two tabs (Breach Splinter in Breach and
        for name, q in got:                          # in Fragments) - the two counts add up, not the last one
            total[name] = total.get(name, 0) + q
        got = list(total.items())
        for name, q in got:
            WEALTH.set_holding(name, q, _cls(name), src="scanned")
        for name in LEFT_OUT:                         # (counted by an older version: it goes with this save)
            if got and WEALTH.holding(name) > 0:
                WEALTH.set_holding(name, 0, _cls(name), src="scanned")
        if got:
            self._w_tell(f"Scan stash: saved {len(got)} stack count{'s' if len(got) != 1 else ''}.", "ok")
            lg = SETTINGS.get("league")
            if lg:
                threading.Thread(target=self._w_prices_then_snapshot, args=(lg, "scanned"), daemon=True).start()
        self.refresh_wealth(force=True)
