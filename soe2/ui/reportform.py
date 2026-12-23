"""A82, owner 22 Dec 2026: Report a Bug and Suggest a Feature or Improvement, one form each. One box, an Add my logs
tick on a bug report, Send. One Send press makes one request to the community board, which posts it in our Discord
forum; the form then shows "Sent as B-n" or "Sent as S-n" with a link to the post. No My reports page and no status
tracking in the app: players follow their post in Discord.

Built hidden and shown once. A send, a failure and a new value update the same widgets in place."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..core import reportpost as RP
from ..online import reportsend
from ..style import C, over_app
from . import fieldmark
from .outlink import MARK, OutLink

# Every string is a draft for the owner's OK.
WORDS = {
    "bug_title": "Report a Bug",
    "idea_title": "Suggest a Feature or Improvement",
    "bug_where": "Send posts your report in bug-reports on our Discord, where anyone in the server can read it.",
    "idea_where": "Send posts your idea in feature-or-improvement on our Discord, where anyone in the server can "
                  "read it.",
    "bug_ask": "What went wrong?",
    "idea_ask": "What would you like?",
    "logs": "Add my logs",
    "logs_line": "Adds where in the app's code each recent error happened and its type, never messages, items or chat.",
    "send": "Send",
    "cancel": "Cancel",
    "close": "Close",
    "sending": "Sending…",
    "need": "Still needed: 10 or more letters.",
    "long": "Keep it under 1500 characters.",
    "sent": "✓ Sent as {code}",
    "post_link": "{code} on Discord",
    "bug_forum": "bug-reports on Discord",
    "idea_forum": "feature-or-improvement on Discord",
    "failed": "⚠ {why}",
}


def _invite(kind):
    from ..about_page import BUGS_INVITE, IDEAS_INVITE
    return BUGS_INVITE if kind == "bug" else IDEAS_INVITE


def open_form(app, kind, text=""):
    """The form for kind, bug or idea; the open one comes to the front instead of a second one."""
    forms = app.__dict__.setdefault("report_forms", {})
    f = forms.get(kind)
    if f is not None and f.alive():
        f.win.lift()
        return f
    f = forms[kind] = ReportForm(app, kind, text)
    return f


class ReportForm:
    def __init__(self, app, kind, text=""):
        self.app, self.kind = app, kind
        self.busy = self.sent = False
        self.state = ""                                  # "", need, busy, failed or sent: what msg shows
        P1, P2 = C["panel"], C["panel2"]
        win = self.win = tk.Toplevel(app.root)
        win.withdraw()
        over_app(win, app.dlg_parent())
        win.title(WORDS[f"{kind}_title"])
        win.configure(bg=P1)
        win.transient(app.root)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind("<Escape>", lambda e: self.close())
        f = tk.Frame(win, bg=P1, padx=16, pady=12)
        f.pack(fill="both", expand=True)
        tk.Label(f, text=WORDS[f"{kind}_title"], bg=P1, fg=C["accent"], font=("Segoe UI", 12, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(f, text=WORDS[f"{kind}_where"], bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w",
                 justify="left", wraplength=520).pack(fill="x", pady=(2, 8))
        btns = tk.Frame(f, bg=P1)                        # the buttons first, at the bottom: never cut off
        btns.pack(side="bottom", fill="x", pady=(8, 0))
        self.send_btn = ttk.Button(btns, text=WORDS["send"], style="Primary.TButton", command=self.send)
        self.send_btn.pack(side="right")
        self.cancel_btn = ttk.Button(btns, text=WORDS["cancel"], style="Quiet.TButton", command=self.close)
        self.cancel_btn.pack(side="right", padx=(0, 8))
        after = tk.Frame(f, bg=P1)
        after.pack(side="bottom", fill="x", pady=(8, 0))
        self.msg = tk.Label(after, text="", bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                            wraplength=520)
        self.msg.pack(side="left")
        self.link = OutLink(after, WORDS[f"{kind}_forum"], url=_invite(kind), bg=P1, font=("Segoe UI", 9))
        tk.Label(f, text=WORDS[f"{kind}_ask"], bg=P1, fg=C["text"], font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill="x", pady=(0, 2))
        self.box = fieldmark.nolinks(
            tk.Text(f, height=8, width=64, bg=P2, fg=C["text"], insertbackground=C["text"], relief="flat",
                    highlightthickness=1, highlightbackground=C["line"], wrap="word", font=("Segoe UI", 9)))
        self.box.pack(fill="both", expand=True)
        self.box.bind("<KeyRelease>", lambda e: self.refresh())
        self.box.bind("<Tab>", lambda e: (e.widget.tk_focusNext().focus_set(), "break")[1])
        if text:
            self.box.insert("1.0", text)
        self.logs_on = tk.BooleanVar(value=False)        # ticked only by the player
        self.logs_tick = None
        if kind == "bug":
            self.logs_tick = ttk.Checkbutton(f, text=WORDS["logs"], variable=self.logs_on,
                                             style="Bar.TCheckbutton")
            self.logs_tick.pack(anchor="w", pady=(8, 0))
            tk.Label(f, text=WORDS["logs_line"], bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w",
                     justify="left", wraplength=520).pack(fill="x")
        self.refresh()
        win.deiconify()
        self.box.focus_set()

    def alive(self):
        try:
            return bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def close(self):
        forms = getattr(self.app, "report_forms", {})
        if forms.get(self.kind) is self:
            forms.pop(self.kind, None)
        try:
            self.win.destroy()
        except tk.TclError:
            pass

    def text(self):
        return self.box.get("1.0", "end-1c")

    def _say(self, state, text, fg):
        self.state = state
        self.msg.config(text=text, fg=fg)

    def refresh(self):
        """Send is gray, with the line saying what is still needed, until the box has enough words."""
        if self.busy or self.sent or not self.alive():
            return
        t = self.text().strip()
        ok = RP.ready(t)
        self.send_btn.config(state="normal" if ok else "disabled")
        if self.state in ("", "need"):
            self._say("" if ok else "need", "" if ok else WORDS["long"] if len(t) > RP.TEXT_MAX else WORDS["need"],
                      C["muted"])

    def send(self):
        """One press, one request. Nothing goes out while the box holds a link or too few words."""
        if self.busy or self.sent:
            return
        if not fieldmark.ok_in(self.win):
            return
        text = self.text()
        if not RP.ready(text):
            self.refresh()
            return
        from ..feedback_page import os_line
        kind, logs, osn = self.kind, bool(self.logs_on.get()), os_line()
        self.busy = True
        self.send_btn.config(state="disabled")
        self._say("busy", WORDS["sending"], C["muted"])
        self.app.run_bg(lambda: reportsend.send(kind, text, logs, osn), self.done)

    def done(self, res):
        self.busy = False
        if not self.alive():
            return
        try:
            ok, what, url = res
        except (TypeError, ValueError):
            buglog.caught()
            ok, what, url = False, "Couldn't send it. Try again.", ""
        if ok:
            self.sent = True
            self._say("sent", WORDS["sent"].format(code=what), C["green"])
            label = WORDS["post_link"].format(code=what) if url else WORDS[f"{self.kind}_forum"]
            self.link.config(text=label + MARK)
            self.link.set_url(url or _invite(self.kind))
            self.box.config(state="disabled")
            if self.logs_tick is not None:
                self.logs_tick.state(["disabled"])
            self.send_btn.config(state="disabled")
            self.cancel_btn.config(text=WORDS["close"])
        else:
            self._say("failed", WORDS["failed"].format(why=what), C["red"])
            self.link.config(text=WORDS[f"{self.kind}_forum"] + MARK)
            self.link.set_url(_invite(self.kind))
            self.send_btn.config(state="normal")
        if not self.link.winfo_manager():
            self.link.pack(side="left", padx=(12, 0))
