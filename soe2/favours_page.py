"""2.128.0 Favours prices in the app (what the Ritual helper does): the read on a Read Key press (GGG policy, Nov 2026 -
it was a watcher thread), the price tags over the game, and learning a reward's picture when you price check it. The
reading itself is in favours.py. (The tribute reminder needed the window watched until it closed: it's gone.)
Switch: Overlay › Helpers › Ritual (3.0.6: Favours prices is not a switch of its own - the helper on is it on)."""
import os
import threading
import time
import tkinter as tk
from tkinter import font as tkfont

from . import buglog
from . import favours as FV
from . import mapprofit as MP
from .config import P
from .pricefmt import fmt_short

# issue #313: a press before the pictures the rewards are named by have arrived says so (favours_note)
NOTE_LOADING = "Item pictures still loading"
NOTE_LOADING_SUB = "Press again in a minute"
UNREAD = "? not read"          # B-4: a reward no picture names must not look skipped
LEARN_SECS = 120               # a price check this soon after the last read teaches a reward's picture
GRAB = (0.62, 0.80)            # the part of the game that is looked at (from its top-left): the window is there


def fv_log(line):
    try:
        d = P("ritual")
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, "favours_log.txt")
        if os.path.exists(f) and os.path.getsize(f) > 300_000:
            os.replace(f, os.path.join(d, "favours_log.old.txt"))
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {line}\n")
    except Exception:
        buglog.caught()



def tag_fit(text, short, room, px, measure, resize, smallest=9):
    """A price tag's text and type size so it stays inside its cell: the type shrinks a pixel at a time down to
    `smallest`; if it is still too wide and there is a short form, the short form at the first size.
    measure(text) -> width at the current size; resize(px) sets the size. -> (text, px)."""
    first = px
    while measure(text) > room and px > smallest:
        px -= 1
        resize(px)
    if measure(text) > room and short:
        px = first
        resize(px)
        text = short
        while measure(text) > room and px > smallest:
            px -= 1
            resize(px)
    return text, px


class FavoursPage:
    def favours_on(self):
        from . import features as FEAT
        return bool(self.ritual_cfg().get("on") and FEAT.on("overlay"))

    # ---------------------------------------------------------------- the pictures to compare with
    def favours_refs(self, fetch=False):
        """Build them (a background thread): the pictures learned on this PC and poe.ninja's pictures in the art cache
        (3.1: none ship with the app) - poe.ninja's exchange items only, and the ★ uniques."""
        from .wealth import WPRICES
        items = FV.ninja_items(getattr(WPRICES, "parts", None))
        self.fv_refs = FV.build_refs(items)
        wanted = FV.priced_uniques()                     # Worm, 20 Dec: every unique with a price, this league
        self.fv_stars = FV.star_refs(wanted=wanted)
        self.fv_belts = FV.belt_refs(wanted=wanted)
        return self.fv_refs

    # ---------------------------------------------------------------- a Read Key press (GGG policy, Nov 2026)
    def favours_look_job(self, ctx):
        """A Read Key press with the Ritual Favours window open: its rewards, read once from the press's one picture,
        get their price tags. The tags stay until your next press (the window may be closed by then - only a read
        could tell) or a new area."""
        if not self.favours_on() or ctx["area"] not in ("map", "other", None):
            return None
        try:
            ready = FV.title_template() is not None
        except Exception:
            ready = False
        if not ready:                                     # (no window title to look for: nothing to read - decided
            fv_log("the Favours title isn't learned yet and no OCR text reader can find it")    # before any picture)
            return None
        try:
            self.favours_prices_start()                   # (issue #313: no prices yet - asked for now, once)
            self.mp_art_fetch()                           # (3.1: poe.ninja's pictures into the art cache, once)
        except Exception:
            buglog.caught()
        from . import screenread as SR
        from .core import favours_gray as GR
        g = ctx["g"]
        gx, gy, gw, gh = g
        w, h = min(gw, int(GRAB[0] * gh * 16 / 9)), int(gh * GRAB[1])   # 3.0.6: left-anchored - ultrawide too

        def work():
            import cv2
            import numpy as np
            tpl = FV.title_template()
            if tpl is None:
                fv_log("the Favours title isn't learned yet and no text reader (OCR) can find it")
                return None
            if getattr(self, "fv_refs", None) is None:
                try:
                    self.favours_refs()
                except Exception as e:
                    fv_log(f"pictures: {e.__class__.__name__}: {e}")
            pic = SR.capture((gx, gy, gx + w, gy + h), "Favours prices")
            if pic is None:
                fv_log("no picture of the game for this press")
                return None
            img = np.ascontiguousarray(np.asarray(pic.convert("RGB"))[:, :, ::-1])     # (BGR, as the reader wants)
            win = FV.find_window(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), tpl, gh, gw)
            if win is None:
                fv_log("no Favours window found: " + (FV.WHY[0] or "no title in the picture"))
                from .core import favours_gate as FG     # R-A122: the grid, then the title word, on this picture
                win, why = FG.rescue(pic, gh, gw)
                fv_log(why)
            if win is None:
                return {"rows": []}
            grid = FV.grid_box(win)
            occ = FV.occupied(img, grid)
            refs = getattr(self, "fv_refs", None) or FV.Refs()
            rows, left, known_f, unknown_f, seen, maybes = [], [], [], [], [], []
            for r, c in FV.single_cells(occ):
                f = FV.cell_feats(img, grid, r, c)
                if f is None:
                    continue
                name, sc, _m = refs.best(f)
                if not name:                                  # 3.1: poe.ninja's picture, drawn as the game does
                    x, y, cw, ch = FV.cell_rect(grid, r, c)
                    whole = img[max(0, y):y + ch, max(0, x):x + cw]
                    gray = bool(whole.size) and GR.is_gray(whole)     # B-4: a deferred reward: its shape only
                    name = MP.look_match(whole, refs) if whole.size and not gray else None
                    if name:
                        sc = (refs.looks.rank(whole, 1) or [(0.0, None)])[0][0]
                    elif gray:
                        name, sc, near = GR.names(whole, refs.looks)
                        if near and not name:
                            maybes.append({"r": r, "c": c, "name": None, "maybe": near, "score": sc,
                                           "box": FV.cell_rect(grid, r, c)})
                            continue
                if name:
                    rows.append({"r": r, "c": c, "name": name, "score": sc, "box": FV.cell_rect(grid, r, c)})
                    known_f.append((f, name))
                    continue
                unknown_f.append(((r, c), f))
            tw = FV.twins(known_f, unknown_f)                 # 2.130.4: a copy of a named reward
            for (r, c), f in unknown_f:
                if (r, c) in tw:
                    rows.append({"r": r, "c": c, "name": tw[(r, c)][0], "score": tw[(r, c)][1],
                                 "box": FV.cell_rect(grid, r, c), "twin": True})
                    continue
                left.append((r, c))
                top = refs.ranked(f, 3)
                if top and top[0][0] > 0.45:                  # (2.129.0: the log says how close it came)
                    seen.append(f"{r},{c}: " + " / ".join(f"{n} {s_:.2f} {k}" for s_, n, k in top))
                maybe = FV.maybe_names(top)                  # 3.0.6: close, but not sure - "? up to" its highest
                near = FV.look_near(img, grid, r, c, refs)
                if near and near[0][0] > 0.45:
                    seen.append(f"{r},{c}: " + " / ".join(f"{n} {s_:.2f} art" for s_, n in near))
                if not FV.has_stack_number(img, grid, r, c):  # (owner: junk uniques need no identifying -
                    continue                                 # gear and a big item's pieces show no stack number)
                maybe = maybe or FV.look_twins(img, grid, r, c, refs)
                maybes.append({"r": r, "c": c, "name": None, "maybe": maybe, "unread": not maybe,
                               "score": top[0][0] if top else 0.0, "box": FV.cell_rect(grid, r, c)})
            dim = FV.find_dim(img, grid, occ, refs)           # B-4: rewards the color check takes for an empty cell
            rows += [{"r": r, "c": c, "name": n, "score": s_, "box": FV.cell_rect(grid, r, c)} for r, c, n, s_ in dim]
            belts = getattr(self, "fv_belts", None)
            for name, sc, box in FV.find_belts(img, grid, occ, FV.belt_refs() if belts is None else belts):   # ★, bigger
                rows.append({"name": name, "score": sc, "box": box, "belt": True})
            big = [x["box"] for x in rows if x.get("belt")]
            for name, sc, box in FV.find_stars(img, grid, left, getattr(self, "fv_stars", None) or FV.star_refs()):
                if not any(FV._overlap(box, b) for b in big):     # A96: a cell of a bigger ★ unique is not one
                    rows.append({"name": name, "score": sc, "box": box, "belt": True})
            starred = {tuple(x["box"]) for x in rows if x.get("belt")}
            rows += [m for m in maybes if tuple(m["box"]) not in starred]
            named = [x for x in rows if x.get("name")]
            fv_log(f"window read: {len(occ)} cells hold items, {len(named)} known ({len(tw)} as a copy of another, "
                   f"{len(dim)} dim) - " + ", ".join(f"{x['name']} ({x['score']:.2f})" for x in named[:16])
                   + (f"; not sure: {'; '.join(seen[:8])}" if seen else ""))
            return {"rows": rows, "last": (time.time(), g, grid, img), "unnamed": len(left)}
        work.found = lambda res: bool(res and "last" in res)        # (the read mark: the Favours window seen)

        def done(res):
            if res is None:
                return
            self.fv_last = res.get("last")                    # (price checking a reward teaches its picture)
            kx, ky = SR.ui_scale()                            # (read in real pixels; the tags go in the app's)
            gl, gt, gr, gb = SR.to_ui((gx, gy, gx + gw, gy + gh))
            self.ev_favours((gl, gt, gr - gl, gb - gt),
                            [dict(r, box=tuple(int(round(v * k)) for v, k in zip(r["box"], (kx, ky, kx, ky))))
                             for r in res["rows"]])
            if res.get("last") and self.favours_loading(res.get("unnamed") or 0):
                self.favours_note(NOTE_LOADING, NOTE_LOADING_SUB)      # issue #313: never without a word
        return "Favours prices", work, done

    # ---------------------------------------------------------------- issue #313: the first press, pictures on their way
    def favours_prices_start(self):
        """No prices loaded yet (the pictures' addresses come with them): ask for them on a background thread, once
        at a time, then for the pictures. No screen read: only downloads."""
        from .config import SETTINGS
        from .wealth import WPRICES
        lg = SETTINGS.get("league") or ""
        if getattr(WPRICES, "parts", None) or getattr(self, "_fv_prices_busy", False) or not lg:
            return False
        self._fv_prices_busy = True

        def done(_r):
            self._fv_prices_busy = False
            self.fv_refs = None                           # (built again with what arrived)
            self.mp_art_fetch()
        try:
            self.run_bg(lambda: WPRICES.ensure(lg), done)
        except Exception:
            self._fv_prices_busy = False
            buglog.caught()
        return True

    def favours_loading(self, unnamed=1):
        """True while what a reward is named and priced by is still on its way: the prices, or - with a reward this
        press couldn't name - pictures the downloader still waits for."""
        from .wealth import WPRICES
        if getattr(self, "_fv_prices_busy", False):
            return True
        if not getattr(WPRICES, "parts", None):
            return False                                  # (no prices and nothing asked: offline, not loading)
        art = getattr(self, "_mp_art", None)
        return bool(unnamed and art is not None and art.wait and art.misses < art.GIVE_UP)

    def favours_note(self, title, sub=""):
        """One card over the game and the same line in the status bar. -> the card, or None (no window)."""
        fv_log("said: " + title)
        try:
            self._say(f"Favours prices: {title}", 12)
        except Exception:
            pass
        if getattr(self, "root", None) is None:
            return None
        try:
            old, self.fv_note_win = getattr(self, "fv_note_win", None), None
            if old is not None and old.winfo_exists():
                old.destroy()
            from . import alertcard
            from .alerts_page import game_rect
            self.fv_note_win = alertcard.show(self.root, title, sub, color="#8ec5ff", mark="…", secs=8,
                                              game=game_rect(), tag="Favours prices", rank=4)
            return self.fv_note_win
        except Exception:
            buglog.caught()
            return None

    # ---------------------------------------------------------------- the tags
    def ev_favours(self, g, rows):
        if not rows:
            return self.favours_hide()
        from .config import SETTINGS
        from .wealth import WPRICES
        priced = []
        for row in rows:
            if row.get("unread"):                         # B-4: an item is there and no picture names it
                priced.append(dict(row, each=None))
                continue
            if row.get("maybe"):                          # 3.0.6: not sure - the highest it could be
                ps = [p for p in (WPRICES.named(n) for n in row["maybe"]) if p is not None]
                priced.append(dict(row, each=None, upto=max(ps) if ps else None))
                continue
            if row.get("belt"):                           # A86, BETA: a ★ unique's poe.ninja price, when current
                each = None
                if SETTINGS.get("ninja_uniques", True):
                    from .core import uniqueprice as UP
                    res = UP.lookup(WPRICES, row["name"])
                    each = res["div"] if res else None
                if each is None and row["name"] not in FV.expensive():     # no current price: only a dear one is a ★
                    row = dict(row, plain=True)
            else:
                each = WPRICES.named(row["name"])
            priced.append(dict(row, each=each))
        best = max((x for x in priced if x["each"] is not None), key=lambda x: x["each"], default=None)
        self.favours_show(g, priced, best)

    def favours_show(self, g, rows, best=None):
        """One small click-through tag per known reward, at the foot of its cell, in the overlay style's colors (like
        the Expedition helper's); the most valuable one in the warm color with a ★."""
        self.favours_hide()
        from .overlaywin import pal, skinned
        P_ = pal()
        gx, gy, _gw, gh = g
        ui = max(0.7, gh / 1440.0)
        size = -max(10, int(12 * ui))
        BG, TXT, MUT = P_["bg"], P_["text"], P_["muted"]
        WARM = P_["warn"] if skinned() else "#ffd25a"
        EDGE = P_["line"] if skinned() else "#3d5582"
        wins = []
        for row in rows:
            x, y, w, h = row["box"]
            if row.get("belt") and FV.starred(row.get("each")):  # Worm, 20 Dec: the ★ from 5 divines up
                txt, fg, edge = "★ " + fmt_short(row["each"]), WARM, WARM
            elif row.get("belt") and row.get("each") is not None:  # a cheaper unique: its price, plain
                txt, fg, edge = fmt_short(row["each"]), TXT, EDGE
            elif row.get("unread"):
                txt, fg, edge = UNREAD, MUT, EDGE
            elif row.get("belt") and not row.get("plain"):   # 2.129.0: Mageblood / Headhunter - worth a look, no price
                txt, fg, edge = "★ " + row["name"], WARM, WARM
            elif row.get("upto") is not None:             # 3.0.6: a look-alike - check it before you defer it
                txt, fg, edge = "? check · up to " + fmt_short(row["upto"]), WARM, WARM
            elif row["each"] is None:
                txt, fg, edge = "no price", MUT, EDGE
            else:
                txt, fg, edge = fmt_short(row["each"]), TXT, EDGE
            if row is best and not row.get("belt"):
                txt, fg, edge = "★ " + txt, WARM, WARM
            t = tk.Toplevel(self.root)
            t.withdraw()
            t.overrideredirect(True)
            try:
                t.attributes("-topmost", True)
            except tk.TclError:
                pass
            bold = row is best
            f = tkfont.Font(root=t, family="Segoe UI", size=size, weight="bold" if bold else "normal")
            # 3.4.6 owner, 6 Dec: a tag never covers the next cell - smaller type first, then the short form
            short = "? " + fmt_short(row["upto"]) if row.get("upto") is not None and not row.get("belt") else None
            txt, px = tag_fit(txt, short, w - 10, -size, f.measure, lambda n: f.configure(size=-n))
            tk.Label(t, text=txt, fg=fg, bg=BG, font=f, padx=4, pady=0, highlightthickness=1,
                     highlightbackground=edge).pack()
            t.update_idletasks()
            tw, th = t.winfo_reqwidth(), t.winfo_reqheight()
            t.geometry(f"+{int(gx + x + (w - tw) / 2)}+{int(gy + y + h - th - 2)}")
            t.deiconify()
            try:
                from .alerts_page import click_through, force_topmost
                click_through(t)
                force_topmost(t)
            except Exception:
                buglog.caught()
            # (2.128.1, feedback: show up in screenshots, screen share and streaming: not left out of captures)
            wins.append(t)
        self.fv_wins = wins or None

    def favours_hide(self):
        wins, self.fv_wins = getattr(self, "fv_wins", None), None
        for w in wins or ():
            try:
                w.destroy()
            except tk.TclError:
                pass

    # ---------------------------------------------------------------- learning a reward's picture
    def favours_copy_learn(self, text):
        """2.129.3 (feedback: omens, idols and Sacred Bloom went unpriced): any copy of a reward's text (Ctrl+C or
        your price check key) while the Favours window is open teaches its picture - exchange items (priced), and the
        uniques that get a ★ (A96: FV.expensive()). -> True if learned."""
        last = getattr(self, "fv_last", None)
        if not last:
            return False
        lines = [ln.strip() for ln in str(text or "").splitlines()]
        i = next((k for k, ln in enumerate(lines) if ln.startswith("Rarity:")), None)
        if i is None or i + 1 >= len(lines):
            return False
        rarity, name = lines[i][7:].strip(), lines[i + 1]
        if rarity == "Unique" and name not in FV.priced_uniques():
            return False
        if rarity not in ("Currency", "Unique", "Gem"):
            return False
        if time.time() - last[0] > LEARN_SECS:        # r184 owner: a teach that did nothing said nothing either
            if time.time() - last[0] < 15 * 60:         # only near a read, so other copies stay out of the log
                fv_log(f"not learned: {name}, copied {int(time.time() - last[0])} s after the last Read Key press, "
                       f"over {LEARN_SECS} s")
            return False
        return self.favours_learn(name)

    def favours_learn(self, name):
        """Your price check key on a reward while the Favours window is open: remember what it looks like (the cell
        under the mouse, from the last look). -> True if learned."""
        last = getattr(self, "fv_last", None)
        if not name or not last or time.time() - last[0] > LEARN_SECS:
            return False
        _t, g, grid, img = last
        try:
            from . import screenread as SR
            mx, my = SR.to_screen(self.root.winfo_pointerxy())     # (the picture is in real pixels)
        except tk.TclError:
            return False
        cs = grid[2]
        c, r = int((mx - g[0] - grid[0]) // cs), int((my - g[1] - grid[1]) // cs)
        if not (0 <= r < FV.ROWS and 0 <= c < FV.COLS):
            fv_log(f"not learned: {name}, the mouse was outside the Favours grid")
            return False
        x, y, w, h = FV.cell_rect(grid, r, c)
        if FV.backing(img[y + 6:y + int(h * FV.TOP), x + 6:x + w - 6]) is None:
            fv_log(f"not learned: {name}, cell {r},{c} showed no item in the last Read Key picture")
            return False
        if not FV.learn(name, FV.cell_crop(img, grid, r, c), FV.cell_inside(img, grid, r, c)):
            fv_log(f"not learned: {name}, cell {r},{c}: the picture couldn't be kept")
            return False
        fv_log(f"learned the picture of {name} (cell {r},{c})")
        threading.Thread(target=lambda: self.favours_refs(fetch=False), daemon=True).start()
        return True
