"""The cheapest listings as small in-game-style item cards (Price Checks, Bulk Pricing and Favorites share it).

Each listing: the base type's picture in its own column, in the middle of it (a rounded placeholder until it
arrives); beside it the item's name as the card's title (the unique's or the rare's name, in its rarity color) with the
base type muted next to it (under it when there's no room), "item level 82 · listed 1 d ago" muted under that; on the
right the price as the trade site has it - "2000 ×" and the currency's picture (poe.ninja's, from the art cache that
Exchange Rates fills - 3.1: no game pictures ship; its name in words when there is no picture, and on hover) - with the
"▸ Whole item" toggle under it; then the mods one per line (the tier tags in one column, the text in its mod color)
and the flags as chips. Whole item opens the item inside that card in the item card's own order and words
(names.CARD_SECTIONS): BASE AND PROPERTIES, REQUIREMENTS, AUGMENTS, ITEM FLAGS, MODS, PSEUDO FILTERS - only the
parts it has - headed as the item card heads its sections, the rows indented under them, labels muted and values
bright ("Quality" "+21%"), the seller's note as a quiet last row. 3.3.0 owner r73: the seller's account name
sits by the price - shown from the search, never saved (trade.scrub_raw). A click
anywhere on a card does what the toggle does.

Scale (soe2/cardscale.py): Price Checks' full window WIDE, Bulk Pricing BULK, else 1 - text never below MIN_PT.

UI rule 22: a search result draws the cards once; the toggle changes one card; a picture that arrives is put into its
placeholder (draw_art), the card is not built again. The pictures come from Price Checks' art cache (pc_art): loaded
in a thread, kept on disk - never a network call on the UI thread."""
import tkinter as tk
import tkinter.font as tkfont

from .cardscale import font_size
from .config import SETTINGS
from .style import C, MOD_COL, TagTip, Tooltip

PIC = 78                                    # the picture's box (the art cache's size)
BIG_PIC = 132                               # 3.3.0 owner: the wide card's picture - tall enough for 6 sockets
SOCK = 36                                   # a socket's ring; its rune fills SOCK - RUNE_PAD
RUNE_PAD = 8
# 3.3.0 owner (mockup A v2): the game's sockets - a thin dark metal rim round a black hole, the rune inside.
SOCK_RIM, SOCK_EDGE, SOCK_HOLE = "#3b3833", "#0d0c0a", "#060708"
ORN_COL, ORN_DIM = "#b98a3e", "#4a3c24"      # the gold lines between a card's sections (the game tooltip's)
# 3.3.0 owner (mockup "views, full screen"): Similar Listings in one of four views, picked in its header
VIEWS = ("One per row", "Two per row", "Tiles", "Compact")
TIP_BG = "#050505"
BAND_BG = "#211c12"                          # a listing's header strip (One / Two per row): dark gold
ROW_TINT = 0.13
TAG_KINDS = ("fractured", "desecrated", "crafted")


def _cols():
    """-> (value / rune blue, Bonded blue, {"P": prefix tier red, "S": suffix tier blue}). From the theme: fixed ones
    turned gray."""
    return C["blue"], _tint(C["blue"], 0.6, C["panel2"]), {"P": C["red"], "S": C["blue"]}
SHOWN_KINDS = ("explicit", "fractured", "desecrated", "crafted")
FLAG_COL = {"fractured": "fractured", "desecrated": "desecrated", "crafted": "crafted"}
OPEN, SHUT = "Less ▴", "Full Stats ▾"           # 3.3.0 owner: was "▸ Whole item"
WIDE = 620                                    # 3.3.0 owner: a list this wide shows every listing in full (no fold)
ATTR_COL = {"Str": "#e0574a", "Dex": "#7fd17f", "Int": "#6fa8ff"}     # the game's requirement colors
DMG_COL = {"physical": "#e6e1d6", "fire": "#e8604a", "cold": "#6fc3ff", "lightning": "#f2d36b", "chaos": "#c06bd8"}
TOTAL_COL = "#8fb4ff"                         # a total (DPS, Energy Shield, Armour, Evasion), as the game draws it
INDENT = 12                                 # Whole item: the rows under their section's heading
SEC_GAP = 12                                # Whole item: between two sections (the item card's gap)
CUR_PX = 22                                 # the currency's picture beside the price, at scale 1
# Whole item: a mod's kind in a word before it, as the item card says it ("Implicit · +10% to Fire Resistance")
KIND_WORDS = {"implicit": "Implicit", "enchant": "Enchant", "rune": "Rune", "fractured": "Fractured",
              "desecrated": "Desecrated"}


def kind_text(text, kind):
    w = KIND_WORDS.get(kind)
    return f"{w} · {text}" if w and not text.startswith(w) else text


UNID = ("", "Unidentified", "unid")     # price check owner: where an unidentified listing's mods would be, in red


def with_unid(f, mods):
    """An unidentified listing (the trade data says so) shows the word Unidentified in red where its mods would be,
    so it isn't taken for an item with no mods. Only the listing already fetched."""
    if "unidentified" in (f.get("flags") or ()) and not [m for m in mods if m[2] != "missing"]:
        return [UNID] + list(mods)
    return mods


def mod_color(kind):
    if kind in ("missing", "unid"):                      # (Compare: your mod the listing doesn't have; Unidentified)
        return C["red"]
    return MOD_COL.get(kind, MOD_COL["explicit"])


def tier_tip(tier):
    """"P1" -> "Prefix, tier 1 (1 is the best roll)" (the item card's hover)."""
    word = {"P": "Prefix", "S": "Suffix"}.get(tier[:1].upper(), "Mod")
    return f"{word}, tier {tier[1:] or tier} (1 is the best roll)"


def amount_text(f):
    """The price's number: "2000", "2.5" ("" when it has no price)."""
    if not f["price"]:
        return ""
    amt = f["price"][0]
    return str(int(amt)) if float(amt).is_integer() else str(amt)


def price_text(f):
    """The price in words: "2000 Divine Orb" (the price's hover; "no price")."""
    from .pricecheck_page import cur_label
    if not f["price"]:
        return "no price"
    return f"{amount_text(f)} {cur_label(f['price'][1])}"


def scale_for(app, v):
    """The cards' scale on this view: Price Checks' full window WIDE, Bulk Pricing BULK, else 1 (the Drawer)."""
    from .cardscale import BULK, WIDE
    if v is getattr(app, "pcv", None):
        try:
            return WIDE if app.pc_layout_wide() else 1.0
        except Exception:
            return 1.0
    if v is getattr(app, "bulkv", None):
        return BULK
    return 1.0


def cur_icon(app, cur, k=1.0):
    """The currency's picture: poe.ninja's icon from the art cache Exchange Rates fills (the same downloads and rules as
    there), or None - its name stands in (3.1, GGG ToS 7a: no game pictures ship with the app)."""
    from .pricecheck_page import cur_label
    from .rates_view import Icons, picture_paths, url_for
    size = max(14, int(round(CUR_PX * k)))
    box = app.__dict__.setdefault("_lc_cur_icons", {})
    if size not in box:
        def ready():                                  # new pictures arrived: the listings draw again (once)
            for v in (getattr(app, "pcv", None), getattr(app, "favv", None)):     # (Bulk: its next draw)
                fn = getattr(v, "redraw", None)
                if fn:
                    try:
                        fn()
                    except Exception:
                        pass
        box[size] = (Icons(app.root, ready, size=size), {"paths": None, "at": 0.0})
    icons, st = box[size]
    try:
        import time as _t
        if st["paths"] is None or _t.time() - st["at"] > 60:
            st["paths"], st["at"] = picture_paths(), _t.time()
        name = cur_label(cur)
        url = url_for(cur, st["paths"]) or url_for(name, st["paths"])
        return icons.get(url) if url else None
    except Exception:
        return None


def _place_art(cv, img):
    """Put the picture into its box (replacing the placeholder)."""
    cv.delete("ph")
    cv.delete("art")
    w, h = int(cv["width"]), int(cv["height"])
    cv.create_image(w // 2, h // 2, image=img, anchor="center", tags=("art",))
    cv._img = img
    cv.tag_raise("sock")                                 # (the sockets stay over the picture)


def _overlay_sockets(app, cv, f):
    """3.3.0 owner: the sockets over the item's picture, as the game draws them - two to a row, each showing what's in
    it (its own picture; hover: its name and what it gives); an empty one is an open ring."""
    n = int(f.get("sockets") or 0)
    if not n:
        return
    held = list(f.get("socketed") or [])
    icons = list(f.get("socket_icons") or [])
    effects = [t for _t, t, k in f.get("mods") or () if k == "rune"]
    cols = 1 if n == 1 else 2
    rows = (n + cols - 1) // cols
    w, h = int(cv["width"]), int(cv["height"])
    gap = 6
    size = max(14, min(SOCK, (h - 4) // rows - gap))      # (the small card's box keeps the old, smaller sockets)
    x0 = (w - (cols * size + (cols - 1) * gap)) // 2
    y0 = (h - (rows * size + (rows - 1) * gap)) // 2
    imgs = cv.__dict__.setdefault("_sock_imgs", [])
    for i in range(n):
        x, y = x0 + (i % cols) * (size + gap), y0 + (i // cols) * (size + gap)
        tag = f"sock{i}"
        # Why a dark rim round a black hole: the game's sockets read as holes in the item, not as buttons.
        rim = 3 if size >= 28 else 2
        cv.create_oval(x, y, x + size, y + size, fill=SOCK_RIM, outline=SOCK_EDGE, width=1, tags=("sock", tag))
        cv.create_oval(x + rim, y + rim, x + size - rim, y + size - rim, fill=SOCK_HOLE, outline="", tags=("sock", tag))
        url = icons[i] if i < len(icons) else ""
        if url:
            img = app.pc_art(url, px=size - RUNE_PAD, trim=True)
            if img is not None:
                imgs.append(img)
                cv.create_image(x + size // 2, y + size // 2, image=img, anchor="center", tags=("sock", tag))
            else:
                app.__dict__.setdefault("_lc_socks", {}).setdefault(url, []).append((cv, x, y, size, tag))
        name = held[i] if i < len(held) else "Empty socket"
        eff = effects[i] if i < len(effects) and i < len(held) and effects[i] != name else ""
        TagTip(cv, tag, f"{name}\n{eff}" if eff else name)


def _placeholder(cv):
    from . import themes as _th
    w, h = int(cv["width"]), int(cv["height"])
    _th.round_rect(cv, 1, 1, w - 1, h - 1, 8, fill=C["panel"], outline=C["line"], tags=("ph",))


def draw_art(app, done):
    """Pictures that arrived (urls) -> into their cards' boxes. Called from Price Checks' art poll."""
    pics = getattr(app, "_lc_pics", None) or {}
    for url in done:
        keep = []
        for cv in pics.get(url, ()):
            try:
                if not cv.winfo_exists():
                    continue
                keep.append(cv)
                img = app.pc_art(url, **({"px": cv._px} if getattr(cv, "_px", 0) else {}))
                if img is not None:
                    _place_art(cv, img)
            except tk.TclError:
                continue
        pics[url] = keep
    socks = getattr(app, "_lc_socks", None) or {}
    for url in done:
        for cv, x, y, size, tag in socks.pop(url, ()):
            try:
                if not cv.winfo_exists():
                    continue
                img = app.pc_art(url, px=size - RUNE_PAD, trim=True)
                if img is not None:
                    cv.__dict__.setdefault("_sock_imgs", []).append(img)
                    cv.create_image(x + size // 2, y + size // 2, image=img, anchor="center", tags=("sock", tag))
            except tk.TclError:
                continue


def _bind_all(w, fn):
    w.bind("<Button-1>", fn, add="+")
    try:
        w.config(cursor="hand2")
    except tk.TclError:
        pass
    for c in w.winfo_children():
        _bind_all(c, fn)


class _Look:
    """One card's fonts at its scale (text never below cardscale.MIN_PT)."""

    def __init__(self, k):
        self.k = k

    def f(self, size, *style):
        return ("Segoe UI", font_size(size, self.k)) + style

    def tier_w(self, root):
        """The tier tags' column: as wide as "P10" and a gap, so the mods' text lines up."""
        try:
            return tkfont.Font(root=root, font=self.f(9)).measure("P10") + 8
        except tk.TclError:
            return 32


def _mod_grid(parent, bg, mods, wrap, look, words=False):
    """The mods one per line: the tier tags (P1 / S1, with the item card's hover) in one column, the text in its mod
    color beside it (words: its kind in a word first, as the item card says it). -> the grid."""
    g = tk.Frame(parent, bg=bg)
    tw = look.tier_w(parent)
    g.columnconfigure(0, minsize=tw)
    g.columnconfigure(1, weight=1)
    for r, (tier, text, kind) in enumerate(mods):
        tg = tk.Label(g, text=tier, bg=bg, fg=C["muted"], font=look.f(9), anchor="w", bd=0, padx=0)
        tg.grid(row=r, column=0, sticky="nw")
        if tier:
            Tooltip(tg, tier_tip(tier))
        tk.Label(g, text=kind_text(text, kind) if words else text, bg=bg, fg=mod_color(kind), font=look.f(9),
                 anchor="w", justify="left", bd=0, padx=0, wraplength=max(80, wrap - tw)).grid(
            row=r, column=1, sticky="w", pady=(0, 2))
    return g


def _flag_row(parent, bg, flags, look, chips=True):
    """The flags as a mark and a word each (the game's order), in their colors (chips: each on its own fill)."""
    from .pricecheck_page import FLAG_MARKS, flag_text
    keys = [k for k, _m, _w in FLAG_MARKS if k in (flags or ())]
    if not keys:
        return None
    fr = tk.Frame(parent, bg=bg)
    for i, k in enumerate(keys):
        col_key = FLAG_COL.get(k)
        fg = MOD_COL[col_key] if col_key else (C["red"] if "corrupted" in k else C["text"])
        if chips:
            tk.Label(fr, text=flag_text({k}), bg=bg, fg=fg, font=look.f(9), padx=8, pady=0, highlightthickness=1,
                     highlightbackground=fg).pack(side="left", padx=(0, 4))     # 3.3.0 owner: a colored box, a word
        else:
            tk.Label(fr, text=flag_text({k}), bg=bg, fg=fg, font=look.f(9), bd=0, padx=0).pack(
                side="left", padx=(0 if not i else 12, 0))
    return fr


def _detail(parent, f, wrap, bg=None, look=None):
    """The whole item, as the item card has it: its sections in the card's order and words (only those it has),
    headed as the card heads them, the rows indented under them - labels muted, values bright; the seller's note
    last, quiet."""
    from .names import CARD_SECTIONS as SEC
    bg = bg or C["panel2"]
    look = look or _Look(1.0)
    box = tk.Frame(parent, bg=bg)
    mut, txt = C["muted"], C["text"]
    n = {"heads": 0}
    inner = max(120, wrap - INDENT)

    def head(key):
        """The section's heading, as the item card's (bold, the card's size and color); -> the rows' frame."""
        tk.Label(box, text=SEC[key], bg=bg, fg=txt, font=look.f(9, "bold"), anchor="w", bd=0, padx=0).pack(
            fill="x", pady=(SEC_GAP if n["heads"] else 0, 4))
        n["heads"] += 1
        rows = tk.Frame(box, bg=bg)
        rows.pack(fill="x", padx=(INDENT, 0))
        return rows

    def pairs(rows, items):
        """Label | value rows: the labels muted in one column, the values bright beside them."""
        g = tk.Frame(rows, bg=bg)
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        for r, (label, value) in enumerate(items):
            if value:
                tk.Label(g, text=label, bg=bg, fg=mut, font=look.f(9), anchor="w", bd=0, padx=0).grid(
                    row=r, column=0, sticky="nw", padx=(0, 12), pady=(0, 2))
                tk.Label(g, text=value, bg=bg, fg=txt, font=look.f(9), anchor="w", justify="left", bd=0, padx=0,
                         wraplength=max(80, inner // 2)).grid(row=r, column=1, sticky="w", pady=(0, 2))
            else:                                        # (a line that says it all: "Sockets: S S")
                tk.Label(g, text=label, bg=bg, fg=txt, font=look.f(9), anchor="w", justify="left", bd=0, padx=0,
                         wraplength=inner).grid(row=r, column=0, columnspan=2, sticky="w", pady=(0, 2))
    props = []
    if f.get("base"):
        props.append(("Base type", f["base"]))
    if f.get("ilvl"):
        props.append(("Item level", str(f["ilvl"])))
    for label, value, _aug in f.get("parts") or [(x, "", False) for x in f["props"]]:
        if value:
            props.append((label, value))
        elif any(ch.isdigit() for ch in label):          # (a line with its numbers in it; the bare class name -
            props.append((label, ""))                    # "Gloves" - is what Base type says)
    if props:
        pairs(head("props"), props)
    req = f.get("req_parts") or []
    if req:                                              # (as the card's REQUIREMENTS: Level 80 · Int 101)
        rows = head("req")
        line = tk.Frame(rows, bg=bg)
        line.pack(fill="x")
        for i, part in enumerate(req):
            label, _sp, value = part.rpartition(" ")
            tk.Label(line, text=label or part, bg=bg, fg=mut, font=look.f(9), bd=0, padx=0).pack(
                side="left", padx=(12 if i else 0, 4))
            if label:
                tk.Label(line, text=value, bg=bg, fg=txt, font=look.f(9), bd=0, padx=0).pack(side="left")
    aug = [m for m in f["mods"] if m[2] == "rune"]
    if aug:                                              # (owner: not deep in - the kind muted, the text bright)
        g = tk.Frame(head("aug"), bg=bg)
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        for r, (_tier, text, kind) in enumerate(aug):
            tk.Label(g, text=KIND_WORDS.get(kind, "Rune"), bg=bg, fg=mut, font=look.f(9), anchor="w", bd=0,
                     padx=0).grid(row=r, column=0, sticky="nw", padx=(0, 12), pady=(0, 2))
            tk.Label(g, text=text, bg=bg, fg=mod_color(kind), font=look.f(9), anchor="w", justify="left", bd=0,
                     padx=0, wraplength=max(80, inner - 48)).grid(row=r, column=1, sticky="w", pady=(0, 2))
    from .pricecheck_page import FLAG_MARKS
    if any(k in (f.get("flags") or ()) for k, _m, _w in FLAG_MARKS):
        _flag_row(head("misc"), bg, f.get("flags"), look, chips=False).pack(fill="x")
    mods = [m for m in f["mods"] if m[2] in ("implicit", "enchant")] + [m for m in f["mods"] if m[2] in SHOWN_KINDS]
    if mods:
        _mod_grid(head("stats"), bg, mods, inner, look, words=True).pack(fill="x")
    pseudo = [p for p in f.get("pseudo") or [] if p]
    if pseudo:
        rows = head("pseudo")
        for p in pseudo:
            tk.Label(rows, text=p, bg=bg, fg=MOD_COL["pseudo"], font=look.f(9), anchor="w", justify="left", bd=0,
                     padx=0, wraplength=inner).pack(fill="x", pady=(0, 2))
    quiet = ([f"Listed {f['times']} times"] if f.get("times", 1) > 1 else []) + \
        ([f"Note: {f['note']}"] if f.get("note") else [])
    for i, q in enumerate(quiet):
        tk.Label(box, text=q, bg=bg, fg=mut, font=look.f(9), anchor="w", justify="left", bd=0, padx=0,
                 wraplength=wrap).pack(fill="x", pady=(SEC_GAP if not i and n["heads"] else 0, 0))
    if not box.winfo_children():
        tk.Label(box, text="Nothing more to show.", bg=bg, fg=mut, font=look.f(9), anchor="w").pack(fill="x")
    return box


def _title(app, head, f, bg, look, room):
    """The card's title: the item's name in its rarity color, the base type muted beside it (under it when there's
    no room) and "item level 82 · listed 1 d ago" muted under that. -> its frame."""
    from . import themes as _th
    from .trade import ago
    t = _th.ST.theme
    rar = str(f.get("rarity") or "").lower()
    col = {"rare": C["rare"], "magic": C["magic"],
           "unique": t.c("unique", "#af6025") if t is not None else "#af6025"}.get(rar, C["text"])
    name = f.get("name") or f.get("base") or "Item"
    base = f["base"] if f.get("base") and f["base"] != name else ""
    box = tk.Frame(head, bg=bg)
    top = tk.Frame(box, bg=bg)
    top.pack(fill="x")
    nfont = (_th.head_font(), font_size(12, look.k), "bold")
    tk.Label(top, text=name, bg=bg, fg=col, font=nfont, anchor="w", bd=0, padx=0, justify="left",
             wraplength=max(120, room)).pack(side="left")
    meta = [x for x in ((f"item level {f['ilvl']}" if f["ilvl"] else ""),
                        ("listed " + ago(f["ts"]) if f["ts"] else "")) if x]
    beside = False
    if base:
        try:
            need = tkfont.Font(root=head, font=nfont).measure(name) + 8 + \
                tkfont.Font(root=head, font=look.f(9)).measure(base)
            beside = need <= room
        except tk.TclError:
            beside = False
        if beside:
            tk.Label(top, text=base, bg=bg, fg=C["muted"], font=look.f(9), anchor="w", bd=0, padx=0).pack(
                side="left", padx=(8, 0))
        else:
            meta.insert(0, base)
    if meta:
        tk.Label(box, text=" · ".join(meta), bg=bg, fg=C["muted"], font=look.f(9), anchor="w", justify="left",
                 bd=0, padx=0, wraplength=max(120, room)).pack(fill="x", pady=(2, 0))
    return box


def _price(app, head, f, bg, look):
    """The price on the card's right, as the trade site has it: "2000 ×" and the currency's picture (its name in words
    when there's none; on hover, always). -> (its frame, the toggle's row)."""
    box = tk.Frame(head, bg=bg)
    row = tk.Frame(box, bg=bg)
    row.pack(anchor="e")
    if not f["price"]:
        tk.Label(row, text="no price", bg=bg, fg=C["muted"], font=look.f(10), bd=0, padx=0).pack(side="left")
        return box
    from .pricecheck_page import cur_label
    amt = tk.Label(row, text=amount_text(f), bg=bg, fg=C["text"], font=look.f(13, "bold"), bd=0, padx=0)
    amt.pack(side="left")
    tk.Label(row, text="×", bg=bg, fg=C["muted"], font=look.f(10), bd=0, padx=0).pack(side="left", padx=(4, 4))
    img = cur_icon(app, f["price"][1], look.k)
    if img is not None:
        pic = tk.Label(row, image=img, bg=bg, bd=0, padx=0, pady=0)
        pic.image = img
        pic.pack(side="left")
        Tooltip(pic, price_text(f))
    else:                                                # (no picture: the currency in words)
        tk.Label(row, text=cur_label(f["price"][1]), bg=bg, fg=C["text"], font=look.f(10), bd=0, padx=0).pack(
            side="left")
    Tooltip(amt, price_text(f))
    if f.get("seller") and not f.get("_in_group"):       # 3.3.0 owner r73: who sells it, by the price (shown from the
        n = f.get("times", 1)                            # search; never saved). In a seller's group the header says it.
        who = tk.Label(row, text=f["seller"] + (f"  ·  {n} listings" if n > 1 else ""), bg=bg, fg=C["muted"],
                       font=look.f(9), bd=0, padx=0)
        who.pack(side="left", padx=(8, 0))
        if n > 1:
            Tooltip(who, f"Same seller has {n} of these")
    box._amt = amt
    return box


def game_order(mods):
    """3.3.0 owner: implicits, then prefixes, then suffixes - however the trade site lists them. A hybrid's second
    line (no tier of its own) stays with its first."""
    groups = []
    for m in mods:
        if groups and not m[0] and m[2] not in ("implicit",) and groups[-1][0][0] and m[2] == groups[-1][-1][2]:
            groups[-1].append(m)
        else:
            groups.append([m])

    def rank(g):
        tier, _t, kind = g[0]
        return 0 if kind in ("enchant", "implicit") else 1 if tier.startswith("P") else 2 if tier.startswith("S") \
            else 3
    return [m for g in sorted(groups, key=rank) for m in g]


def _facts_line(f):
    """ "Energy Shield 532 · Evasion Rating 120 · 2 sockets: Soul Core of Tacati, Greater Rune of Leadership" """
    bits = [f"{n} {v}" for n, v in f.get("defenses") or ()]
    n = int(f.get("sockets") or 0)
    if n:
        held = f.get("socketed") or []
        word = f"{n} socket{'s' if n != 1 else ''}"
        bits.append(f"{word}: {', '.join(held)}" if held else f"{word}, empty")
    return " · ".join(bits)


def _avg_range(text):
    """ "66-109" or "137-233, 6-341" -> the sum of their middles (one hit's average)."""
    import re
    return sum((float(a) + float(b)) / 2 for a, b in re.findall(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", text or ""))


def rail(f):
    """The left rail's main number for this listing -> (value, label, [(line, color)]) or None: DPS for a weapon
    (physical and elemental under it), the biggest defence for armour (the others under it), a waystone's tier."""
    parts = {n: v for n, v, _a in f.get("parts") or () if v}
    q = parts.get("Quality")
    aps = parts.get("Attacks per Second")
    if aps:
        try:
            a = float(str(aps).split()[0])
        except ValueError:
            a = 0.0
        pd = _avg_range(parts.get("Physical Damage")) * a
        ed = _avg_range(parts.get("Elemental Damage")) * a
        cd = _avg_range(parts.get("Chaos Damage")) * a
        if pd + ed + cd > 0:
            sub_ = [(f"{pd:.1f} Physical", DMG_COL["physical"])] if pd else []
            sub_ += [(f"{ed:.1f} Elemental", DMG_COL["fire"])] if ed else []
            sub_ += [(f"{cd:.1f} Chaos", DMG_COL["chaos"])] if cd else []
            if parts.get("Critical Hit Chance"):
                sub_.append((f"{parts['Critical Hit Chance']} crit · {aps} APS", C["muted"]))
            if q:
                sub_.append((f"Quality {q}", C["muted"]))
            return f"{pd + ed + cd:.1f}", "DPS", sub_
    defs = [(n, v) for n, v in f.get("defenses") or () if n in ("Energy Shield", "Armour", "Evasion Rating", "Ward")]
    if defs:
        def num(v):
            try:
                return float(str(v).split()[0])
            except ValueError:
                return 0.0
        defs.sort(key=lambda d: -num(d[1]))
        name, val = defs[0]
        sub_ = [(f"{v} {n}", C["muted"]) for n, v in defs[1:]] + ([(f"Quality {q}", C["muted"])] if q else [])
        return str(val), name.replace(" Rating", ""), sub_
    tier = parts.get("Waystone Tier")
    if tier:
        return f"T{tier}", "Waystone", []
    return None


def _divider(parent, bg, word, look):
    """PREFIXES / SUFFIXES: a small word and a line, to split the mods the way the game's item view does."""
    row = tk.Frame(parent, bg=bg)
    tk.Label(row, text=word, bg=bg, fg=C["muted"], font=look.f(9, "bold"), bd=0, padx=0).pack(side="left")
    tk.Frame(row, bg=C["line"], height=1).pack(side="left", fill="x", expand=True, padx=(8, 0), pady=(2, 0))
    return row


def mod_groups(mods):
    """[(tier, text, kind)] -> [[lines]]: a hybrid mod's lines (the second has no tier of its own) are one group."""
    groups = []
    for m in mods:
        if groups and not m[0] and m[2] != "implicit" and groups[-1][0][0] and m[2] == groups[-1][-1][2]:
            groups[-1].append(m)
        else:
            groups.append([m])
    return groups


def _tint(col, amt=ROW_TINT, base=TIP_BG):
    """col laid over base at amt (a tinted row's fill)."""
    try:
        a = [int(col[i:i + 2], 16) for i in (1, 3, 5)]
        b_ = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
        return "#%02x%02x%02x" % tuple(round(y + (x - y) * amt) for x, y in zip(a, b_))
    except (ValueError, IndexError, TypeError):
        return base


def price_note(f):
    """The seller's note, or "" when it only repeats the price ("~b/o 5 divine")."""
    import re
    note = str(f.get("note") or "").strip()
    return "" if re.match(r"^~(b/o|price)\s", note) else note


NARROW_MIN = 300                             # under this the old folded card; above it the picked view


def view_cols(avail):
    """How many listings side by side for the picked view at this width."""
    v = view()
    if v == "Two per row":
        return 2 if avail >= 760 else 1
    if v == "Tiles":
        return max(1, min(4, avail // 320))
    return 1


def view():
    v = SETTINGS.get("pc_view") or VIEWS[0]
    return v if v in VIEWS else VIEWS[0]


def _pic(app, parent, f, bg, w, h):
    """The item's picture with its sockets over it, in a w x h box."""
    pic = tk.Canvas(parent, width=w, height=h, bg=bg, highlightthickness=0, bd=0)
    pic._px = max(24, min(w, h) - 4)
    url = f["icon"] if SETTINGS.get("pc_art", True) else ""
    if url:
        img = app.pc_art(url, px=pic._px)
        if img is not None:
            _place_art(pic, img)
        else:
            app.__dict__.setdefault("_lc_pics", {}).setdefault(url, []).append(pic)
    _overlay_sockets(app, pic, f)
    return pic


def _rarity_col(f):
    from . import themes as _th
    t = _th.ST.theme
    rar = str(f.get("rarity") or "").lower()
    return {"rare": C["rare"], "magic": C["magic"],
            "unique": t.c("unique", "#af6025") if t is not None else "#af6025"}.get(rar, C["text"])


def _defs(f, look):
    """ "297 Energy Shield" parts -> [(text, color, bold)] (Without runes: as if the sockets were empty)."""
    out = []
    r = rail(f)
    if r and r[1] == "DPS":                              # 3.3.0 owner: a weapon's DPS, as a defence would show
        if getattr(look, "no_runes", False):
            from .augments import rail_without
            r = rail_without(f) or r
        val, _lab, sub_ = r
        out = [[(val, C["blue"], True), (" DPS", C["muted"], False)]]
        for t_, _c in sub_:
            num, _sp, rest = t_.partition(" ")
            if rest in ("Physical", "Elemental", "Chaos"):
                out += [(" · ", C["muted"], False), [(num, C["blue"], False), (" " + rest, C["muted"], False)]]
        return out
    for n, v in f.get("defenses") or ():
        if getattr(look, "no_runes", False):
            from .augments import prop_without
            v = prop_without(f, n, v)
        out += ([(" · ", C["muted"], False)] if out else []) + [[(str(v), C["blue"], True),
                                                                 (" " + n.replace(" Rating", ""), C["muted"], False)]]
    return out


def _mods(f, look):
    """The listing's mods in the game's order, ✓ marked against your item -> (mods, missing, shared, mine)."""
    mods = game_order([m for m in f["mods"] if m[2] in SHOWN_KINDS + ("implicit", "enchant")])
    mine = getattr(look, "mine", None)
    missing, shared = [], 0
    if mine is not None:
        from .youritem import mark_mods
        mods, missing, shared = mark_mods(mods, mine)
    return with_unid(f, mods), missing, shared, mine


def tier_tag(tier, kind):
    """A mod's tier ("P1", "S3"). r75 owner: back to the plain tier - the [ Fractured ] [ Desecrated ] [ Crafted ] box
    beside the mod says the kind. A crafted mod has no tier of its own (the trade site's "S0"): "C"."""
    tier = tier or ""
    if kind == "crafted" or (len(tier) >= 2 and tier[1:] == "0"):
        return "C"                                   # (r76 owner: C stays where P / S would be, with the box too)
    return tier


def tier_parts(tag):
    """-> (tier, "", None). (r74's •F / •D marks are gone again - r75 owner: the box beside the mod.)"""
    return tag, "", None


def _mod_rows(parent, bg, mods, look, wrap, tags=True, size=10):
    """One row a line: the tier (prefix red, suffix blue; a hybrid once), ✓ when you have it, the text in its mod
    color, and a Fractured / Desecrated / Crafted tag (once a mod). -> the grid."""
    _v, _b, TIER_COL = _cols()
    g = tk.Frame(parent, bg=bg)
    g.columnconfigure(2, weight=1)
    r = 0
    for grp in mod_groups(mods):
        tier = tier_tag(grp[0][0], grp[0][2])      # 3.3.0 owner: C, S1F, S1D
        for j, (_t, text, k) in enumerate(grp):
            hit = text.startswith("✓ ")
            main_, mark_, mcol_ = tier_parts(tier) if j == 0 else ("", "", None)
            tf_ = tk.Frame(g, bg=bg)
            tf_.grid(row=r, column=0, sticky="w")
            tl = tk.Label(tf_, text=main_, bg=bg,
                          fg=MOD_COL["crafted"] if tier == "C" else TIER_COL.get(tier[:1], C["muted"]),
                          font=look.f(8), bd=0, padx=0, anchor="w")
            tl.pack(side="left")
            if not main_:
                tl.configure(width=3)
            if mark_:
                tk.Label(tf_, text=mark_, bg=bg, fg=mcol_, font=look.f(8, "bold"), bd=0, padx=0).pack(side="left")
            if tier and j == 0 and tier != "C":
                Tooltip(tl, tier_tip(tier.rstrip("FD")) + {"F": " · fractured", "D": " · desecrated"}.get(tier[-1], ""))
            elif tier == "C" and j == 0:
                Tooltip(tl, "Crafted")
            tk.Label(g, text="✓" if hit else "", bg=bg, fg=C["green"], font=look.f(9, "bold"), bd=0, width=2).grid(
                row=r, column=1)
            cell = tk.Frame(g, bg=bg)
            cell.grid(row=r, column=2, sticky="w")
            shown_ = text[2:] if hit else text
            if str(shown_).startswith("Allocates "):          # r72 owner: the notable's name in its own color
                tk.Label(cell, text="Allocates ", bg=bg, fg=mod_color(k), font=look.f(size), bd=0, padx=0).pack(
                    side="left")
                tk.Label(cell, text=shown_[len("Allocates "):], bg=bg, fg=C["orange"], font=look.f(size, "bold"),
                         bd=0, padx=0).pack(side="left")
            else:
                tk.Label(cell, text=shown_, bg=bg, fg=mod_color(k), font=look.f(size), bd=0, padx=0,
                         anchor="w", justify="left", wraplength=max(120, wrap - (130 if tags else 40))).pack(
                    side="left")
            if str(text).lstrip("✓ ").startswith("Allocates "):    # 3.3.0 owner: what the passive does, as the
                from .gamesearch import notable_effect                # trade site shows it
                eff = notable_effect(str(text).lstrip("✓ ")[len("Allocates "):])
                if eff:
                    tk.Label(g, text="\n".join(eff), bg=bg, fg=MOD_COL["enchant"], font=look.f(size - 1), bd=0, padx=0,
                             anchor="w", justify="left", wraplength=max(120, wrap - 60)).grid(
                        row=r + 1, column=2, sticky="w")
                    r += 1
            if tags and j == 0 and k in TAG_KINDS:       # r75 owner: [ Fractured ] [ Desecrated ] [ Crafted ]
                c2 = MOD_COL[FLAG_COL[k]]
                tk.Label(cell, text=k.capitalize(), bg=bg, fg=c2, font=look.f(7), bd=0, padx=4, pady=0,
                         highlightthickness=1, highlightbackground=c2).pack(side="left", padx=(8, 0))
            r += 1
    return g


def _runes(parent, bg, f, look, wrap, summary=False):
    """The runes' effect lines, Bonded ones folded behind "+ N Bonded lines ▾" (summary: all of it folded behind
    "2 runes · 3 Bonded lines ▾"). Without runes: struck through. -> its frame or None."""
    runes = [t_ for _t, t_, k in f["mods"] if k == "rune"]
    if not runes:
        return None
    VAL_COL, BOND_COL, _tc = _cols()
    off = getattr(look, "no_runes", False)
    fnt = look.f(9, "overstrike") if off else look.f(9)
    box = tk.Frame(parent, bg=bg)
    plain = [r for r in runes if not r.startswith("Bonded")]
    bonded = [r for r in runes if r.startswith("Bonded")]

    def lab(t_, col):
        return tk.Label(box, text=t_, bg=bg, fg=C["muted"] if off else col, font=fnt, bd=0, padx=0, anchor="w",
                        justify="left", wraplength=max(120, wrap))
    shown = [] if summary else [lab(r, VAL_COL) for r in plain]
    hidden = ([lab(r, VAL_COL) for r in plain] if summary else []) + [lab(r, BOND_COL) for r in bonded]
    for lb in shown:
        lb.pack(fill="x")
    if summary:
        n = int(f.get("sockets") or 0) or len(plain)
        word = f"{n} rune{'s' if n != 1 else ''}" + (f" · {len(bonded)} Bonded lines" if bonded else "") + " ▾"
    else:
        word = f"+ {len(bonded)} Bonded line{'s' if len(bonded) != 1 else ''} ▾" if len(hidden) > 1 else ""
        if len(hidden) == 1:
            hidden[0].pack(fill="x")
            hidden = []
    if hidden:
        more = tk.Label(box, text=word, bg=bg, fg=C["blue"], font=look.f(8), bd=0, padx=0, anchor="w",
                        cursor="hand2")
        more.pack(fill="x")
        shut = "Hide Bonded lines ▴" if not summary else "Hide runes ▴"

        def flip(_e=None, more=more, hidden=hidden):     # 3.3.0 owner: it folds back too
            if more.cget("text") == shut:
                for lb in hidden:
                    lb.pack_forget()
                more.config(text=word)
            else:
                for lb in hidden:
                    lb.pack(fill="x", before=more)
                more.config(text=shut)
        more.bind("<Button-1>", flip)
    return box


def _match(parent, bg, look, shared, mine, missing, short=False):
    m = _line(parent, bg, [(f"✓ {shared}", C["green"], True),
                           (f" of {len(mine)}" if short else f" of your {len(mine)}", C["muted"], False)], look, 8)
    if missing:
        for w_ in (m, *m.winfo_children()):
            Tooltip(w_, "Missing: " + ", ".join(x for _t, x, _k in missing))
    return m


def _flags_note(parent, bg, f, look):
    """The flags left in words (Corrupted, Mirrored ...) and a seller's note that says more than the price."""
    flags = [k for k in (f.get("flags") or ()) if k not in TAG_KINDS]
    fr = _flag_row(parent, bg, flags, look, chips=False)
    if fr is not None:
        fr.pack(anchor="w", pady=(4, 0))
    note = price_note(f)
    if note:
        tk.Label(parent, text=note, bg=bg, fg=C["muted"], font=look.f(8), bd=0, padx=0, anchor="w").pack(
            anchor="w", pady=(2, 0))


def _card_row(app, parent, f, look, wrap):
    """One per row / Two per row (mockup B): a dark gold header with the name, base, item level, quality and
    defences, the price, when it was listed and how many of your mods it has; under it the picture and the mods,
    the runes last."""
    from .trade import ago
    bg = C["panel2"]
    card = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=C["line"])
    top = tk.Frame(card, bg=BAND_BG)
    top.pack(fill="x")
    top.columnconfigure(0, weight=1)
    left = tk.Frame(top, bg=BAND_BG, padx=12, pady=8)
    left.grid(row=0, column=0, sticky="we")
    from . import themes as _th
    name = f.get("name") or f.get("base") or "Item"
    tk.Label(left, text=name, bg=BAND_BG, fg=_rarity_col(f), font=(_th.head_font(), font_size(12, look.k), "bold"),
             bd=0, padx=0, anchor="w").pack(anchor="w")
    parts = {n: v for n, v, _a in f.get("parts") or () if v}
    meta = [(x, C["muted"], False) for x in ((f["base"] if f.get("base") and f["base"] != name else ""),
                                              (f"item level {f['ilvl']}" if f.get("ilvl") else ""),
                                              (f"quality {parts['Quality']}" if parts.get("Quality") else "")) if x]
    line = []
    for x in meta:
        line += ([(" · ", C["muted"], False)] if line else []) + [x]
    d = _defs(f, look)
    if d:
        line += ([(" · ", C["muted"], False)] if line else []) + d
    if line:
        ln = _line(left, BAND_BG, line, look, 9)
        ln.pack(anchor="w", fill="x")
        from .style import flowify                       # (3.3.0 owner: a narrow list wraps it, nothing cut off)
        flowify(ln, vgap=0)
    right = tk.Frame(top, bg=BAND_BG, padx=12, pady=8)
    right.grid(row=0, column=1, sticky="e")
    _price(app, right, f, BAND_BG, look).pack(anchor="e")
    mods, missing, shared, mine = _mods(f, look)
    sub = tk.Frame(right, bg=BAND_BG)
    sub.pack(anchor="e")
    if f.get("ts"):
        tk.Label(sub, text="listed " + ago(f["ts"]) + (" · " if mine else ""), bg=BAND_BG, fg=C["muted"],
                 font=look.f(8), bd=0, padx=0).pack(side="left")
    if mine:
        _match(sub, BAND_BG, look, shared, mine, missing).pack(side="left")
    tk.Frame(card, bg=C["line"], height=1).pack(fill="x")
    body = tk.Frame(card, bg=bg, padx=12, pady=8)
    body.pack(fill="x")
    _pic(app, body, f, bg, 110, 110).pack(side="left", anchor="n", padx=(0, 12))
    col = tk.Frame(body, bg=bg)
    col.pack(side="left", fill="x", expand=True, anchor="n")
    inner = max(160, wrap - 130)
    _mod_rows(col, bg, mods, look, inner).pack(fill="x")
    rb = _runes(col, bg, f, look, inner)
    if rb is not None:
        tk.Frame(col, bg=C["line"], height=1).pack(fill="x", pady=(8, 4))
        rb.pack(fill="x")
    _flags_note(col, bg, f, look)
    return card


def _card_tile(app, parent, f, look, wrap):
    """Tiles (mockup F): the picture on top with the price and how many of your mods it has over it; the name,
    item level, defences and when it was listed; the mods; the runes folded."""
    from .trade import ago
    from . import themes as _th
    bg = C["panel2"]
    card = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=C["line"])
    top = tk.Frame(card, bg=C["panel"])
    top.pack(fill="x")
    top.columnconfigure(1, weight=1)
    mods, missing, shared, mine = _mods(f, look)
    if mine:
        _match(top, C["panel"], look, shared, mine, missing, short=True).grid(row=0, column=0, sticky="nw",
                                                                              padx=8, pady=8)
    _price(app, top, f, C["panel"], look).grid(row=0, column=2, sticky="ne", padx=8, pady=8)
    _pic(app, top, f, C["panel"], 120, 110).grid(row=1, column=0, columnspan=3, pady=(0, 8))
    body = tk.Frame(card, bg=bg, padx=8, pady=8)
    body.pack(fill="x")
    tk.Label(body, text=f.get("name") or f.get("base") or "Item", bg=bg, fg=_rarity_col(f),
             font=(_th.head_font(), font_size(11, look.k), "bold"), bd=0, padx=0, anchor="w").pack(anchor="w")
    line = [(f"ilvl {f['ilvl']}", C["muted"], False)] if f.get("ilvl") else []
    d = _defs(f, look)
    if d:
        line += ([(" · ", C["muted"], False)] if line else []) + d
    if f.get("ts"):
        line += ([(" · ", C["muted"], False)] if line else []) + [(ago(f["ts"]), C["muted"], False)]
    if line:
        _line(body, bg, line, look, 8).pack(anchor="w", pady=(0, 4))
    _mod_rows(body, bg, mods, look, wrap, size=9).pack(fill="x")
    rb = _runes(body, bg, f, look, wrap, summary=True)
    if rb is not None:
        rb.pack(fill="x", pady=(4, 0))
    _flags_note(body, bg, f, look)
    return card


def _card_compact(app, parent, f, look, wrap):
    """Compact (mockup C, one column of mods): the picture, the name with its defences and runes folded, the mods
    (prefixes, then suffixes), the price."""
    from .trade import ago
    from . import themes as _th
    bg = C["panel2"]
    card = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=C["line"], padx=8, pady=8)
    card.columnconfigure(2, weight=1)
    _pic(app, card, f, bg, 110, 110).grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, 8))
    info = tk.Frame(card, bg=bg, width=230)
    info.grid(row=0, column=1, sticky="nw", padx=(0, 12))
    tk.Label(info, text=f.get("name") or f.get("base") or "Item", bg=bg, fg=_rarity_col(f),
             font=(_th.head_font(), font_size(11, look.k), "bold"), bd=0, padx=0, anchor="w").pack(anchor="w")
    sub = [x for x in ((f["base"] if f.get("base") and f.get("base") != f.get("name") else ""),
                       (f"ilvl {f['ilvl']}" if f.get("ilvl") else "")) if x]
    if sub:
        tk.Label(info, text=" · ".join(sub), bg=bg, fg=C["muted"], font=look.f(8), bd=0, padx=0, anchor="w").pack(
            anchor="w")
    d = _defs(f, look)
    if d:
        _line(info, bg, d, look, 8).pack(anchor="w")
    rb = _runes(info, bg, f, look, 220, summary=True)
    if rb is not None:
        rb.pack(anchor="w")
    mods, missing, shared, mine = _mods(f, look)
    col = tk.Frame(card, bg=bg)
    narrow = wrap < 640                                  # (the Drawer: the mods under the name, not beside it)
    if narrow:
        col.grid(row=1, column=1, columnspan=3, sticky="nwe", pady=(8, 0))
        card.columnconfigure(1, weight=1)
        card.columnconfigure(2, weight=0)
    else:
        col.grid(row=0, column=2, sticky="nwe")
    _mod_rows(col, bg, mods, look, max(200, wrap - 120 if narrow else wrap - 420), size=9).pack(fill="x")
    _flags_note(col, bg, f, look)
    pr = tk.Frame(card, bg=bg)
    pr.grid(row=0, column=3, sticky="ne", padx=(12, 0))
    _price(app, pr, f, bg, look).pack(anchor="e")
    if f.get("ts"):
        tk.Label(pr, text=ago(f["ts"]), bg=bg, fg=C["muted"], font=look.f(8), bd=0).pack(anchor="e")
    if mine:
        _match(pr, bg, look, shared, mine, missing, short=True).pack(anchor="e")
    return card


def _card_wide(app, parent, f, look, wrap):
    """A listing in the picked view's card (Two per row and Tiles share draw()'s grid)."""
    v = view()
    if v == "Tiles":
        return _card_tile(app, parent, f, look, wrap)
    if v == "Compact":
        return _card_compact(app, parent, f, look, wrap)
    return _card_row(app, parent, f, look, wrap)


def _line(parent, bg, parts, look, size=9):
    """One line made of (text, color, bold) parts."""
    row = tk.Frame(parent, bg=bg)
    for part in parts:
        box = row
        if isinstance(part, list):                       # (a unit that wraps as one: "1217 Evasion")
            box = tk.Frame(row, bg=bg)
            box.pack(side="left")
        for t_, col, bold in (part if isinstance(part, list) else [part]):
            tk.Label(box, text=t_, bg=bg, fg=col, font=look.f(size, "bold") if bold else look.f(size), bd=0,
                     padx=0).pack(side="left")
    return row


def _card(app, parent, f, e_key, opened, wrap, look):
    """One listing's card: the picture in the middle of its own column, the rest in the middle beside it.
    -> the card."""
    bg = C["panel2"]
    card = tk.Frame(parent, bg=bg, padx=12, pady=12, highlightthickness=0)      # 3.3.0: a row of one panel
    card.columnconfigure(1, weight=1)
    card.rowconfigure(0, weight=1)
    pic = tk.Canvas(card, width=PIC, height=PIC, bg=bg, highlightthickness=0, bd=0)
    pic.grid(row=0, column=0, padx=(0, 12))              # (no sticky: the middle of the column, both ways)
    _placeholder(pic)
    url = f["icon"] if SETTINGS.get("pc_art", True) else ""
    if url:
        img = app.pc_art(url)
        if img is not None:
            _place_art(pic, img)
        else:
            pics = app.__dict__.setdefault("_lc_pics", {})
            pics.setdefault(url, []).append(pic)
    body = tk.Frame(card, bg=bg)
    body.grid(row=0, column=1, sticky="ew")              # (the middle of the card, top to bottom)
    head = tk.Frame(body, bg=bg)
    head.pack(fill="x")
    head.columnconfigure(0, weight=1)
    right = _price(app, head, f, bg, look)
    right.grid(row=0, column=1, sticky="ne", padx=(12, 0))
    tog = tk.Label(right, text=OPEN if opened else SHUT, bg=bg, fg=C["muted"], font=look.f(9), cursor="hand2", bd=0,
                   padx=0)
    tog.pack(anchor="e", pady=(4, 0))
    try:
        rw = right.winfo_reqwidth()
    except tk.TclError:
        rw = 120
    _title(app, head, f, bg, look, max(120, wrap - rw - 12)).grid(row=0, column=0, sticky="nw")
    quick = tk.Frame(body, bg=bg)                        # (the mods and the flags; Whole item takes their place)
    quick.pack(fill="x")
    facts = _facts_line(f)                               # 3.3.0 (a player's ask): total defences and the sockets
    if facts:
        tk.Label(quick, text=facts, bg=bg, fg=C["text"], font=look.f(9), anchor="w", justify="left", bd=0, padx=0,
                 wraplength=max(120, wrap)).pack(fill="x", pady=(8, 0))
    mods = game_order([m for m in f["mods"] if m[2] in SHOWN_KINDS + ("implicit", "enchant")])
    mine = getattr(look, "mine", None)
    if mine is not None:                                 # 3.3.0 owner: Compare - ✓ yours, ✗ yours it lacks
        from .youritem import mark_mods
        mods, missing, shared = mark_mods(mods, mine)
        if missing:
            mods = mods + [(t, "✗ " + x, "missing") for t, x, _k in missing]
    mods = with_unid(f, mods)
    if mods:
        _mod_grid(quick, bg, mods, wrap, look).pack(fill="x", pady=(8, 0))
    if mine:
        tk.Label(quick, text=f"✓ {shared} of your {len(mine)} mods · ✗ {len(missing)} missing", bg=bg,
                 fg=C["muted"], font=look.f(9), anchor="w", bd=0, padx=0).pack(fill="x", pady=(4, 0))
    fr = _flag_row(quick, bg, f.get("flags"), look)
    if fr is not None:
        fr.pack(fill="x", pady=(8, 0))
    slot = tk.Frame(body, bg=bg)

    def toggle(_e=None):
        if slot.winfo_manager():
            slot.pack_forget()
            quick.pack(fill="x")
            tog.config(text=SHUT)
            opened_ids.discard(e_key)
            return
        if not slot.winfo_children():
            _detail(slot, f, wrap, bg, look).pack(fill="x")
        quick.pack_forget()
        slot.pack(fill="x", pady=(12, 0))
        tog.config(text=OPEN)
        opened_ids.add(e_key)
    opened_ids = parent._lc_ids
    # 3.3.0 owner: only ▸ Whole item is clickable - the mods don't light up as if they were links
    tog.bind("<Button-1>", toggle, add="+")
    slot.bind("<Button-1>", toggle, add="+")
    if opened:
        toggle()
    return card


def seller_blocks(facts):
    """Price check owner: listings from one seller account sit together under one header. -> [("head", seller, n) or
    ("card", i, f)]: a seller with more than one listing here gets a header where its first one was, then all of its
    listings in their order; everyone else stays where they were. n counts what each listing stands for (times).
    Only the results already fetched: nothing is asked for."""
    cards, total = {}, {}
    for f in facts:
        if f.get("seller"):
            cards[f["seller"]] = cards.get(f["seller"], 0) + 1
            total[f["seller"]] = total.get(f["seller"], 0) + int(f.get("times", 1) or 1)
    out, done = [], set()
    for i, f in enumerate(facts):
        s = f.get("seller")
        if s and cards[s] > 1:
            if s in done:
                continue
            done.add(s)
            out.append(("head", s, total[s]))
            out += [("card", j, g) for j, g in enumerate(facts) if g.get("seller") == s]
        else:
            out.append(("card", i, f))
    return out


def draw(app, v, entries, rec=None):
    """The listings (entries: trade-site results) as cards, in v.lst. Drawn once per call."""
    from .pricecheck_page import listing_facts
    rid = (rec or {}).get("id")
    st = getattr(v, "_lc_open", None)
    if not st or st["rid"] != rid:                    # (another item: all closed again)
        st = v._lc_open = {"rid": rid, "ids": set()}
    if not getattr(app, "_lc_hooked", False):
        app._lc_hooked = True
        app._art_hooks = list(getattr(app, "_art_hooks", [])) + [lambda done: draw_art(app, done)]
    try:
        cw = v.rcanvas.winfo_width()
    except tk.TclError:
        cw = 0
    avail = max(240, cw - 24 - 2) if cw > 50 else 420
    wrap = max(160, avail - PIC - 12 - 24 - 2)
    look = _Look(scale_for(app, v))
    look.mine = None
    look.no_runes = bool(SETTINGS.get("pc_no_runes", False)) and v is getattr(app, "pcv", None)
    if v is getattr(app, "pcv", None) and rec is not None:
        from . import youritem as YI
        if YI.compare_on():
            look.mine = YI.shapes(app, rec)
    # 3.3.0 look pass: one panel, a row for each listing - the holder's own color shows as the 1 px line between
    wide = avail >= NARROW_MIN
    holder = tk.Frame(v.lst, bg=v.lst.cget("bg") if wide else C["line"], highlightthickness=0 if wide else 1,
                      highlightbackground=C["line"])
    holder.pack(fill="x", pady=(0, 12))
    holder._lc_ids = st["ids"]
    holder._lc_k = look.k
    all_f = [listing_facts(e) for e in entries]
    blocks = seller_blocks(all_f)
    cols = view_cols(avail) if wide else 1
    r = c_ = 0
    in_group = False
    for n_, b in enumerate(blocks):
        if b[0] == "head":                               # "<seller> · N listings", across the row
            if c_:
                r, c_ = r + 1, 0
            head = tk.Label(holder, text=f"{b[1]}  ·  {b[2]} listings", bg=holder.cget("bg") if wide else C["panel2"],
                            fg=C["text"], font=look.f(9, "bold"), anchor="w", padx=0 if wide else 8, pady=4)
            Tooltip(head, f"Same seller has {b[2]} of these")
            if wide:
                head.grid(row=r, column=0, columnspan=cols, sticky="w", pady=(0, 4))
            else:
                head.pack(fill="x", pady=(0, 1))
            r, in_group = r + 1, True
            continue
        _k, i, f = b
        grouped = bool(f.get("seller")) and any(x[0] == "head" and x[1] == f.get("seller") for x in blocks)
        if in_group and not grouped:                     # (the group's last card ends its row)
            if c_:
                r, c_ = r + 1, 0
            in_group = False
        f["_in_group"] = grouped
        key = f.get("id") or f"#{i}"
        if wide:                                         # 3.3.0 owner: the picked view at every width (the Drawer
            cw = (avail - 12 * (cols - 1)) // cols       # too): only the columns follow the room
            c = _card_wide(app, holder, f, look, cw - 40)
            c.grid(row=r, column=c_, sticky="nsew", padx=(0, 12 if c_ < cols - 1 else 0), pady=(0, 12))
            for k_ in range(cols):
                holder.columnconfigure(k_, weight=1, uniform="lc")
            c_ += 1
            nxt = blocks[n_ + 1] if n_ + 1 < len(blocks) else None
            if c_ >= cols or (grouped and (nxt is None or nxt[0] == "head" or nxt[2].get("seller") != f.get("seller"))):
                r, c_ = r + 1, 0
        else:
            c = _card(app, holder, f, key, key in st["ids"], wrap, look)
            c.pack(fill="x", pady=(0, 0 if n_ == len(blocks) - 1 else 1))
    return holder
