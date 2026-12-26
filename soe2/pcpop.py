"""2.113.0: the Price check overlay - the price check in a card over the game.

Where the price shows › "Price check overlay" (Settings › Price checking, Price Checks' top row, the card's gear - one
setting, pc_popup): your price check key copies the hovered item (one press = one copy, as always) and, instead of
showing the app (drawer build: "In the app" opens the Drawer quietly), a card opens over the game at a spot you
choose - drag it by its title, resize it from any edge; both are remembered. It takes the overlay's Style.

The card: the item (name in its rarity color; rarity, class, base, item level, quality, corrupted), the price and
how sure it is, the mods searched with their ticks (a tick changes the search; Search again runs it), and the cheapest
listings - each a one-line summary that opens to the whole item (implicits, every mod, corrupted). Search again,
Trade site and Open in app sit at the bottom.

Typing: click into a Min / Max box and the card takes the keyboard (Enter searches again); click back into the
game and it has the keyboard again. 3.0.1 (the Min / Max boxes did not take typing): every box takes it - the
item's own boxes (item level, quality, sockets) never asked for the keyboard, only the mods' did; on Windows the card's
window is made one that can have it (overlaywin.take_keyboard); a gray box ticks its row and puts the cursor in it; the
box keeps the keyboard when the card is drawn again; the card waits only while you type (a key since the last search
- after Enter it shows what was found); closing the card hands the keyboard back to the game.

Close key (2.121.1, feedback): Esc by default, as PoE Overlay closes its dialogs - only while the card is open and the
game (or the card) is in front, and that press is used up (the game's menu doesn't open). Set it on Settings › Keybinds or
with the card's ⚙ (Card settings: the close key, where the price shows, All price check settings…).

Privacy: seller names show as on the app's card (public on the trade site). The app keeps no account name (3.0.7),
so it can't tell your own listings apart.
GGG ToS: the key presses the game's copy once (overlay.py, as before); the card only shows what the app found.
Works the same on Windows and Linux / Hyprland (an OverlayWindow: topmost, follows the game)."""
import sys
import tkinter as tk
from tkinter import ttk

from . import buglog, gearicon
from .config import SETTINGS, save_json
from .style import C, MOD_COL, trade_icon
from .net import SLOW_DOWN, rate_blocked_text
from .ratewatch import RL_WORD
from .core import searchwhy
from .core.searchforms import left_out

def ilvl_matters(it):
    """Round 18: does a listing's item level matter for this item (gear, jewels, bases)? Not for waystones (their
    tier says it), tablets, gems, currency or uniques."""
    it = it or {}
    return not (it.get("waystone") or it.get("rarity") in ("Currency", "Gem", "Unique") or it.get("class") == "Tablet"
                or (it.get("search") or {}).get("gem"))


def socket_words(it):
    """2.125.5: an item's socket letters in words -> " (2 augment, 1 jewel)" or ""."""
    t = it.get("socket_types") or ""
    parts = [f"{n} {w}" for n, w in ((t.count("S"), "augment"), (t.count("J"), "jewel")) if n]
    return f" ({', '.join(parts)})" if parts else ""


KIND_WORD = {"Implicit": "Implicit", "Enchant": "Enchant", "Rune": "Augment"}   # (as the item card in the app says it)
KIND_COL = {"Implicit": "implicit", "Rune": "rune", "Enchant": "enchant", "Prefix": "explicit", "Suffix": "explicit",
            "Total": "pseudo"}
W0, H0 = 520, 600                 # the first size (then yours)


def affix_tier(m):
    """Your mod's tier as the trade site writes it: P1 for a prefix, S2 for a suffix, C for a crafted mod (owner,
    6 Dec: as the app shows it); "" for the rest."""
    sid = str(m.get("sid") or "")
    if sid.startswith("crafted.") or "crafted" in (m.get("flags") or ()):
        return "C"
    t = m.get("tier")
    if t in (None, "") or not str(t).isdigit():
        return ""
    return {"Prefix": "P", "Suffix": "S"}.get(m.get("kind") or "", "T") + str(t)


MOD_STRIPS = ("IMPLICIT", "PREFIXES", "SUFFIXES", "MODS SEARCHED", "PSEUDO TOTALS")   # card C's strips, in order
from .ovcard.tokens import WELL_TITLE_BG as STRIP_BG   # the strip's band: the design system's title band


def strip_of(m):
    """Which of card C's strips a mod goes under: its index in MOD_STRIPS."""
    k = m.get("kind")
    if k in ("Implicit", "Enchant", "Rune") or m.get("skill"):  # r214 owner: Grants Skill is the base's implicit
        return 0
    if k == "Prefix":
        return 1
    if k == "Suffix":
        return 2
    if k == "Total":
        return 4
    return 3


def fz(P, n, head=False, tick=False):
    """A font size for the card: the overlay style's points, or in the Card look the locked pixel sizes
    (ovcard/tokens.py, owner 5 Dec: 15 px text, 11 px section headers)."""
    if P.get("look") != "card":
        return n
    from .ovcard import tokens as T
    if head:
        return -T.HEAD_PX
    if tick:
        return -(T.BODY_PX + 1)
    return -T.BODY_PX if n >= 10 else -(T.BODY_PX - 1)


def hd(P, text):
    """A section header's text: in the Card look spaced wide, as the design system asks."""
    if P.get("look") != "card":
        return text
    from .ovcard.tokens import tracked
    return tracked(text)


def centered_geo(r, part=0.8, width=None):
    """(x, y, w, h): the card centered on r = (x, y, w, h), part of its height tall (owner: 80%)."""
    gx, gy, gw, gh = r
    w = int(width or W0)
    h = max(260, int(gh * part))
    return int(gx + (gw - w) / 2), int(gy + (gh - h) / 2), w, h


def card_layout():
    """Card C is the only layout (owner pick, A106): the other Styles left the cog menu."""
    return "card"


def beside_on():
    """Do the listings sit beside the item? Else under it. Quick settings › Listings."""
    return bool(SETTINGS.get("pc_beside"))


def pop_on():
    return bool(SETTINGS.get("pc_popup", False))


def ink(c, bg):
    """A game color (rarity, mod kind) made readable on this card: on a light card the light
    blues / greens / yellows are darkened, same hue, until they reach 4.5 : 1 against it. Dark styles: as is."""
    from .style import contrast, mix
    try:
        if contrast(c, bg) >= 4.5:
            return c
        out = c
        for t in (0.15, 0.3, 0.45, 0.6, 0.75):
            out = mix(c, "#000000", t)
            if contrast(out, bg) >= 4.5:
                return out
        return out
    except Exception:
        return c


# r135 owner: a search that finds nothing says it looked at recent listings only, unless Listed is Any Time
PAST = {"1hour": "the past hour", "3hours": "the past 3 hours", "12hours": "the past 12 hours", "1day": "the past day",
        "3days": "the past 3 days", "1week": "the past week", "2weeks": "the past 2 weeks", "1month": "the past month",
        "2months": "the past 2 months"}


def listed_now(rec):
    """This item's Listed choice (the trade site's value): its own, else your last pick."""
    from .trade import listed_default
    return (rec.get("opts") or {}).get("listed") or listed_default()


def waiting_text():
    """r140 owner: "Waiting in line…" with how long, when the app holds a search back to stay under the limits."""
    from .net import LIMITER
    try:
        wait = int(LIMITER.state().get("wait") or 0)
    except Exception:
        wait = 0
    return f"Waiting in line… {wait} s" if wait >= 2 else "Waiting in line…"


def near_limit_text():
    """The rate limit warning, before the app has to hold searches back: RL_NEAR at 2 or fewer searches left."""
    from .net import LIMITER
    from .ratewatch import RL_NEAR
    try:
        used, cap = LIMITER.own_use("search")
    except Exception:
        return ""
    return RL_NEAR.format(used=used, max=cap, window="5 minutes") if cap and used >= cap - 2 else ""


def none_found(rec):
    """r138 owner: "No recent listings found" while Listed looks back a while; Any Time: "No listings found"."""
    return "No recent listings found" if PAST.get(listed_now(rec)) else "No listings found"


WHEEL_TAG = "SoePcPopWheel"
CARD_TITLE = "Price check"          # its window's title: the one window there is


class PricePopup:
    """Mixin on the App."""

    # ---------------------------------------------------------------- the window
    GEO_KEY = "pc_pop_geo_341"           # 3.4.1: a new key, so a size saved by an older build is not used
    GEO_BESIDE = "pc_pop_geo_beside"     # each layout keeps its own place and size

    def _pcpop_geo_key(self):
        return self.GEO_BESIDE if beside_on() else self.GEO_KEY

    def pcpop_geo(self):
        """Where the card opens. Owner, 3.4.1: 80% of the game's (else the screen's) height, centered on it, until
        you move or resize the card; then where you left it."""
        g = SETTINGS.get(self._pcpop_geo_key())
        if isinstance(g, (list, tuple)) and len(g) == 4 and int(g[3]) > 0:
            return tuple(int(v) for v in g)
        try:
            from .alerts_page import game_rect
            r = game_rect()
        except Exception:
            r = None
        if not r:
            r = (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        geo = centered_geo(r, width=min(2 * W0 + 100, r[2]) if beside_on() else None)
        try:                                              # owner, 5 Dec: 80% of the monitor's height, not the game's
            from .ovplace import monitor
            l_, t_, r_, b_ = monitor(self.root, r[0] + r[2] // 2, r[1] + r[3] // 2)
            h = max(260, int((b_ - t_) * 0.8))
            geo = (geo[0], t_ + (b_ - t_ - h) // 2, geo[2], h)
        except Exception:
            buglog.caught()
        if isinstance(g, (list, tuple)) and len(g) == 4:  # (its height reset once: your place and width stay)
            geo = (int(g[0]), int(g[1]), int(g[2]), geo[3])
        return geo

    def pcpop_close(self):
        self._pcpop_cancel()
        w, self.pp_win = getattr(self, "pp_win", None), None
        self.pp_rid, self.pp_up = None, False
        back, self._pp_back = getattr(self, "_pp_back", None), None
        self._pp_typed, self._pp_refocus = False, None
        card, self.pp_card = getattr(self, "pp_card", None), None
        pane, self.pp_list = getattr(self, "pp_list", None), None
        for part in (card, pane):
            try:
                if part is not None:
                    part.cancel()
            except Exception:
                buglog.caught()
        try:
            if w is not None and back:                    # 3.0.1: you typed in a box - the game gets the keyboard back
                w.give_keyboard_back(back)
        except Exception:
            buglog.caught()
        self._pcpop_one()                                 # (last, and always: whatever failed above, it goes)

    def _pcpop_one(self):
        """Owner, 25 Dec 2026: pressing Ctrl+D twice left two price check windows. There is one price check
        window, the one the app holds. A second press while the first window was still being made, or a close that failed
        halfway, left one behind that nothing could reach: every window but the held one goes here."""
        for w in getattr(self.root, "winfo_children", list)():               # (overlaywin's own list leaves the price card out)
            try:
                if getattr(w, "_title", "") == CARD_TITLE and w is not getattr(self, "pp_win", None) and w.winfo_exists():
                    w.destroy()
            except tk.TclError:
                pass

    def pcpop_show(self, rec):
        """Open (or refill) the card for this item."""
        if rec is None:
            return None
        if getattr(self, "pp_rid", None) != rec["id"]:
            self.pp_open = set()                          # (which listings are opened - a new item starts closed)
            self._pp_typed, self._pp_refocus = False, False      # (3.0.1: no box of the item before keeps the keyboard)
        self.pp_rid = rec["id"]
        self._pcpop_cancel()                              # (a refresh asked for the item before: not over this one)
        w = self._pcpop_window()
        if getattr(self, "pp_rid", None) != rec["id"]:
            return w                                      # (a newer press filled it while this window was made)
        self.pcpop_fill(rec)
        return self._pcpop_up(w)

    def _pcpop_up(self, w):
        self.pp_up = True                                 # (read by the keyboard watcher: the close key works now)
        from .overlaywin import foreign_foreground
        game = foreign_foreground()                       # 3.0.1: the game in front as the card opens - it gets the
        if game:                                          # keyboard back when the card closes, if you typed in it
            self._pp_game = game
        try:
            first = not w.winfo_ismapped()
        except (tk.TclError, AttributeError):
            first = False
        if first:
            self._pcpop_first_show(w)
        else:
            w.show()
        try:
            w.lift()
        except tk.TclError:
            pass
        return w

    def _pcpop_first_show(self, w):
        """r213 owner, the card drew and then drew again: a closed card had no width yet, so its text wrapped narrow,
        then rewrapped and moved once it showed. It opens unseen, lays out and wraps at its real width, then shows
        once, finished."""
        try:
            was = float(w.attributes("-alpha"))
            w.attributes("-alpha", 0.0)
        except (tk.TclError, ValueError):
            was = None
        w.show()
        try:
            if w.state() != "withdrawn":
                w.update_idletasks()
                if sys.platform == "win32" and hasattr(w, "_win_style"):
                    w._win_style(None)                   # (the one-step drawing is set before it is seen)
                if self.pp_cv.winfo_width() > 1:
                    self._pcpop_settle_now(self.pp_cv.winfo_width())
                    w.update_idletasks()
        except (tk.TclError, AttributeError):
            pass
        if was is not None:
            try:
                w.attributes("-alpha", was)
            except tk.TclError:
                pass

    def _pcpop_settle_now(self, width):
        """The card lays out at this width now, with no wait; nothing is left to lay out later."""
        for card, cv in ((getattr(self, "pp_card", None), None), (getattr(self, "pp_list", None), getattr(self, "pp_cv2", None))):
            if card is not None:
                card.cancel()
                card.relayout(cv.winfo_width() if cv is not None else width)

    def pcpop_palette(self):
        """The card's colors in the overlay style now: the Card layout has its own look, owner 5 Dec."""
        from .overlaywin import pal
        P = pal()
        if card_layout() == "card":
            from .ovcard.cardart import palette as card_palette
            P = card_palette(P)
        return P

    def _pcpop_window(self):
        """The card's window - the one that's open, or a new one."""
        from .overlaywin import OverlayWindow, pal
        w = getattr(self, "pp_win", None)
        if w is not None:
            try:
                if not w.winfo_exists():
                    w = self.pp_win = None
            except tk.TclError:
                w = self.pp_win = None
        if w is None:
            P = self.pcpop_palette()

            def moved(x, y, ww, hh):
                SETTINGS[self._pcpop_geo_key()] = [int(x), int(y), int(ww), int(hh)]
                save_json("settings.json", SETTINGS)
            w = OverlayWindow(self.root, CARD_TITLE, "⚖", self.pcpop_geo(), opacity=255, locked=False,
                              min_size=(320, 260), on_close=self.pcpop_close, on_moved=moved, follow_game=True,
                              no_activate=False, resizable=True, lockable=False, palette=P,   # (Min / Max: typing)
                              extra=[(gearicon.GEAR, self.ov_quick_prices, "Price check settings")],
                              composited=False, outline_resize=False,   # r215 owner: the outline looked generic;
                              resize_sync=True)
                              # composited painting clashes with a see-through window, so neither is used
            other = getattr(self, "pp_win", None)
            if other is not None:                         # (a second press made one while this one was being made)
                w.destroy()
                return other
            self.pp_win, self.pp_P = w, P
            self._pcpop_one()
            w.bind("<Escape>", lambda _e: self._pcpop_esc(), add="+")    # (the card has the keyboard: Min / Max)
            w.resize_mode, w.resize_step = "sync30", 24    # r218 owner: D felt best; steps cut the reflow jitter
            self._pcpop_frame(w, P)
        return w

    # ---------------------------------------------------------------- 2.127.0: currency and lineage gems
    def pcpop_rates(self, name, qty, each, src):
        """2.127.0 (feedback: Ctrl+D on currency items should show the current common exchange rates): a currency
        (or a lineage gem, or anything poe.ninja's exchange lists) in the card - what one is worth in the
        currencies people trade in, what a Divine / Exalted Orb buys of it, and the stack's worth."""
        self.pp_rid, self.pp_open = None, set()
        self._pcpop_cancel()                              # (a refresh asked for an item: not over the rates)
        w = self._pcpop_window()
        self.pcpop_rates_fill(name, qty, each, src)
        return self._pcpop_up(w)

    def _pcpop_rates_frame(self):
        """The rates view's own page on the canvas, in place of the price check card."""
        cv = self.pp_cv
        card, self.pp_card = getattr(self, "pp_card", None), None
        if card is not None:
            card.clear()
        if self.pp_side:                                 # (a currency has no listings here)
            self.pp_right.grid_remove()
            self.pp_win.body.columnconfigure(1, weight=0, uniform="")
        old = getattr(self, "pp_rates", None)
        if old is not None:
            old.destroy()
        cv.delete("rates")
        inner = tk.Frame(cv, bg=self.pp_P.get("bg_base", self.pp_P["bg"]))
        cv.create_window(0, 0, window=inner, anchor="nw", width=max(1, cv.winfo_width()), tags=("rates",))
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=(0, 0, e.width, e.height)))   # resize-ok: sets the scroll region only
        self.pp_rates = inner
        return inner

    def _pcpop_rates_off(self):
        rates, self.pp_rates = getattr(self, "pp_rates", None), None
        if rates is not None:
            rates.destroy()
            self.pp_cv.delete("rates")
            if self.pp_side:
                self.pp_win.body.columnconfigure(1, weight=1, uniform="halves")
                self.pp_right.grid()

    def pcpop_rates_fill(self, name, qty, each, src):
        from .pricefmt import fmt_div
        from .rates import RATES
        P, foot = self.pp_P, self.pp_foot
        inner = self._pcpop_rates_frame()
        for c in list(foot.winfo_children()):
            c.destroy()
        self._pp_foot_sig = None
        self.pp_boxes, self._pp_refocus = {}, None
        body, head = P.get("body") or P["font"], P.get("hfont") or P["font"]
        self.pp_rate_labels = []

        def lab(parent, text, fg=None, size=10, bold=False, font=None, **pk):
            l_ = tk.Label(parent, text=text, bg=parent["bg"], fg=fg or P["text"], anchor="w", justify="left",
                          font=(font or body, size, "bold") if bold else (font or body, size))
            l_.pack(fill="x", **pk)
            self.pp_rate_labels.append(l_)
            return l_
        lab(inner, name + (f"  ×{qty:,}" if qty > 1 else ""), fg=P["big"], size=13, bold=True, font=head,
            pady=(8, 0), padx=16)
        lab(inner, "Going rate" + (f" · {src}" if src else ""), fg=P["muted"], size=9, padx=16)
        box = tk.Frame(inner, bg=P.get("field", P["bg"]), highlightthickness=1, highlightbackground=P["line"])
        box.pack(fill="x", padx=16, pady=(8, 0))
        if each is None:
            lab(box, "Not found on poe.ninja.", padx=8, pady=8)
            return
        lab(box, "1 ≈ " + fmt_div(each), fg=P["big"], size=16, bold=True, font=head, padx=8, pady=(8, 0))
        worth, buys = RATES.common(each, RATES.key(name.replace(" ", "-")))
        if worth:
            lab(box, "1 = " + "  ·  ".join(worth), size=10, padx=8, pady=(4, 0))
        if buys:                                           # what one of the dear ones buys of this
            lab(box, "  ·  ".join(buys), fg=P["muted"], size=9, padx=8, pady=(4, 0))
        if qty > 1:
            lab(box, f"Your {qty:,}: ≈ {fmt_div(each * qty)}", bold=True, padx=8, pady=(8, 0))
        tk.Frame(box, bg=box["bg"], height=8).pack(fill="x")
        self._pcpop_btn("Open Exchange Rates", self._pcpop_rates_page).pack(side="right")

    def _pcpop_rates_page(self):
        try:
            self.app_show("rates", focus=True, why="pcpop")      # (a click on the card: the app may take the keyboard)
        except Exception:
            self.log_error("opening Exchange Rates")

    # ---------------------------------------------------------------- the close key (2.121.1)
    def pc_close_hotkey(self, vk, ctrl, alt, shift):
        """Keyboard watcher thread: your close key while the card is open and the game is in front -> close it (the
        press is used up). Anywhere else the key does its usual job."""
        if not getattr(self, "pp_up", False):
            return False
        from .overlay import parse_key, game_active, POE_TITLE
        k = parse_key(SETTINGS.get("pc_close_key", "Esc") or "")
        if not k or k != (vk, ctrl, alt, shift):
            return False
        if not game_active((getattr(self, "overlay", None) and self.overlay.cfg.get("poe_title")) or POE_TITLE):
            return False
        self.ui_q.put(("pcclose",))
        return True

    def ev_pcclose(self):
        if getattr(self, "ov_quick_win", None) is not None:      # Quick settings open over it: that goes first
            return self.ov_quick_close()
        self.pcpop_close()

    def _pcpop_esc(self):
        """Esc while the card itself has the keyboard (typing a Min / Max) - when Esc is your close key."""
        from .overlay import parse_key
        if parse_key(SETTINGS.get("pc_close_key", "Esc") or "") == (0x1B, False, False, False):
            self.ev_pcclose()

    def pcpop_beside(self, on):
        """Quick settings › Listings: the open card changes to that layout."""
        if on == beside_on():
            return
        rec = self.records.get(getattr(self, "pp_rid", None))
        self.pcpop_close()
        SETTINGS["pc_beside"] = bool(on)
        save_json("settings.json", SETTINGS)
        if rec is not None:
            self.pcpop_show(rec)

    def _pcpop_frame(self, w, P):
        """The scrolling body, one canvas the card is drawn on (its bar in the style's colors), and the button row
        under it."""
        st = ttk.Style(self.root)
        name = "PcPop.Vertical.TScrollbar"
        st.configure(name, background=P["line"], troughcolor=P.get("field", P["bg"]), bordercolor=P["bg"],
                     arrowcolor=P["muted"], lightcolor=P["line"], darkcolor=P["line"], gripcount=0, arrowsize=12)
        st.map(name, background=[("active", P["accent"]), ("pressed", P["accent"])])
        from . import soft                       # rule 24: thin and round, in the overlay style's colors
        soft.scrollbar_style(self.root, st, name, soft.rgb(self.root, P["muted"]), ns="pcpop",
                             strong=soft.rgb(self.root, P["accent"]))
        base = P.get("bg_base", P["bg"])                   # owner, 5 Dec: the Card look's window color
        self.pp_side = beside_on()                         # owner, 24 Dec: the item at the left, its listings at the right
        left = w.body
        if self.pp_side:
            for c in (0, 1):
                w.body.columnconfigure(c, weight=1, uniform="halves")
            w.body.rowconfigure(0, weight=1)
            left, right = tk.Frame(w.body, bg=base), tk.Frame(w.body, bg=base)
            left.grid(row=0, column=0, sticky="nsew")
            right.grid(row=0, column=1, sticky="nsew")
            self.pp_right = right
        foot = tk.Frame(left, bg=base)
        foot.pack(fill="x", side="bottom", padx=8, pady=8)
        self.pp_foot = foot
        lines = tk.Frame(left, bg=base, height=1)        # owner, 25 Dec: a press that can't search says why, here
        lines.pack(fill="x", side="bottom", padx=8)
        from .core.changemark import legible                 # Worm, 25 Dec 2026: "make it red so it stands out as an alert,
        self.pp_alert = legible(C["red"], base, P["text"])    # set please wait to orange and the rate limited message to red"
        for name_, ink_ in (("pp_why", P["text"]), ("pp_wait", legible(C["orange"], base, P["text"]))):
            lab = tk.Label(lines, text="", bg=base, fg=ink_, font=(P.get("body") or P["font"], fz(P, 9)), anchor="w", justify="left",
                           wraplength=460)
            lab._pack = {"fill": "x", "pady": (8, 0)}
            setattr(self, name_, lab)
        tail = tk.Frame(left, bg=base)                   # card C: the price and listing options, fixed above
        tail.pack(fill="x", side="bottom", padx=8)         # the buttons, outside the scrolling body
        self.pp_tail = tail
        tk.Frame(left, bg=P.get("divider", P["line"]), height=1).pack(fill="x", side="bottom")
        box = tk.Frame(left, bg=base)
        box.pack(fill="both", expand=True)

        def scroller(box):
            cv = tk.Canvas(box, bg=base, highlightthickness=0, bd=0)
            sb = ttk.Scrollbar(box, orient="vertical", command=cv.yview, style=name)
            cv.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
            cv.pack(side="left", fill="both", expand=True)
            return cv, sb
        cv, sb = scroller(box)
        cv.bind("<Configure>", lambda e: self._pcpop_resized(e.width, e.height))   # resize-ok: keeps the newest width, lays out once per idle turn
        cv2 = scroller(right)[0] if self.pp_side else None
        if cv2 is not None:
            cv2.bind("<Configure>", lambda e: self.pp_list and self.pp_list.resized(e.width, e.height))   # resize-ok: as the left half

        def wheel(e):
            d = -1 if (getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4) else 1
            at = cv2 if cv2 is not None and str(e.widget).startswith(str(right)) else cv
            if at.yview() != (0.0, 1.0):                   # Tk moves a card shorter than its window past its top
                at.yview_scroll(d * 3, "units")
            return "break"
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            w.bind_class(WHEEL_TAG, ev, wheel)
        self._pcpop_wheel_tags(w)
        self.pp_cv, self.pp_sb, self.pp_card, self.pp_rates = cv, sb, None, None
        self.pp_cv2, self.pp_list = cv2, None

    @staticmethod
    def _pcpop_wheel_tags(wdg):
        """3.3.0 owner (the wheel stopped scrolling): an app-wide wheel binding made later replaced ours. Every
        widget in the card carries our own bind tag instead, so nothing else can take the wheel from it."""
        try:
            tags = wdg.bindtags()
            if WHEEL_TAG not in tags:
                wdg.bindtags((WHEEL_TAG,) + tuple(tags))
            for ch in wdg.winfo_children():
                PricePopup._pcpop_wheel_tags(ch)
        except tk.TclError:
            buglog.caught()

    def _pcpop_under(self, e):
        w = getattr(self, "pp_win", None)
        try:
            x, y = w.winfo_rootx(), w.winfo_rooty()
            return w.winfo_ismapped() and x <= e.x_root < x + w.winfo_width() and y <= e.y_root < y + w.winfo_height()
        except (tk.TclError, AttributeError):
            return False

    def _pcpop_resized(self, width, tall=0):
        """The body's width changed: the card lays out again at the next idle turn, with the newest width only."""
        card = getattr(self, "pp_card", None)
        if card is not None:
            card.resized(width, tall)
        rates = getattr(self, "pp_rates", None)
        if rates is not None:
            try:
                self.pp_cv.itemconfigure("rates", width=width)
                for lbl in getattr(self, "pp_rate_labels", ()):
                    lbl.configure(wraplength=max(160, width - 40))
            except tk.TclError:
                buglog.caught()


    # ---------------------------------------------------------------- what it shows
    def pcpop_refresh(self, rec):
        """The item on Price Checks changed (searched, priced, a tick): the card follows if it shows that item.
        Another Price Checks item shown in the app while the card is open: the card shows that one too."""
        if rec is None or getattr(self, "pp_win", None) is None or getattr(self, "_pp_own_change", False):
            return
        if rec["id"] != getattr(self, "pp_rid", None):
            if not (getattr(self, "pp_up", False) and getattr(self, "pp_rid", None) is not None
                    and rec.get("src") == "pc"):
                return
            self.pp_rid, self.pp_open = rec["id"], set()  # (a new item starts with its listings closed)
        if getattr(self, "_pp_job", None):
            return

        def go():
            self._pp_job = None
            if self._pcpop_typing():                      # (never under your typing - try again in a moment. 3.0.1:
                self._pp_job = self.root.after(400, go)   #  only while you type: a box that just keeps the keyboard
                return                                    #  after Enter / Search again no longer holds the card back)
            # (feedback: another price check showed the one before's Miscellaneous Yes / No): the item the card shows
            # NOW - a refresh asked for the item before must never fill the card over the new one
            cur = self.records.get(getattr(self, "pp_rid", None))
            if cur is not None and getattr(self, "pp_win", None) is not None:
                self.pcpop_fill(cur)
        self._pp_job = self.root.after(60, go)

    def _pcpop_cancel(self):
        """A refresh waiting to run: dropped (the card is filled or closed right now)."""
        job, self._pp_job = getattr(self, "_pp_job", None), None
        if job:
            try:
                self.root.after_cancel(job)
            except Exception:
                from . import buglog
                buglog.caught()

    def pcpop_fill(self, rec):
        """Card C for this record: drawn on the canvas once per item, changed in place after that."""
        top = self.pp_cv.yview()[0] if getattr(self, "pp_card", None) is not None else 0.0
        self._pcpop_rates_off()
        self._pcpop_fill_card(rec, self.pp_P)
        self._pcpop_buttons(rec, top)

    def _pcpop_buttons(self, rec, top):
        """Search, Trade Site and Open in app under the card (both layouts)."""
        from .pricecheck_page import search_tip, search_word
        self._pcpop_say(rec)
        sig = (rec.get("id"), search_word(rec))
        if self.pp_foot.winfo_children() and getattr(self, "_pp_foot_sig", None) == sig:
            self.root.after_idle(lambda: self._pcpop_after(top))     # the same buttons: kept, no redraw
            return
        self._pp_foot_sig = sig
        for c in self.pp_foot.winfo_children():
            c.destroy()
        from .style import Tooltip
        go = self._pcpop_btn(search_word(rec), lambda: self._pcpop_go(rec), primary=True)     # (owner: ↔ Broaden
        go.pack(side="left")                                                             # Search - one step a click)
        go._search_tip = Tooltip(go, search_tip(rec))
        self.pp_go = go
        self.search_buttons.add(go, lambda: rec if self.records.get(rec["id"]) is rec else None, search_word, line=self.pp_wait)
        tb = self._pcpop_btn("Trade Site", lambda: (self.open_rec_trade(rec), self._pcpop_say(rec)))
        trade_icon(tb, color=tb.cget("fg"), size=14).pack(side="left", padx=(8, 0))
        self._pcpop_btn("Open in app", lambda: self._pcpop_in_app(rec)).pack(side="right")
        fav = self._pcpop_btn("☆", lambda: (self.pc_add_fav(rec, fav), self._pcpop_star(rec, fav)))
        fav.pack(side="left", padx=(8, 0))
        self._pcpop_star(rec, fav)
        self.root.after_idle(lambda: self._pcpop_after(top))
        want, self._pp_refocus = getattr(self, "_pp_refocus", None), None
        if want:
            self._pcpop_refocus(*want)

    def _pcpop_say(self, rec):
        """One line over the buttons: why this item wasn't searched, or, in red, the mods that were left out."""
        lab, why = self.pp_why, searchwhy.why(rec)
        text = why or left_out(rec)
        lab.config(text=f"! {text}" if text else "", fg=self.pp_P["text"] if why else self.pp_alert)
        if text:
            lab.pack(**lab._pack)
        else:
            lab.pack_forget()

    def _pcpop_star(self, rec, btn):
        """☆ Favorite as on Price Checks, the star alone here."""
        on = bool(rec.get("fav") and self.favs().get(rec["fav"]))
        btn.config(text="★" if on else "☆", state="normal")

    def _pcpop_fill_card(self, rec, P):
        """Card C: the item, its price, its rows and the listings, as the canvas card shows them. A price refresh,
        a tick or more listings change it in place."""
        from . import pccard_feed as feed
        from .ovcard.canvascard import CanvasCard
        from .ovcard.tokens import ICON_PX
        from .pricecheck_page import cur_label, listing_facts, own_flags
        from .pricefmt import fmt_div
        from .trade import ago, mod_impact
        it = rec.get("item") or {}
        shown = [m for m in it.get("mods") or [] if m.get("text")]
        mods = [m for m in shown if m.get("kind") != "Rune"]         # (the head counts the item's own)
        ticked = {id(m) for m in self.pc_ticked(rec)} or {
            id(m) for m in mods if m.get("sid") and mod_impact(rec, m) != "ignore"}
        st, listings = rec.get("state"), []
        if st == "done" and rec.get("est") is not None:
            _e, total, n = self.pc_entries(rec)
            price, basis = "≈ " + fmt_div(rec["est"]), f"{min(n, 5) or n} cheapest of {total}"
        else:
            price = {"pricing": waiting_text() if "s" in waiting_text()[-2:] else "Searching the trade site…", "error": rec.get("label") or "Couldn't search",
                     "done": "Not searched" if searchwhy.why(rec) else none_found(rec)}.get(st, waiting_text())
            if st == "error" and str(rec.get("label") or "").startswith(SLOW_DOWN):    # rate limited
                price = rate_blocked_text() or RL_WORD
            basis = ""
        if st == "done":
            mine = self._pcpop_your_mods()
            for e in self.pc_entries(rec)[0]:
                f = listing_facts(e)
                amt, cur = f["price"] if f.get("price") else (None, None)
                row = feed.listing(f, mine, len(mine or ()), f"{amt:g} {cur_label(cur)}" if amt is not None
                                   else "?", ago(f["ts"]) if f.get("ts") else "")
                if amt is not None:                          # r140 owner: the number and the currency's picture
                    from .listingcard import cur_icon
                    row.update(amt=f"{amt:g}", cur=cur_label(cur), cur_img=cur_icon(self, cur, 1.2))
                listings.append(row)
        from .ovcard import tokens as T
        from .pricecheck_page import art_url
        rcol = T.RARITY.get(it.get("rarity"))  # owner, 4 Dec: the name in its rarity color, the picture
        pic = None
        if SETTINGS.get("pc_art", True) and hasattr(self, "pc_art"):
            pic = self.pc_art(art_url(it.get("name") if str(it.get("rarity") or "").lower() == "unique"
                                      else it.get("base")), px=ICON_PX)
        warn = near_limit_text()                         # r140 owner: a warning before the limit, not after
        if warn:
            basis = f"{basis}\n{warn}" if basis else warn
        item = feed.item(rec, mods, ticked, price, basis, own_flags(rec), rcol, pic)
        item["msg"] = not basis
        item["msg_ink"] = self.pp_alert if st == "error" and str(rec.get("label") or "").startswith(SLOW_DOWN) else None
        item["estimate"] = st == "done" and rec.get("est") is not None
        if not item["msg"]:                                # owner, 5 Dec: the price's currency at the right
            from .listingcard import cur_icon
            unit = str(price).split()[-1] if price else ""
            cur = {"div": "divine", "exalted": "exalted", "chaos": "chaos"}.get(unit)
            item["cur_img"] = cur_icon(self, cur, 2.0) if cur else None
        item["id"], item["rec"] = rec.get("id"), id(rec)
        item["more"] = self.pc_more_word(rec) if st == "done" and hasattr(self, "pc_more_word") else ""
        item["on_more"] = lambda: (self.pc_more(rec), self.pcpop_fill(rec))
        self._pp_compact = (rec, shown)                       # (what the card's callbacks act on: this fill's item)
        card = getattr(self, "pp_card", None)
        if card is None:
            card = self.pp_card = CanvasCard(self.pp_cv, P, app=self, tail_parent=getattr(self, "pp_tail", None),
                                             opts_slot=lambda slot: self._pcpop_options(slot, self._pp_compact[0]),
                                             beside=self.pp_side)
        if self.pp_side:
            from .ovcard.listpane import ListPane
            if self.pp_list is None:
                self.pp_list = ListPane(self.pp_cv2, P, app=self)
            self.pp_list.show(item, listings, {})
        rows = self._pcpop_rows(rec, shown)
        if card.signature(item, rows) != card._sig:      # built again: a box you're in keeps the keyboard
            if getattr(self, "_pp_refocus", None) is None:
                self._pp_refocus = self._pcpop_box_focused()
            self._pp_allboxes = {}
        card.show(item, listings, rows)
        self.pp_ticks = card.shown_ticks()
        self.pp_boxes = {b: e for b, e in self._pp_allboxes.items() if card.is_shown(e)}
        self.pp_props = card.refs.get("props_boxes", {}) if rows["opened"] else {}
        var = getattr(self, "pp_rarity", None)
        if rows.get("rarity") is not None and var is not None:
            from .searchopts_page import default_opts
            from .trade import RARITY_CHOICES
            now = {**default_opts(it), **(rec.get("opts") or {})}.get("rarity")
            var.set(next((n for n, v in RARITY_CHOICES if v == now), RARITY_CHOICES[0][0]))
        self._pcpop_wheel_tags(self.pp_cv)

    def _pcpop_rows(self, rec, mods):
        """The card's rows for this fill, with what a tick, a fold, a box and a drag do here."""
        from .ovcard import cardrows
        P = self.pp_P
        it = rec.get("item") or {}
        props, nset = None, 0
        if it.get("gear") and it.get("rarity") != "Currency":    # r140 owner: uniques too
            # r134 owner: a white or blue base had no Item rarity, Base type or Item level on the overlay
            props, nset = cardrows.prop_rows(rec, it)

            def changed():
                rec["changed"] = True
                self.dirty = True
            flags, nflags = cardrows.flag_rows(rec, it, self._card_misc_keys(it))
            props, nset = props + flags, nset + nflags
            for r in props:
                if r.get("flag"):                            # a click goes any, only, none, and any again
                    r["drag"] = lambda to, k=r["flag"]: (
                        self.search_opt_set(rec, k, "yes" if to else "any", redraw=False), changed())
                    r["apply"] = lambda _to, k=r["flag"], n=r["next"]: (
                        self.search_opt_set(rec, k, n, redraw=False), changed())
                elif r["key"] == "p.base":
                    r["apply"] = lambda to: (self.search_opt_set(rec, "base", "same" if to else "class", redraw=False),
                                             changed())
                else:
                    r["apply"] = (lambda to, k=r["prop"], h=r["have"]: (
                        self.search_opt_set(rec, k, {"min": h} if to else None, redraw=False), changed()))
        rows, vals = cardrows.mod_rows(self, rec, mods, P) if mods else ([], False)
        for r in rows:
            r["apply"] = (lambda _to, mm=r["mod"]: self.card_remove_added(rec, mm)) if r["added"] else \
                lambda to, mm=r["mod"]: self.toggle_mod(rec, mm, to)
            if r["only"]:
                r["only"]["apply"] = lambda to, mm=r["mod"]: self.card_only(rec, mm, to)
        return {"rec": rec, "props": props, "nset": nset, "mods": rows, "vals": vals,
                "opened": getattr(self, "pp_props_open", None) == rec.get("id"),
                "fold": lambda: self._pcpop_fold(rec),
                "rarity": (lambda parent: self._pcpop_rarity(parent, rec))
                if props is not None and hasattr(self, "card_rarity_pick") else None,
                "wire_mod": lambda boxes, r, t: self._pcpop_vals(boxes, rec, r["mod"]),
                "wire_prop": lambda boxes, r, t: self._pcpop_prop_boxes(boxes, rec, r["prop"], r["apply"]),
                "drag": (self._pcpop_drag_start, self._pcpop_drag_over, self._pcpop_drag_end)}

    def _pcpop_fold(self, rec):
        """r136 owner: Base and Properties folded until opened; r138: folded again for each new item."""
        self.pp_props_open = None if getattr(self, "pp_props_open", None) == rec.get("id") else rec.get("id")
        self.pcpop_fill(rec)

    def _pcpop_rarity(self, parent, rec):
        """r134 owner: Item rarity on the overlay too, the app's choices."""
        from .searchopts_page import default_opts
        from .trade import RARITY_CHOICES
        P = self.pp_P
        cur = {**default_opts(rec.get("item") or {}), **(rec.get("opts") or {})}
        names = [n for n, _v in RARITY_CHOICES]
        var = tk.StringVar(value=next((n for n, v in RARITY_CHOICES if v == cur.get("rarity")), names[0]))
        cb = self._pcpop_combo(parent, P, var, names, 16, P.get("body") or P["font"])

        def pick(_e=None, v=var):
            self.card_rarity_pick(rec, dict(RARITY_CHOICES)[v.get()])
            rec["changed"] = True
            self.pcpop_fill(rec)
        cb.bind("<<ComboboxSelected>>", pick)
        self.pp_rarity = var
        return cb

    def _pcpop_options(self, slot, rec):
        """Card C: Listed within, Price in and Listings above Search, the trade site's own choices. A pick marks
        the card changed; Search runs it."""
        from .trade import CURRENCY_CHOICES, LISTED_CHOICES, STATUS_CHOICES, listing_default_set
        if (rec.get("item") or {}).get("rarity") == "Currency":
            return
        P = self.pp_P
        body = P.get("body") or P["font"]
        o = rec.get("opts") or {}
        from .trade import listing_rules
        status_now = o.get("status") or listing_rules()[0]
        rows = (("listed", "Listed within", LISTED_CHOICES, listed_now(rec)),
                ("currency", "Price in", CURRENCY_CHOICES, o.get("currency")),
                ("status", "Listings", STATUS_CHOICES, status_now))
        for c in range(3):
            slot.columnconfigure(c, weight=1, uniform="opts")
        self.pp_opts = {}
        for c, (key, word, choices, now) in enumerate(rows):
            tk.Label(slot, text=word, bg=slot["bg"], fg=P["muted"], font=(body, fz(P, 8))).grid(
                row=0, column=c, sticky="w", padx=(0 if c == 0 else 4, 0))
            names = [n for n, _v in choices]
            var = tk.StringVar(value=next((n for n, v in choices if v == now), names[0]))
            cb = self._pcpop_combo(slot, P, var, names, 10, body)
            cb.grid(row=1, column=c, sticky="ew", padx=(0 if c == 0 else 4, 0))

            def pick(_e=None, k=key, v_=var, ch=choices):
                self.search_opt_set(rec, k, dict(ch)[v_.get()], redraw=False)
                listing_default_set(k, dict(ch)[v_.get()])
                self._pcpop_changed(rec)
            cb.bind("<<ComboboxSelected>>", pick)
            self.pp_opts[key] = var
        self.pp_listed = self.pp_opts["listed"]

    def _pcpop_combo(self, parent, P, var, names, width, body):
        """Every dropdown in the card window: one place, one style (owner, 5 Dec - no native dropdowns)."""
        cb = ttk.Combobox(parent, textvariable=var, values=names, state="readonly", width=width,
                          font=(body, fz(P, 9)))
        if P.get("look") == "card":
            from .ovcard.cardart import combo_style, combo_list
            cb.configure(style=combo_style(self.root))
            combo_list(cb, body)
        else:                                          # owner d64: the Overlay look on every theme, never white
            ov = getattr(self, "ov_combo", None)
            if ov:
                ov(cb)
            cb.configure(font=(body, fz(P, 9)))
        return cb

    def _pcpop_btn(self, text, cmd, primary=False, enabled=True):
        """A button in the overlay's Style (not the app theme's): the main one filled with its accent."""
        P = self.pp_P
        if not enabled:
            bg, fg, line = P["bg"], P["muted"], P["line"]
        elif primary and P.get("primary_bg"):              # owner, 5 Dec: the Card look's dark ember button
            bg, fg, line = P["primary_bg"], P["primary_fg"], P["primary_line"]
        elif primary:
            bg, fg, line = P["accent"], P.get("on_fg") if P.get("skin") and P.get("on_bg") == P["accent"] else P["bg"], P["accent"]
        else:
            bg, fg, line = P.get("off_bg", P["bg"]), P.get("btn_fg", P["text"]), P.get("btn_line", P["line"])
        size = -13 if P.get("btn_px") else 10              # owner, 5 Dec: 28 px buttons, 13 px text
        b = tk.Label(self.pp_foot, text=text, bg=bg, fg=fg, padx=12, pady=4, highlightthickness=1,
                     highlightbackground=line, font=(P.get("body") or P["font"], size, "bold" if primary else "normal"),
                     cursor="hand2" if enabled else "")
        if enabled:
            b.bind("<Button-1>", lambda _e: cmd())
            b.bind("<Enter>", lambda _e: b.config(highlightbackground=P["accent"]))
            b.bind("<Leave>", lambda _e: b.config(highlightbackground=line))
        return b

    def _pcpop_after(self, top):
        try:
            self.pp_cv.yview_moveto(top)
        except (tk.TclError, AttributeError):
            buglog.caught()

    def _pcpop_your_mods(self):
        """Your item's mods for Compare (Price Checks' Compare switch), or None."""
        try:
            from . import youritem as YI
            rec = self.records.get(self.pp_rid)
            return YI.shapes(self, rec) if rec is not None and YI.compare_on() else None
        except Exception:
            return None

    def _pcpop_prop_boxes(self, boxes, rec, key, tick):
        """A property's Min and Max: the same rec["opts"] the app's card changes (search_opt_set); Enter searches
        again; a click in a gray box ticks its row first."""
        P = self.pp_P

        def keep(_e=None, k_=key, b=boxes):
            vals = {}
            for k2, e2 in b.items():
                t = e2.get().strip()
                try:
                    vals[k2] = int(float(t)) if t else None
                    e2.config(highlightbackground=P["line"])
                except ValueError:
                    e2.config(highlightbackground=C["red"])
                    return False
            vals = {k2: v2 for k2, v2 in vals.items() if v2 is not None}
            before = (rec.get("opts") or {}).get(k_)
            self.search_opt_set(rec, k_, vals or None, redraw=False)
            if (rec.get("opts") or {}).get(k_) != before:
                self._pcpop_changed(rec)
            return True
        for k, e in boxes.items():
            e.keep = keep                                 # tests call it, as on the mods' boxes
            e.bind("<KeyRelease>", keep)
            e.bind("<Return>", lambda _e, kp=keep: self._pcpop_enter(rec, kp))
            self._pcpop_box(e, ("prop", key, k),           # 3.0.1: a click here takes the keyboard
                            lambda t=tick: (t(True), self.pcpop_fill(rec)))

    def _pcpop_vals(self, boxes, rec, m):
        """Min / Max for one mod, as on the app's card: what the search uses; typing changes it for this item (the same
        m["uval"] the app's card keeps); Enter searches again."""
        from .ovcard.cardrows import mod_box_values
        P = self.pp_P
        auto = mod_box_values(m)[3]

        def keep(_e=None):
            vals = {}
            for key, e in boxes.items():
                t = e.get().strip().replace(",", ".")
                try:
                    vals[key] = float(t) if t else None
                    e.config(highlightbackground=P["line"])
                except ValueError:
                    e.config(highlightbackground=C["red"])
                    return False
            if vals["min"] is not None and vals["max"] is not None and vals["min"] > vals["max"]:
                boxes["max"].config(highlightbackground=C["red"])
                return False
            norm_auto = {k: (None if auto.get(k) is None else float(auto[k])) for k in ("min", "max")}
            before = m.get("uval")
            if vals == norm_auto:
                m.pop("uval", None)
            else:
                m["uval"] = vals
                for e in boxes.values():
                    e.config(highlightbackground=P["accent"])
            if m.get("uval") != before:
                self._pcpop_changed(rec)
            return True
        for key, e in boxes.items():
            e.keep = keep                                 # (tests call it: no window manager there to focus a box)
            e.bind("<KeyRelease>", keep)
            e.bind("<Return>", lambda _e: self._pcpop_enter(rec, keep))
            self._pcpop_box(e, ("mod", id(m), key), lambda: self._pcpop_tick(rec, m, True))
        return boxes

    def _pcpop_changed(self, rec):
        """3.0.6 (owner: the button kept saying Broaden after a value was typed): a box you changed is a filter change -
        the orange button says Search immediately (the card isn't drawn again, so the box keeps the keyboard)."""
        rec["changed"] = True
        self.dirty = True
        go = getattr(self, "pp_go", None)
        if go is None:
            return
        from .pricecheck_page import search_tip, search_word
        try:
            go.config(text=search_word(rec))
            tip = getattr(go, "_search_tip", None)
            if tip is not None:
                tip.text = search_tip(rec)
        except tk.TclError:
            pass

    def _pcpop_go(self, rec):
        """Search again / ↔ Broaden Search: what you typed is searched, and the card shows what it found."""
        self._pp_typed = False
        return self.pc_search_go(rec)

    # ---------------------------------------------------------------- 3.0.1: typing in a Min / Max box
    def _pcpop_box(self, e, box_id, tick):
        """Every Min / Max box: a click takes the keyboard (a gray one ticks its row first), a key marks typing."""
        e._pp_id = box_id
        self._pp_allboxes = getattr(self, "_pp_allboxes", None) or {}
        self._pp_allboxes[box_id] = e
        e.bind("<Button-1>", lambda _e, ee=e, t=tick: self._pcpop_box_click(ee, t), add="+")
        e.bind("<KeyPress>", self._pcpop_key, add="+")

    def _pcpop_box_click(self, e, tick):
        """A click in a Min / Max box: you can type in it. A gray box (its row not ticked) ticks its row - the card is
        drawn again with the box on - and the cursor goes in the new box."""
        try:
            gray = str(e.cget("state")) == "disabled"
        except tk.TclError:
            return None
        if gray:
            self._pp_refocus = (e._pp_id, True)
            tick()
            return "break"
        self._pcpop_type(e)
        return None

    def _pcpop_type(self, e):
        """The card takes the keyboard for typing - Windows: the card's window is made one that can have it and put
        in front (overlaywin.take_keyboard: a click on a window over the game may not hand it over). The window that
        had the keyboard (the game) gets it back when the card closes."""
        w = getattr(self, "pp_win", None)
        try:
            take = getattr(w, "take_keyboard", None)
            before = take(e) if take is not None else None
            back = before or getattr(self, "_pp_game", None)    # (the click itself may have given the card the
            if back:                                            #  keyboard already: then the game it opened over)
                self._pp_back = back
            if take is None:
                w.focus_force()
            e.focus_set()
        except (tk.TclError, AttributeError):
            pass

    def _pcpop_key(self, ev):
        """A key in a Min / Max box: you're typing - the card isn't drawn again under it until you search."""
        if ev.keysym not in ("Return", "KP_Enter", "Escape", "Tab", "ISO_Left_Tab"):
            self._pp_typed = True

    def _pcpop_enter(self, rec, keep):
        """Enter in a Min / Max box: search again with it; the box keeps the keyboard when the card is drawn again."""
        if not keep():
            return "break"
        self._pp_typed = False
        self.search_press([rec["id"]])                  # d66 A: one press, one search; a running one queues nothing
        return "break"

    def _pcpop_typing(self):
        """Are you typing in one of the card's boxes (a key since the last search, and the box has the keyboard)?"""
        return bool(getattr(self, "_pp_typed", False)) and self._pcpop_box_focused() is not None

    def _pcpop_box_focused(self):
        """(box id, False) of the Min / Max box that has the keyboard, or None."""
        w = getattr(self, "pp_win", None)
        try:
            f = str(w.tk.call("focus")) if w is not None else ""
        except tk.TclError:
            return None
        for box_id, e in (getattr(self, "pp_boxes", None) or {}).items():
            if f and str(e) == f:
                return box_id, False
        return None

    def _pcpop_refocus(self, box_id, take=False):
        """After the card is drawn again: the same box has the keyboard, the cursor at its end (once it's on screen -
        Tk gives an unmapped box the keyboard only when it shows)."""
        def go():
            e = (getattr(self, "pp_boxes", None) or {}).get(box_id)
            if e is None:
                return
            try:
                if not e.winfo_exists() or str(e.cget("state")) == "disabled":
                    return
                e.update_idletasks()
                if take:
                    self._pcpop_type(e)
                else:
                    e.focus_set()
                e.icursor("end")
            except tk.TclError:
                pass
        self.root.after_idle(go)

    def _pcpop_drag_paint(self, t, on):
        card = getattr(self, "pp_card", None)
        if card is not None and card.paint(t, on):
            card.relayout()

    def _pcpop_drag_start(self, t):
        """3.0.6 (owner: tick boxes by holding the left button and dragging across them - every box on the card, not
        just the mods): a press flips this box; every box the mouse then crosses takes that same state. The boxes
        are painted immediately; the search changes once, on release. t["apply"](on) changes the search."""
        self._pp_drag = {"to": not t["on"], "set": [t]}
        self._pcpop_drag_paint(t, self._pp_drag["to"])

    def _pcpop_drag_over(self, x, y):
        d = getattr(self, "_pp_drag", None)
        card = getattr(self, "pp_card", None)
        if not d or card is None:
            return
        t = card.tick_at(x, y)
        if t is None or t.get("added") or d["set"][0].get("added"):
            return                                       # (an added mod's ✕ takes a click of its own)
        if all(t is not u for u in d["set"]) and t["on"] != d["to"]:
            d["set"].append(t)
            self._pcpop_drag_paint(t, d["to"])

    def _pcpop_drag_end(self, rec):
        d, self._pp_drag = getattr(self, "_pp_drag", None), None
        if not d:
            return
        changed = [t for t in d["set"] if t["on"] != d["to"]]
        if not changed:
            return
        self._card_quiet = True                          # (the app's card redraws itself when it's shown)
        try:
            for t in changed:                            # (a flag in a drag is searched or not; its click has 3 states)
                (t.get("drag") if len(changed) > 1 and t.get("drag") else t["apply"])(d["to"])
        finally:
            self._card_quiet = False
        if changed[0].get("added"):                      # (taken off and searched again: nothing waits for Search)
            return self.pcpop_fill(rec)
        self._pp_own_change = True                       # 3.0.6 (owner round 17: the overlay still flickered on a
        try:                                             # tick): the app's card follows, but its pcpop_refresh would
            self.card_changed(rec)                       # draw this card again - it's already painted
        finally:
            self._pp_own_change = False
        if any(t.get("redraw") for t in changed):
            return self.pcpop_fill(rec)
        # 3.0.6 (owner: the card flickered on every tick - it was drawn again): painted in place - the boxes are
        # already ticked; their Min / Max turn on or off, and the button and the notice say Search
        for t in changed:
            t["on"] = d["to"]
            for e in (t.get("boxes") or {}).values():
                try:
                    e.config(state="normal" if d["to"] else "disabled")
                except tk.TclError:
                    pass
        self._pcpop_changed(rec)
        return None

    def _pcpop_tick(self, rec, mod, on):
        self.toggle_mod(rec, mod, on)
        self.card_changed(rec)
        self.pcpop_fill(rec)

    def _pcpop_in_app(self, rec):
        try:
            self.pc_show(rec)
            self.app_show("pricecheck", focus=True, why="pcpop")
        except Exception:
            self.log_error("opening Price Checks")
