"""Setup's step 4 Updates section and step 5 Share info switch, A115. features_page.py builds the steps; the
words and what they set live in core/setup_rules.py."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..core import setup_rules as SR
from ..style import C, Tooltip


def section_head(parent, title, pady=(0, 0)):
    """A step's section strip, the theme's own."""
    from ..chrome import SectionBar
    bar = SectionBar(parent, title)
    bar.pack(fill="x", pady=pady)
    return bar


def updates_section(app, body, var, installs_itself, gap, head=True):
    """Step 4's Updates: one switch, its line on the row and its tip on the ⓘ. -> the row's grid."""
    if head:
        section_head(body, SR.UPDATES_HEAD, pady=(gap + 12, gap))
    return app._ov_rows(body, [(SR.UPDATES_NAME, var, lambda: None, SR.UPDATES_LINE,
                                SR.updates_tip(installs_itself))],
                        prefix="setup:", most=1, band=True, start=1, info=True, min_w=700, pad=8 if head else 3)


def _untrace(pairs):
    for var, tid in pairs:
        try:
            var.trace_remove("write", tid)
        except tk.TclError:
            buglog.caught()


def _fold(parent, bg, text, holder, instead=None):
    """A fold line: ▸ shut, ▾ open. Clicking it shows or hides holder in place. -> the line; its fold_open
    takes True or False. instead: a frame shown only while it is shut."""
    lab = tk.Label(parent, text="", bg=bg, fg=C["text"], font=("Segoe UI", 9), anchor="w", cursor="hand2",
                   takefocus=1)
    lab.pack(fill="x", pady=(0, 2))
    st = {"open": False}

    def open_it(want):
        st["open"] = bool(want)
        lab.config(text=("▾ " if st["open"] else "▸ ") + text)
        if st["open"] and not holder.winfo_manager():
            holder.pack(fill="x", after=lab)
        elif not st["open"] and holder.winfo_manager():
            holder.pack_forget()
        if instead is not None and st["open"] == bool(instead.winfo_manager()):
            instead.pack_forget() if st["open"] else instead.pack(fill="x", before=lab)
    lab.bind("<Button-1>", lambda _e: open_it(not st["open"]))
    lab.bind("<Return>", lambda _e: open_it(not st["open"]))
    lab.bind("<space>", lambda _e: open_it(not st["open"]))
    open_it(False)
    lab.fold_open = open_it
    return lab


def share_step(app, body, share, rows, gap, wrap, name_box):
    """Step 5: one Share info switch that sets all 5, a mix shown as "3 of 5 on", and today's 5 rows folded under
    it, word for word. share: each key's BooleanVar; rows: community_page.share_rows; name_box builds the community
    name box in the frame it is given. -> {"all": its var, "switch": its switch, "mix": the mix line, "fold": the fold line}."""
    P2 = C["panel2"]
    allv = tk.BooleanVar(body, value=False)
    busy = {"on": False}
    out = {"all": allv}

    def from_all():
        busy["on"] = True
        try:
            for v in share.values():
                v.set(bool(allv.get()))
        finally:
            busy["on"] = False
        paint()

    def extra(cell):
        out["mix"] = tk.Label(cell, text="", bg=cell.cget("bg"), fg=C["text"], font=("Segoe UI", 9, "bold"),
                              anchor="w")
    grid = app._ov_rows(body, [(SR.SHARE_ALL_NAME, allv, from_all, SR.SHARE_ALL_LINE, "", extra)],
                        prefix="setup:", most=1, band=True, start=1, pad=4 if gap < 8 else 8, min_w=700)
    out["switch"] = app.tk_ov_switches["setup:" + SR.SHARE_ALL_NAME]
    slot = tk.Frame(body, bg=P2)
    slot.pack(fill="x")
    out["name_box"] = name_box(slot)

    def paint(*_a):
        if busy["on"]:
            return
        try:
            state, text = SR.share_mix([v.get() for v in share.values()])
            if bool(allv.get()) != bool(state):
                allv.set(bool(state))
            out["switch"].state(["alternate"] if state is None else ["!alternate"])
            mix = out["mix"]
            mix.config(text=("◐ " + text) if text else "")
            if text and not mix.winfo_manager():
                mix.pack(anchor="w", padx=(2, 0), pady=(2, 0))
            elif not text and mix.winfo_manager():
                mix.pack_forget()
        except tk.TclError:
            buglog.caught()
    traces = [(v, v.trace_add("write", paint)) for v in share.values()]
    grid.bind("<Destroy>", lambda _e: _untrace(traces), add="+")

    plain = tk.Frame(body, bg=P2)
    for i, (what, why) in enumerate(SR.SHARE_PLAIN):
        tk.Label(plain, text=what, bg=P2, fg=C["text"], font=("Segoe UI", 10, "bold"), anchor="nw").grid(
            row=i, column=0, sticky="nw", padx=(8, 16), pady=4)
        tk.Label(plain, text=why, bg=P2, fg=C["muted"], font=("Segoe UI", 10), anchor="nw", justify="left",
                 wraplength=wrap - 230).grid(row=i, column=1, sticky="nw", pady=4)
    tk.Label(plain, text=SR.SHARE_NEVER, bg=P2, fg=C["text"], font=("Segoe UI", 10, "bold"), anchor="w").grid(
        row=len(SR.SHARE_PLAIN), column=0, columnspan=2, sticky="w", padx=8, pady=(8, 8))
    folded = tk.Frame(body, bg=P2)
    out["fold"] = _fold(body, P2, SR.SHARE_FOLD, folded, plain)
    for key, label, what, more in rows:
        r = tk.Frame(folded, bg=P2)
        r.pack(fill="x", pady=(0, gap), padx=(16, 0))
        top_r = tk.Frame(r, bg=P2)
        top_r.pack(anchor="w")
        ttk.Checkbutton(top_r, text=label, variable=share[key], style="Card.TCheckbutton").pack(side="left")
        if more:
            ti = tk.Label(top_r, text="ⓘ", bg=P2, fg=C["muted"], font=("Segoe UI", 9), cursor="question_arrow")
            ti.pack(side="left", padx=(4, 0))
            Tooltip(ti, more)
        tk.Label(r, text=what, bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                 wraplength=wrap).pack(fill="x", padx=(24, 0))
    out["folded"] = folded
    paint()
    return out
