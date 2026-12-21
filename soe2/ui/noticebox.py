"""App notices on screen: the Notice box and the Update needed box at the top of Home, and the Update needed line on
Settings › About. The words and checks come from soe2/core/notices.py.

Home is one canvas, so its boxes are drawn on it. Each notice's items carry one tag: × or Esc deletes them and moves
the parts under them up, with no rebuild. Update runs the app's own Check for updates, which asks before it
downloads; the app keeps working at every version."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from .. import themes as TH
from ..config import SETTINGS, pretty_version, save_json
from ..core import notices as N
from .outlink import MARK, open_url

# Words for OK: drafts, kept here so they can be swapped in one place.
NOTICE_TITLE = "Notice from StashOfExile2"
CLOSE_TIP = "Close this notice. It doesn't show again."
UPDATE_TITLE = "Update needed"
UPDATE_MARK = "! Unsupported"
UPDATE_LINE = "Version {yours} is no longer supported. Update to {min} to keep game data current."
UPDATE_BUTTON = "Update"
UPDATE_TIP = "Checks GitHub and asks before it downloads version {min}."

BODY_FONT, MARK_FONT = ("Segoe UI", 10), ("Segoe UI", 10, "bold")


def posted_day(d):
    """21 Dec 2026."""
    return f"{d.day} {d.strftime('%b %Y')}"


def update_words(minv, yours=None):
    """-> the line and the button's tooltip for this version and the oldest supported one."""
    from ..config import APP_VERSION
    return (UPDATE_LINE.format(yours=pretty_version(yours or APP_VERSION), min=pretty_version(minv)),
            UPDATE_TIP.format(min=pretty_version(minv)))


def board():
    """What Home and About show: the kept, checked file. Never raises."""
    try:
        return N.saved()
    except Exception:
        buglog.caught()
        return dict(N.EMPTY, notices=[])


def run_update(app):
    try:
        app.check_updates("ask")
    except Exception:
        buglog.caught()


# ---- Home: drawn on the Dashboard canvas
def _text_h(cv, x, y, text, width, font, fill, tags):
    tid = cv.create_text(x, y, text=text, anchor="nw", font=font, fill=fill, width=width, tags=tags)
    box = cv.bbox(tid) or (0, y, 0, y + 20)
    return tid, box[3] - box[1]


def draw_update(d, x0, y, x1, minv):
    """The Update needed box. No ×: it shows at every start until this version is supported. -> the y under it."""
    t = TH.ST.theme
    tag = "nt_update"
    top = d._top()
    line, tip = update_words(minv)
    bx = d._button(x1 - 20, y + top + 4, UPDATE_BUTTON, "nt_update_go", lambda: run_update(d.app), primary=True,
                   tip=tip)
    mark = d.create_text(x0 + 20, y + top + 26, text=UPDATE_MARK, anchor="w", font=MARK_FONT, fill=t.c("warn"),
                         tags=(tag,))
    mx = (d.bbox(mark) or (0, 0, x0 + 120, 0))[2] + 12
    _tid, th = _text_h(d, mx, y + top + 16, line, max(120, bx - 16 - mx), BODY_FONT, t.c("text"), (tag,))
    h = top + max(52, th + 32)
    TH.box(d, t, x0, y, x1, y + h, 8, tags=(tag, "nt_update_box"))
    TH.box_head(d, t, x0, y, x1, 8, UPDATE_TITLE, tags=(tag,))
    d.tag_lower("nt_update_box")
    return y + h


def draw_notice(d, x0, y, x1, n, gap):
    """One notice's box, every item tagged nt_<id>. -> the y under it, gap included."""
    t = TH.ST.theme
    tag = "nt_" + n["id"]
    top = d._top()
    room_r = x1 - 20
    if n.get("label"):
        lk = "ntl_" + n["id"]
        lid = d.create_text(room_r, y + top + 12, text=n["label"] + MARK, anchor="ne", font=BODY_FONT,
                            fill=t.c("accent"), tags=(tag, lk))
        d.acts[lk] = lambda u=n["link"]: open_url(u)
        room_r = (d.bbox(lid) or (room_r, 0, 0, 0))[0] - 16
    _tid, th = _text_h(d, x0 + 20, y + top + 12, n["text"], max(120, room_r - x0 - 20), BODY_FONT, t.c("text"),
                       (tag,))
    h = top + th + 24
    TH.box(d, t, x0, y, x1, y + h, 8, tags=(tag, tag + "_box"))
    d.tag_lower(tag + "_box")
    tid, up = TH.box_head(d, t, x0, y, x1, 8, NOTICE_TITLE, tags=(tag,))
    ty = (d.bbox(tid) or (0, y, 0, y + 30))
    tx = ty[2] + 8
    d.create_text(tx, (ty[1] + ty[3]) / 2, text=posted_day(n["posted"]), anchor="w", font=("Segoe UI", 9),
                  fill=t.c("text_muted"), tags=(tag,))
    xk = "ntx_" + n["id"]
    d.create_text(x1 - 20, (ty[1] + ty[3]) / 2, text="×", anchor="e", font=("Segoe UI", 14),
                  fill=t.c("text_strong") if d.hover == xk else t.c("text_muted"), tags=(tag, xk))
    d.acts[xk] = lambda: close(d, n["id"])
    d.tips[xk] = CLOSE_TIP
    return y + h + gap


def draw_home(d, x0, y, x1, gap):
    """Every box Home shows at its top. -> the y under them, and True when the Update box shows."""
    b = board()
    minv = N.needs_update(b)
    if minv:
        y = draw_update(d, x0, y, x1, minv) + gap
    d._notice_ids = []
    for n in N.unseen(b, SETTINGS):
        y = draw_notice(d, x0, y, x1, n, gap)
        d._notice_ids.append(n["id"])
    d._notice_gap = gap
    return y, bool(minv)


def close(d, nid):
    """× or Esc: this notice never shows again. Its items go, the parts under it move up in place."""
    N.mark_seen(nid, SETTINGS)
    save_json("settings.json", SETTINGS)
    tag = "nt_" + nid
    box = d.bbox(tag + "_box")
    d.delete(tag)
    for k in ("ntx_", "ntl_"):
        d.acts.pop(k + nid, None)
        d.tips.pop(k + nid, None)
    ids = getattr(d, "_notice_ids", [])
    if nid in ids:
        ids.remove(nid)
    if not box:
        return
    dh = box[3] - box[1] + getattr(d, "_notice_gap", 0)
    for item in d.find_all():
        b = d.bbox(item)
        if b and b[1] >= box[3] - 1:
            d.move(item, 0, -dh)
    d._h = max(0, getattr(d, "_h", 0) - dh)
    try:
        d.configure(scrollregion=(0, 0, d.winfo_width(), d._h))
    except tk.TclError:
        buglog.caught()


def close_top(d):
    """Esc on Home: the first notice shown closes. -> True when one closed."""
    ids = getattr(d, "_notice_ids", [])
    if not ids:
        return False
    close(d, ids[0])
    return True


# ---- Settings › About: the Update needed line, in widgets
def about_update(app, parent, bg, fg):
    """The Update needed box on About, packed into parent. -> the frame, or None when this version is supported."""
    minv = N.needs_update(board())
    if not minv:
        return None
    from ..style import Tooltip
    t = TH.ST.theme
    line, tip = update_words(minv)
    box = tk.Frame(parent, bg=bg, padx=16, pady=8, highlightthickness=1, highlightbackground=t.c("border_light"))
    tk.Label(box, text=UPDATE_TITLE, bg=bg, fg=fg, font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x")
    row = tk.Frame(box, bg=bg)
    row.pack(fill="x", pady=(4, 0))
    btn = ttk.Button(row, text=UPDATE_BUTTON, style="Primary.TButton", command=lambda: run_update(app))
    btn.pack(side="right")
    Tooltip(btn, tip)
    tk.Label(row, text=UPDATE_MARK, bg=bg, fg=t.c("warn"), font=MARK_FONT).pack(side="left")
    tk.Label(row, text=line, bg=bg, fg=fg, font=BODY_FONT, anchor="w", justify="left",
             wraplength=440).pack(side="left", fill="x", expand=True, padx=(12, 12))
    return box
