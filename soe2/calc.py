"""A small calculator (2.0 beta 21; 2.74.0: over the game, from the overlay's bar): type a sum, press Enter. Only arithmetic is understood (nothing is run as code).
Writing "k" after a number means thousands (12k = 12000), handy for gold."""
import ast
import math
import operator
import re
import tkinter as tk

from .style import C, MONO
from .ui import fieldmark

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"sqrt": math.sqrt, "round": round, "abs": abs, "min": min, "max": max, "floor": math.floor,
          "ceil": math.ceil}


def _is_pct(n):
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_pct" and len(n.args) == 1


def evaluate(text, last=None):
    """'12k / 3 + 5%' -> a number. A percent after + or - is that percent of what comes before it, as in Windows
    Calculator: 100 + 5% is 105; anywhere else it's a hundredth: 200 * 5% is 10. Raises ValueError with a short reason for anything that isn't a sum."""
    t = (text or "").strip().replace(",", "").replace("×", "*").replace("÷", "/").replace("^", "**")
    if not t:
        raise ValueError("type a sum")
    t = re.sub(r"(\d+(?:\.\d+)?)\s*[kK]\b", r"(\1*1000)", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*[mM]\b", r"(\1*1000000)", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"_pct(\1)", t)
    if last is not None:
        t = re.sub(r"\bans\b", repr(last), t, flags=re.I)
        if re.match(r"^\s*[*/+]", t):                  # "* 2" carries on from the last answer
            t = repr(last) + t
    try:
        tree = ast.parse(t, mode="eval")
    except SyntaxError:
        raise ValueError("that isn't a sum")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, (ast.Add, ast.Sub)) and _is_pct(n.right):
                b = a * b                                   # 12 Dec 2026 owner: as Windows, 100 + 5% is 105
            if isinstance(n.op, ast.Pow) and abs(b) > 100:
                raise ValueError("power too big")
            return _OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if _is_pct(n):
            return ev(n.args[0]) / 100
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
            return _FUNCS[n.func.id](*[ev(a) for a in n.args])
        if isinstance(n, ast.Name) and n.id == "pi":
            return math.pi
        raise ValueError("only numbers and + - * / ( ) are understood")
    try:
        return ev(tree)
    except ZeroDivisionError:
        raise ValueError("can't divide by zero")


def fmt(v):
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        v = int(v)
    if isinstance(v, int):
        return f"{v:,}"
    return f"{v:,.6f}".rstrip("0").rstrip(".")


class CalcOverlay:
    """Mixed into App (2.74.0): the calculator over the game - a small window of a fixed size, like Notes: dragged
    where you want it, held by the overlay's one lock, in the overlay's look. Opened from Calc on the overlay's bar
    (Overlay › Options: its own switch, and whether it's on the bar). Feedback: move the calculator into the
    overlay, so it can be dragged around the screen and locked / unlocked, at a fixed size.
    GGG ToS: a window of the app's own - you type into it, nothing is sent to the game."""

    W = 248                                              # the window's fixed width (its height follows its keys)
    # 12 Dec 2026 owner: the keys of Windows Calculator's Standard view, plus ours: k, ( ), ans
    KEYS = (("MC", "MR", "M+", "M-", "MS"), ("%", "CE", "C", "⌫", "÷"), ("1/x", "x²", "√x", "(", ")"),
            ("7", "8", "9", "×", "k"), ("4", "5", "6", "-", "ans"), ("1", "2", "3", "+", "+/-"),
            ("0", ".", "="))
    EDITS = {"CE": "clear_entry", "⌫": "backspace", "1/x": "reciprocal", "x²": "square", "√x": "root",
             "+/-": "negate"}
    # Windows' memory keys, as there: Ctrl+M MS, Ctrl+R MR, Ctrl+P M+, Ctrl+Q M-, Ctrl+L MC. F9 is +/-.
    # Not bound, they clash with typing in the box: R for 1/x, @ for the root, Delete for CE.
    KEYBOARD = {"<Control-m>": "MS", "<Control-r>": "MR", "<Control-p>": "M+", "<Control-q>": "M-",
                "<Control-l>": "MC", "<F9>": "+/-"}

    def calc_cfg(self):
        from .config import SETTINGS
        c = SETTINGS.setdefault("calc_ov", {})
        c.setdefault("on", True)
        c.setdefault("shown", False)
        c.setdefault("x", None)
        c.setdefault("y", None)
        return c

    def calc_save(self):
        from .config import SETTINGS, save_json
        save_json("settings.json", SETTINGS)

    def calc_on_bar(self):
        return bool(self.calc_cfg()["on"]) and bool(self.bar_cfg().get("calc", True))

    def calc_ov_shown(self):
        w = getattr(self, "calc_win", None)
        return w is not None and w.winfo_exists() and getattr(w, "wanted", False)

    def calc_ov_toggle(self, show=None):
        """Show / hide it (show None: flip). -> shown."""
        show = (not self.calc_ov_shown()) if show is None else bool(show)
        if show and not self.calc_cfg()["on"]:
            self._say("The calculator is switched off: Overlay › On the Overlay › Calc.", 8)
            return False
        if show:
            if not self.calc_ov_shown():
                self.calc_ov_build()
                self.calc_win.show()
            self.calc_keyboard()
            self.root.after(120, self.calc_keyboard)     # (r75: again once the window is on screen)
        else:
            self.calc_ov_close(remember=False)
        self.calc_cfg()["shown"] = show
        self.calc_save()
        if getattr(self, "mg_win", None) is not None:
            self.merged_tool_mark("calc")                # (r75: its icon only - no flicker)
        return show

    def calc_ov_restore(self):
        c = self.calc_cfg()
        if c["on"] and c["shown"] and self.ov_enabled():          # 2.92.2: not while the overlay is disabled
            try:
                self.calc_ov_toggle(True)
            except Exception:
                self.log_error("showing the calculator")

    def calc_ov_close(self, remember=True):
        w, self.calc_win = getattr(self, "calc_win", None), None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass
        if remember:
            self.calc_cfg()["shown"] = False
            self.calc_save()
            if getattr(self, "mg_win", None) is not None:
                self.merged_tool_mark("calc")

    def calc_ov_restyle(self):
        """The overlay's lock or the theme changed: built again, where it was."""
        if self.calc_ov_shown():
            self.calc_ov_close(remember=False)
            self.calc_ov_build()
            self.calc_win.show()

    def _calc_spot(self):
        c = self.calc_cfg()
        if c["x"] is not None and c["y"] is not None:
            return int(c["x"]), int(c["y"])
        from .alerts_page import game_rect                # first time: right of the screen's middle, above the bar
        r = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        return r[0] + int(r[2] * 0.70), r[1] + int(r[3] * 0.45)

    def calc_ov_build(self):
        from .overlaywin import OverlayWindow, body_font, pal
        P = pal()
        bg, txt, mut = P["bg"], P["text"], P["muted"]
        body_f = body_font(P)                             # (the style's body font: its display font is for titles)
        locked = bool(self.tracker_cfg().get("mlocked"))

        def moved(x, y, _w, _h):
            self.calc_cfg().update(x=int(x), y=int(y))
            self.calc_save()
        x, y = self._calc_spot()
        w = OverlayWindow(self.root, "Calculator", "🧮", (x, y, None, None), palette=P, locked=locked,
                          on_lock=self.overlay_lock, on_close=lambda: self.calc_ov_close(), on_moved=moved,
                          follow_game=True, resizable=False)
        w.withdraw()
        body = tk.Frame(w.body, bg=bg, padx=8, pady=8)
        body.pack(fill="both", expand=True)
        self.calc_last = getattr(self, "calc_last", None)
        self.calc_var = tk.StringVar()
        ent = fieldmark.nolinks(
            tk.Entry(body, textvariable=self.calc_var, bg=P["field"] if P.get("field") else P["cell_bg"], fg=txt,
                     insertbackground=txt, relief="flat", highlightthickness=1, highlightbackground=P["line"],
                     highlightcolor=P["head"], font=(MONO, self.ov_font(12)), justify="right", width=1))
        ent.pack(fill="x", ipady=4)
        ent.bind("<Return>", lambda e: self.calc_go())
        ent.bind("<KP_Enter>", lambda e: self.calc_go())
        ent.bind("<Escape>", lambda e: (self.calc_var.set(""), "break")[1])
        # r74 owner, the 4th time: the number pad typed nothing. A key passed on to the box (shell._stray_key) or
        # read with NumLock off carries no character, so the box is given the keypad's own character here.
        for wdg in (ent, w):
            wdg.bind("<KeyPress>", self.calc_keypad, add="+")
        for seq, k in self.KEYBOARD.items():
            ent.bind(seq, lambda e, kk=k: (self.calc_key(kk), "break")[1])
        # r75 owner: the window itself being active is enough - a click anywhere in it, or it getting the keyboard,
        # puts the cursor in the box
        w.bind("<FocusIn>", lambda e: e.widget is w and ent.focus_set(), add="+")
        # r76 owner: a click anywhere on it - title, keys, history - is enough. A Toplevel's binding is in every
        # child's bindtags, so this one line covers the whole window.
        w.bind("<Button-1>", lambda e: self.calc_keyboard(), add="+")
        # 3.3.0 owner bug: typing did nothing - a window over the game never gets the keyboard by itself
        ent.bind("<Button-1>", lambda e: self.calc_keyboard(), add="+")
        self.calc_entry = ent
        self.calc_out = tk.Label(body, text=fmt(self.calc_last) if self.calc_last is not None else "", bg=bg,   # (2.114.0: blank, not "0")
                                 fg=P["head"], font=(MONO, self.ov_font(16), "bold"), anchor="e")
        self.calc_out.pack(fill="x", pady=(4, 0))
        self.calc_msg = tk.Label(body, text="12k = 12,000  ·  ans = last", bg=bg, fg=mut, font=(body_f, self.ov_font(8)),
                                 anchor="e")
        self.calc_msg.pack(fill="x")
        self.calc_mem_line = tk.Label(body, text="", bg=bg, fg=mut, font=(body_f, self.ov_font(8)), anchor="w")
        self.calc_mem_line.pack(fill="x")
        self.calc_mem_paint()
        keys = tk.Frame(body, bg=bg)
        keys.pack(fill="x", pady=(4, 0))
        self.calc_keys = {}
        for r, row in enumerate(self.KEYS):
            for c, k in enumerate(row):
                keys.columnconfigure(c, weight=1, uniform="k")
                eq = k == "="
                b = tk.Label(keys, text=k, bg=P["on_bg"] if eq and P.get("on_bg") else P["cell_bg"],
                             fg=P["head"] if eq else txt, font=(body_f, self.ov_font(10), "bold"), pady=4, cursor="hand2",
                             highlightthickness=1, highlightbackground=P["on_line"] if eq and P.get("on_line")
                             else P.get("cell_line") or P["line"])
                span = 3 if eq else 1                        # = takes the last row's free space
                b.grid(row=r, column=c, columnspan=span, sticky="nsew", padx=1, pady=1)
                b.bind("<Button-1>", lambda e, kk=k: self.calc_key(kk))
                self.calc_keys[k] = b
        tk.Label(body, text="RECENT  ·  click one to use it", bg=bg, fg=P["head"], font=(body_f, self.ov_font(8), "bold"),
                 anchor="w").pack(fill="x", pady=(8, 0))
        self.calc_hist = tk.Listbox(body, bg=bg, fg=mut, relief="flat", highlightthickness=0, height=3,
                                    font=(body_f, self.ov_font(10)), selectbackground=P["cell_bg"], selectforeground=txt,
                                    activestyle="none", width=1)
        self.calc_hist.pack(fill="x")
        for line in getattr(self, "_calc_lines", [])[:3]:
            self.calc_hist.insert("end", line)
        if not self.calc_hist.size():
            self.calc_hist.insert("end", "nothing yet")
        self.calc_hist.bind("<<ListboxSelect>>", lambda e: self.calc_reuse())
        w.update_idletasks()
        w.geometry(f"{self.ov_px(self.W)}x{w.winfo_reqheight()}")      # 2.78.3: the game's size      # a fixed size: as wide as W, as tall as its keys
        self.calc_win = w
        return w

    def calc_key(self, k):
        from .core import calcedit as E
        if k == "C":
            self.calc_var.set("")
        elif k == "=":
            self.calc_go()
        elif k in self.EDITS:
            self.calc_var.set(getattr(E, self.EDITS[k])(self.calc_var.get()))
            self.calc_entry.icursor("end")
        elif k in ("MC", "MS", "M+", "M-"):
            self.calc_memory(k)
        elif k == "MR":
            v = E.recall(getattr(self, "calc_mem", []))
            if v is not None:
                self.calc_entry.insert("end", repr(v))
        else:
            self.calc_entry.insert("end", {"÷": "/", "×": "*"}.get(k, k))
        self.calc_keyboard()

    def calc_memory(self, k):
        """MS, M+ and M- take the sum in the box worked out, or the last answer when the box is empty."""
        from .core import calcedit as E
        value = None
        if k != "MC":
            text = self.calc_var.get().strip()
            try:
                value = evaluate(text, self.calc_last) if text else self.calc_last
            except (ValueError, TypeError, OverflowError) as e:
                self.calc_msg.config(text=str(e).capitalize() + ".", fg=C["red"])
                return
        self.calc_mem = E.memory(getattr(self, "calc_mem", []), k, value)
        self.calc_mem_paint()

    def calc_mem_paint(self):
        lbl = getattr(self, "calc_mem_line", None)
        if lbl is None:
            return
        mem = getattr(self, "calc_mem", [])
        lbl.config(text=("M  " + "  ·  ".join(fmt(v) for v in mem[:3])) if mem else "")

    KEYPAD = {**{f"KP_{d}": str(d) for d in range(10)}, "KP_Decimal": ".", "KP_Separator": ".", "KP_Add": "+",
              "KP_Subtract": "-", "KP_Multiply": "*", "KP_Divide": "/", "KP_Insert": "0", "KP_End": "1",
              "KP_Down": "2", "KP_Next": "3", "KP_Left": "4", "KP_Begin": "5", "KP_Right": "6", "KP_Home": "7",
              "KP_Up": "8", "KP_Prior": "9", "KP_Delete": "."}

    def calc_keypad(self, e):
        ch = self.KEYPAD.get(e.keysym)
        ent = getattr(self, "calc_entry", None)
        if ch is None or ent is None:
            return None
        try:
            if ent.selection_present():
                ent.delete("sel.first", "sel.last")
            ent.insert("insert", ch)
            if e.widget is not ent:
                self.calc_keyboard()
        except tk.TclError:
            return None
        return "break"

    def calc_keyboard(self):
        """The typing box gets the keyboard: the window is made one that can take it, then the box has focus."""
        w, ent = getattr(self, "calc_win", None), getattr(self, "calc_entry", None)
        if w is None or ent is None:
            return
        try:
            if hasattr(w, "take_keyboard"):
                w.take_keyboard(ent)
            else:
                ent.focus_force()
        except tk.TclError:
            pass

    def calc_go(self):
        text = self.calc_var.get()
        try:
            v = evaluate(text, self.calc_last)
        except (ValueError, TypeError, OverflowError) as e:
            self.calc_msg.config(text=str(e).capitalize() + ".", fg=C["red"])
            return "break"
        from .overlaywin import pal
        self.calc_last = v
        self.calc_out.config(text=fmt(v))
        self.calc_msg.config(text=f"{text} =", fg=pal()["muted"])
        line = f"{text} = {fmt(v)}"
        self._calc_lines = [line] + getattr(self, "_calc_lines", [])[:49]
        if not getattr(self, "_calc_lines", [])[1:]:
            self.calc_hist.delete(0, "end")                  # (the "nothing yet" line)
        self.calc_hist.insert(0, line)
        if self.calc_hist.size() > 3:
            self.calc_hist.delete(3, "end")
        self.calc_var.set("")
        return "break"

    def calc_reuse(self):
        sel = self.calc_hist.curselection()
        if sel and " = " in self.calc_hist.get(sel[0]):
            line = self.calc_hist.get(sel[0])
            self.calc_var.set(line.rsplit(" = ", 1)[1].replace(",", ""))
            self.calc_entry.icursor("end")
            self.calc_entry.focus_set()
