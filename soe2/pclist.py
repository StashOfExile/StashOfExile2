"""Price Checks › the list of your checks (UI overhaul): every item you priced, newest first, down the left of the
page - a search box first, then All / Rare / Unique / Other, then one row per check (its name in its rarity's color,
what it is and when, its price and how many listings it came from).

r194 owner: "I want an item view or for the item view per each item to expand/collapse from clicking the item itself,
with a button for search if they want to search". A click opens the row in place to the price card and the item card,
read only, from what History saved; Search under them prices it again. The rows sit under date headings: histdates.

Drawn on one canvas so it follows the theme pack. GGG ToS: looks only - nothing here touches the game."""
import time
import tkinter as tk

from . import buglog
from . import themes as TH
from .style import C
from .ui import fieldmark

ROW_H = 58
HEAD_H = 34
KINDS = ("All", "Rare", "Unique", "Other")
# what the item card keeps on the app while it is drawn: put back after a History card, so the card on Check stays
CARD_STATE = ("card_rows", "card_vals", "card_opts", "card_tris", "card_onlys", "card_thumbs", "card_paint",
              "card_sections", "detail_card", "_card_order", "_card_quiet", "_card_no_price", "_card_k")


def ago(t, now=None):
    s = max(0, int((now or time.time()) - (t or 0)))
    return "just now" if s < 60 else f"{s // 60} min ago" if s < 3600 else f"{s // 3600} h ago" if s < 86400 \
        else f"{s // 86400} d ago"


def kind_of(rec):
    r = ((rec.get("item") or {}).get("rarity") or "").title()
    return r if r in ("Rare", "Unique") else "Other"


def matches(rec, q, kind):
    if kind != "All" and kind_of(rec) != kind:
        return False
    if not q:
        return True
    it = rec.get("item") or {}
    words = f"{it.get('name') or ''} {it.get('base') or ''} {it.get('rarity') or ''}".lower()
    return all(p in words for p in q.lower().split())


class PCList(tk.Frame):
    """PCList(parent, app). .paint() after the checks or the shown one change."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=C["panel"])
        self.app, self.kind, self.hover, self._rows = app, "All", None, []
        self.opened, self._cards, self._at, self._card_w = set(), {}, [], 0
        top = tk.Frame(self, bg=C["panel"], padx=12, pady=12)
        top.pack(fill="x")
        self.q = tk.StringVar()
        from tkinter import ttk                         # 3.3.0 owner: Clear history, up top beside the search
        self.clear_btn = ttk.Button(top, text="Clear history", command=self._clear_all)
        self.clear_btn.pack(side="right", padx=(8, 0))
        box = tk.Frame(top, bg=C["odd"], highlightthickness=1, highlightbackground=C["line"])
        box.pack(fill="x")
        tk.Label(box, text="⌕", bg=C["odd"], fg=C["muted"], font=("Segoe UI Symbol", 10)).pack(side="left", padx=(8, 0))
        self.entry = fieldmark.nolinks(
            tk.Entry(box, textvariable=self.q, bg=C["odd"], fg=C["text"], insertbackground=C["text"],
                     relief="flat", font=("Segoe UI", 10), highlightthickness=0, bd=0))
        self.entry.pack(side="left", fill="x", expand=True, padx=8, ipady=8)
        self.ph = tk.Label(box, text="Search your checks", bg=C["odd"], fg=C["muted"], font=("Segoe UI", 10))
        self.ph.bind("<Button-1>", lambda e: self.entry.focus_set())
        for ev in ("<FocusIn>", "<FocusOut>"):
            self.entry.bind(ev, lambda e: self._ph(), add="+")
        self.q.trace_add("write", lambda *_: (self._ph(), self.paint()))
        self.entry.bind("<Escape>", lambda e: self.q.set(""))
        self.after(200, self._ph)
        self.chips = tk.Canvas(self, height=36, bg=C["panel"], highlightthickness=0, bd=0)
        self.chips.pack(fill="x", padx=12)
        self.chips.bind("<Button-1>", self._chip_click)
        self.chips.bind("<Configure>", lambda e: self._paint_chips())
        TH.self_painted(self.chips)
        self.cv = tk.Canvas(self, bg=C["panel"], highlightthickness=0, bd=0)
        self.cv.pack(fill="both", expand=True, pady=(4, 0))
        TH.self_painted(self.cv)
        from .style import overflow_scrollbar          # the thin round bar, only while the list is longer than the page
        self.sb = overflow_scrollbar(self.cv, inside=True)
        TH.subscribe(lambda t: (self._cards_drop(), self.paint()), owner=self)
        self.cv.bind("<Configure>", self._configure)
        self.cv.bind("<Motion>", self._motion)
        self.cv.bind("<Leave>", lambda e: self._set_hover(None))
        self.cv.bind("<Button-1>", self._click)
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.cv.bind(ev, self._wheel)
        self.count = tk.Label(self, text="", bg=C["panel"], fg=C["muted"], font=("Segoe UI", 9), anchor="w", padx=12,
                              pady=8)
        self.count.pack(fill="x", side="bottom")
        from .chrome import EmptyState                  # d63 owner: no checks at all -> one sentence and one button
        self.empty = EmptyState(self, "", "", button=("Open Price Checks", self._open_check))

    def _open_check(self):
        sh = getattr(self.app, "shell", None)
        if sh is not None:
            sh.open_tab("pricecheck", "Check")

    def _empty_show(self, on):
        """No price check at all: the empty state over the list, kept and reused; else hidden."""
        if on:
            from .pricecheck_page import pc_key_label
            self.empty.set_text(f"No price checks yet.\nPress {pc_key_label()} on an item in game.")
            if not self.empty.winfo_manager():
                self.empty.place(in_=self.cv, relx=0.5, y=16, anchor="n")
        elif self.empty.winfo_manager():
            self.empty.place_forget()

    def _clear_all(self):
        from tkinter import messagebox
        if not self.app.pc_recs():
            return
        if messagebox.askyesno("Clear history", "Clear every check in History? Bulk Pricing and Favorites stay.",
                               parent=self):
            self.app.pc_clear()
            self.paint()

    def _ph(self):
        try:
            if self.q.get() or self.focus_get() is self.entry:
                self.ph.place_forget()
            else:
                self.ph.place(in_=self.entry, x=0, rely=0.5, anchor="w")
        except (tk.TclError, KeyError):
            pass

    # ---- All / Rare / Unique / Other
    def _paint_chips(self):
        t = TH.ST.theme
        cv = self.chips
        cv.delete("all")
        if t is None:
            return
        self._chip_hit = []
        x = 0
        from . import soft
        with TH.raw():
            chip = soft.chip_colors(t.c("surface"), t.c("text_muted"), t.c("text_strong"))
            for k in KINDS:
                on = k == self.kind
                tid = cv.create_text(0, 0, text=k, font=("Segoe UI", 9, "bold" if on else "normal"))
                w = cv.bbox(tid)[2] - cv.bbox(tid)[0] + 24
                cv.delete(tid)
                TH.round_rect(cv, x, 6, x + w, 30, 10, fill=chip["on" if on else "off"][0],
                              outline=t.c("accent") if on else chip["off"][1])
                cv.create_text(x + w / 2, 18, text=k, font=("Segoe UI", 9, "bold" if on else "normal"),
                               fill=t.c("text_strong") if on else t.c("text_muted"))
                self._chip_hit.append((x, x + w, k))
                x += w + 6

    def _chip_click(self, e):
        for x0, x1, k in getattr(self, "_chip_hit", []):
            if x0 <= e.x <= x1:
                self.kind = k
                self._paint_chips()
                self.paint()
                return

    # ---- rows
    def recs(self):
        try:
            return [r for r in self.app.pc_recs() if matches(r, self.q.get().strip(), self.kind)]
        except Exception:
            buglog.caught()
            return []

    def _wheel(self, e):
        step = (-1 if e.num == 4 else 1) if getattr(e, "num", None) in (4, 5) else (-1 if e.delta > 0 else 1)
        if self._height() > self.cv.winfo_height():
            self.cv.yview_scroll(step * 2, "units")

    def _height(self):
        return self._at[-1][1] if self._at else 0

    def _hit(self, e):
        """The check whose row is under the mouse; None on a heading or an open row's card."""
        y = self.cv.canvasy(e.y)
        for kind, y1, y0, r in self._at:
            if y0 <= y < y1:
                return r if kind == "rec" and y < y0 + ROW_H else None
        return None

    def _motion(self, e):
        r = self._hit(e)
        self._set_hover(r["id"] if r else None)

    def _set_hover(self, rid):
        if rid != self.hover:
            self.hover = rid
            self.cv.configure(cursor="hand2" if rid is not None else "")
            self.paint()

    def _click(self, e):
        """A row opens to its item; a second click closes it."""
        r = self._hit(e)
        if r is not None:
            self.toggle(r)

    def toggle(self, r):
        rid = r.get("id")
        if rid in self.opened:
            self.opened.discard(rid)
        else:
            self.opened.add(rid)
        self.paint()

    def search(self, r):
        """The open row's Search: the item on Check, priced again - only on that press."""
        try:
            (getattr(self.app, "pc_hist_open", None) or self.app.pc_show)(r)
            press = getattr(self.app, "search_press", None) or self.app.reprice   # r194: a second press sends nothing
            press([r["id"]])
        except Exception:
            buglog.caught()

    # ---- an open row: the price card and the item card, built once and kept while the row stays open
    def _configure(self, e):
        if self._card_w and abs(self._width() - 32 - self._card_w) >= 8:
            self._cards_drop()
        self.paint()

    def _width(self):
        return max(self.cv.winfo_width(), 120)

    def _cards_drop(self):
        for fr, win in self._cards.values():
            try:
                self.cv.delete(win)
                fr.destroy()
            except tk.TclError:
                pass
        self._cards = {}

    def _card(self, r):
        """-> (frame, window) for this check's open row: built hidden on the first open, then reused."""
        got = self._cards.get(r["id"])
        if got is not None:
            return got
        w = self._width() - 32
        self._card_w = w
        fr = tk.Frame(self.cv, bg=C["panel"])
        app = self.app
        kept = {k: getattr(app, k) for k in CARD_STATE if hasattr(app, k)}
        box = fr
        try:
            app._card_no_price, app._card_k = True, 1.0
            ns = app.price_card_build(fr)
            ns.frame.pack(fill="x", pady=(0, 8))
            app.price_card_paint(ns, r)
            box = tk.Frame(fr, bg=C["panel2"], padx=16, pady=12, highlightthickness=1, highlightbackground=C["line"])
            box.pack(fill="x")
            app._detail_card(box, r, r["item"], max(228, w - 2 * 16 - 2))
        except Exception:
            buglog.caught()
        finally:
            for k in CARD_STATE:
                if k in kept:
                    setattr(app, k, kept[k])
                elif hasattr(app, k):
                    delattr(app, k)
        _read_only(box)
        from tkinter import ttk
        row = tk.Frame(fr, bg=C["panel"])
        row.pack(fill="x", pady=(8, 0))
        btn = ttk.Button(row, text="Search", command=lambda: self.search(r))
        btn.pack(side="left")
        if hasattr(self.app, "search_line_add"):    # gray while its search runs, the wait line under it
            try:
                self.app.search_line_add(btn, fr, C["panel"], max(200, w - 16), lambda: r, lambda _r: "Search")
            except Exception:
                buglog.caught()
        win = self.cv.create_window(16, 0, window=fr, anchor="nw", width=w, state="hidden")
        fr.update_idletasks()                           # its height, once: the rows under it move down by it
        self._cards[r["id"]] = (fr, win)
        return fr, win

    def paint(self):
        try:                                               # i0502 #11: gray with no checks in History
            self.clear_btn.state(["!disabled"] if self.app.pc_recs() else ["disabled"])
        except (tk.TclError, AttributeError):
            buglog.caught()
        t = TH.ST.theme
        if t is None:
            return
        try:
            self._paint(t)
        except tk.TclError:
            pass

    def _entries(self, rows, now):
        from .core import histdates as HD
        try:
            from . import calendar_data as CAL
            starts = HD.league_starts(CAL.events(), now)
        except Exception:
            buglog.caught()
            starts = []
        return HD.entries(rows, now, starts)

    def _paint(self, t):
        cv = self.cv
        cv.delete("row")
        rows = self._rows = self.recs()
        ids = {r.get("id") for r in rows}
        for rid in [k for k in self._cards if k not in ids or k not in self.opened]:
            cv.itemconfigure(self._cards[rid][1], state="hidden")
        self.opened &= {r.get("id") for r in self.app.pc_recs()} if hasattr(self.app, "pc_recs") else ids
        w, now = self._width(), time.time()
        with TH.raw():
            cv.configure(bg=t.c("surface"))
            mut = t.c("text_muted")
            total = len(self.app.pc_recs()) if not rows and hasattr(self.app, "pc_recs") else 0
            self._empty_show(not rows and not total)
            if not rows and total:
                cv.create_text(12, 16, text="Nothing matches. Clear the search or pick All.", anchor="nw",
                               font=("Segoe UI", 9), fill=mut, width=w - 24, tags=("row",))
            y, self._at = 0, []
            for kind, x in self._entries(rows, now):
                y0 = y
                if kind == "rec":
                    y = self._paint_row(t, x, y, w, now)
                else:
                    y = self._paint_head(t, kind, x, y, w, now)
                self._at.append((kind, y, y0, x))
            cv.configure(scrollregion=(0, 0, w, max(y, cv.winfo_height())))
        allr = len(self.app.pc_recs()) if hasattr(self.app, "pc_recs") else 0
        self.count.config(text=f"{len(rows)} of {allr} checks" if len(rows) != allr else f"{allr} checks")

    def _paint_head(self, t, kind, x, y, w, now):
        """A date heading, or where a league started with its date."""
        from .calendar_data import h24
        from .core import histdates as HD
        cv = self.cv
        text = x if kind == "head" else "League start"
        col = t.c("text_muted") if kind == "head" else t.c("accent")
        cv.create_text(16, y + HEAD_H - 10, text=text.upper() if kind == "head" else text, anchor="sw",
                       font=("Segoe UI", 9, "bold"), fill=col, tags=("row",))
        if kind == "start":
            cv.create_text(w - 20, y + HEAD_H - 10, text=HD.stamp(x, now, h24()), anchor="se", font=("Segoe UI", 9),
                           fill=col, tags=("row",))
        cv.create_line(16, y + HEAD_H - 4, w - 16, y + HEAD_H - 4, fill=t.c("border", t.c("surface_high")),
                       tags=("row",))
        return y + HEAD_H

    def _paint_row(self, t, r, y0, w, now):
        """One check: its name and price, then what it is, its date and time and how long ago. Open: its cards."""
        from .calendar_data import h24
        from .core import histdates as HD
        from .pricefmt import fmt_div
        cv = self.cv
        it = r.get("item") or {}
        sel = getattr(self.app, "pc_rid", None)
        rar = {"Unique": t.c("unique", "#af6025"), "Rare": t.c("rare", "#ffff77"), "Magic": t.c("magic", "#8f9bff")}
        txt, mut, strong = t.c("text"), t.c("text_muted"), t.c("text_strong")
        rid = r.get("id")
        on, hov, opened = rid == sel, rid == self.hover, rid in self.opened
        if on or hov:
            TH.round_rect(cv, 8, y0 + 2, w - 8, y0 + ROW_H - 2, 8,
                          fill=t.c("selection") if on else t.c("hover", t.c("surface_high")), outline="", tags=("row",))
        if on:
            cv.create_rectangle(8, y0 + 12, 11, y0 + ROW_H - 12, fill=t.c("accent"), outline="", tags=("row",))
        cv.create_text(16, y0 + 18, text="▾" if opened else "▸", anchor="center", font=("Segoe UI", 9), fill=mut,
                       tags=("row",))
        name = it.get("name") or it.get("base") or "item"
        price = (fmt_div(r["est"]) if r.get("est") is not None and not r.get("skip") else
                 "…" if r.get("state") in ("queued", "pricing") else "No price")
        pid = cv.create_text(w - 20, y0 + 18, text=price, anchor="e", font=("Segoe UI", 10, "bold"),
                             fill=strong if price not in ("…", "No price") else mut, tags=("row",))
        px = cv.bbox(pid)[0] - 12
        cv.create_text(28, y0 + 18, text=name, anchor="w", font=("Segoe UI", 10, "bold"),
                       fill=rar.get((it.get("rarity") or "").title(), txt), width=max(40, px - 28), tags=("row",))
        sub = " ".join(v for v in ((it.get("rarity") or "").title(), it.get("base") if it.get("name") else "") if v)
        ts = r.get("time") or 0
        when = f"{HD.stamp(ts, now, h24())} · {HD.ago(ts, now)}"
        cv.create_text(28, y0 + 40, text=f"{sub + ' · ' if sub else ''}{when}", anchor="w", font=("Segoe UI", 9),
                       fill=mut, tags=("row",))
        n = r.get("total") if r.get("total") is not None else len(r.get("prices") or [])
        if n:
            cv.create_text(w - 20, y0 + 40, text=f"{n:,} listings", anchor="e", font=("Segoe UI", 9), fill=mut,
                           tags=("row",))
        if not opened or not r.get("item"):
            return y0 + ROW_H
        fr, win = self._card(r)
        cv.coords(win, 16, y0 + ROW_H + 4)
        cv.itemconfigure(win, state="normal")
        return y0 + ROW_H + 4 + fr.winfo_reqheight() + 12


def _read_only(w):
    """History shows the item as it was checked: its boxes and fields don't change it."""
    for c in w.winfo_children():
        try:
            if isinstance(c, tk.Canvas):
                c.configure(state="disabled")
                c.delete("cardfoldall", "cardaddmod")   # only clickable things look clickable
            elif isinstance(c, tk.Entry):
                c.configure(state="readonly", readonlybackground=c.cget("bg"))
            elif isinstance(c, (tk.Checkbutton, tk.Button)):
                c.configure(state="disabled")
            elif hasattr(c, "state") and c.winfo_class().startswith("T"):
                c.state(["disabled"])
        except tk.TclError:
            pass
        _read_only(c)
