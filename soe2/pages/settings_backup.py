"""Settings › Advanced › Settings backup (i0516 owner): pick a day, Restore, and the app starts again with the
settings of that day. The copies themselves: soe2/core/setbackup.py."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..config import DATA_DIR, DEFAULTS, SETTINGS, save_json
from ..core import setbackup as SB
from ..style import C
from ..ui.askbox import ask
from ..ui.dropdown import dropdown, set_values

NONE_YET = "No backups yet."


def tick(app):
    """Today's copy, once a day. Called at start and from the app's 30-second tick; cheap when today has one."""
    import datetime as _dt
    today = _dt.date.today().isoformat()
    if getattr(app, "_setbak_day", None) == today:
        return False
    app._setbak_day = today
    try:
        from ..privacy import known_names
        return SB.daily(DATA_DIR, SETTINGS, today=today, names=list(known_names()))
    except Exception:
        buglog.caught()
        return False


def build(app, row, bg):
    """The day dropdown and Restore. -> {"var", "box", "restore", "msg", "fill", "go"} for tests."""
    words = {}
    var = tk.StringVar()
    box = dropdown(row, var, [], width=26, on_pick=lambda _v: grey())
    box.pack(side="left")
    restore = ttk.Button(row, text="Restore", command=lambda: go())
    restore.pack(side="left", padx=(8, 0))
    msg = tk.Label(row, text="", bg=bg, fg=C["muted"], font=("Segoe UI", 9))
    msg.pack(side="left", padx=(8, 0))

    def grey():
        restore.state(["!disabled"] if words.get(var.get()) else ["disabled"])

    def fill():
        words.clear()
        words.update({w: d for d, w in SB.listed(DATA_DIR)})
        set_values(box, list(words), keep=True)
        if var.get() not in words:
            var.set(next(iter(words), ""))
        msg.config(text="" if words else NONE_YET)
        grey()

    def go():
        day = words.get(var.get())
        if day:
            ask(app.root, f"Restore your settings from {var.get()}? The app starts again.",
                [("Restore", lambda: restore_day(app, day, msg)), ("Cancel", lambda: None)])

    fill()
    for ev in ("<Map>", "<FocusIn>"):                       # a copy made while Settings was open shows up
        row.bind(ev, lambda _e: fill(), add="+")
    return {"var": var, "box": box, "restore": restore, "msg": msg, "fill": fill, "go": go}


def restore_day(app, day, msg=None):
    """Put that day's settings in place, keep this PC's private ones, and start the app again."""
    merged = SB.restored(DATA_DIR, day, SETTINGS)
    if merged is None:
        if msg is not None and msg.winfo_exists():
            msg.config(text="That backup can't be read. Pick another day.", fg=C["red"])
        return False
    full = {**DEFAULTS, **merged}
    SETTINGS.clear()
    SETTINGS.update(full)
    save_json("settings.json", SETTINGS)
    app.restore_settings = full                          # on_close writes it last, after its own save
    app.restart_app()
    return True
