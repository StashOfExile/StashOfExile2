"""Every ttk slider in the app, r188 owner, 9 Dec: a left click on the bar jumps the slider to that spot, and the
clicked slider takes the keyboard, so Left and Right move it one shown step per press.

install(root) once at start-up binds the TScale class. as_percent(scale) makes one step one shown percent on a
slider whose value runs 0 to 255, such as Opacity.
"""

_SHOWN = {}         # widget path -> (to_shown, from_shown) for sliders whose shown number isn't the raw value


def install(root):
    root.bind_class("TScale", "<Button-1>", lambda e: (_focus(e.widget), e.widget.tk.call(
        "ttk::scale::Jump", str(e.widget), e.x, e.y), "break")[-1])
    for seq, d in (("<<PrevChar>>", -1), ("<<PrevLine>>", -1), ("<<NextChar>>", 1), ("<<NextLine>>", 1)):
        root.bind_class("TScale", seq, lambda e, d=d: (step(e.widget, d), "break")[-1])


def _focus(w):
    try:
        w.focus_set()
    except Exception:           # the slider's window is closing, so there is nothing to focus
        pass


def as_percent(scale, top=255):
    _SHOWN[str(scale)] = (lambda v: round(float(v) * 100 / top), lambda p: round(p * top / 100))
    scale.bind("<Destroy>", lambda e: _SHOWN.pop(str(scale), None), add="+")


def step(w, delta):
    """One shown step up or down, kept inside the slider's range."""
    lo, hi = float(w.cget("from")), float(w.cget("to"))
    if lo > hi:
        lo, hi, delta = hi, lo, -delta
    v = float(w.get())
    conv = _SHOWN.get(str(w))
    if conv:
        to_shown, from_shown = conv
        new = from_shown(to_shown(v) + delta)
        if new == v:
            new = v + delta
    else:
        new = v + delta
    w.set(max(lo, min(hi, new)))
