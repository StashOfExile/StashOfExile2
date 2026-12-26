"""2.94.0: Settings › Privacy & community - one place for what leaves your PC and who you are when it does
(feedback: the community name lived in Money Makers, though the Leaderboards use it too).

  1. What leaves your PC: nothing, unless you turn something on below.
  2. Data sharing: the switches, each saying what is sent, why and where (the full table: "What's shared, and why?").
  3. Your community name: why you'd want one, what's stored, and everything you can do with it - pick / change it,
     inbox, reviewing, admin, move it to another PC, leave and delete.
  4. Your rights.

Money Makers and the Leaderboards keep a small 👤 chip that opens it. Nobody is asked for a name at start any more:
only when they do something that needs one (post, vote, report, share leaderboard times).
GGG ToS: nothing here touches the game."""
import tkinter as tk
from tkinter import ttk

from . import board as B
from . import communitymods as CM

# FINAL_LINES_V2 (owner, 2026-11-30): these match docs/PRIVACY.md in meaning. Each section shows its line; the ⓘ
# shows the rest. Checked against board/src/index.js: a download keeps no copy of the address (countDownload counts
# per day, list and app version only); only what you send is rate-limited by a hashed address kept for that day.
LEAVES_PC = ("Until you tick a box below, the community server gets only your IP address, app version and league, from "
             "the app's downloads. It keeps no copy of your IP address from downloads.")
LEAVES_PC_MORE = ("The app reads the game's log file, Client.txt, for zone changes, whispers, deaths and run times, "
                  "which Map Profit, Leaderboards and the helpers use. "
                  "It never changes the file, and the file never leaves your PC. The app downloads shared ratings, map "
                  "ranks, events, patch notes and poe.ninja prices from the community server. It contacts the "
                  "trade site for price checks and the league list, poe.ninja for prices when the community server's "
                  "copy doesn't answer, GitHub for update checks and game data, and GGG's image server and GitHub for "
                  "item pictures. Your wealth, stash contents, account name and character names never leave this PC.")
RIGHTS = "Untick a box and the app stops sending it immediately, including anything waiting to be sent."
RIGHTS_MORE = ("Leave and delete my data, in Settings › Privacy & community:\n"
               "• Deletes your Count me ID and the error reports only your install sent.\n"
               "• Removes your install ID from your Mod Book ratings, map ranks, campaign zones and "
               "unrecognized mod lines, so they can't be linked to you.\n"
               "• With a community account, deletes your name and leaderboard times. Your strats stay as 'Former "
               "member'.\n"
               "• 'Also delete everything I posted' deletes those too.")
from .config import SETTINGS, save_json
from .style import C, Tooltip, autowrap

PAGE = "Privacy & community"
NAME_STORED = ("Stored: your community name, and a key kept on this PC. Never your account or character name. The "
               "server keeps a scrambled, hashed copy of your IP address for one day to limit abuse, then deletes it.")
KEY_WARN = ("This file works like a password: anyone who has it can post as you. Keep it to yourself - don't upload, "
            "share or screenshot it. On the other PC: Settings › Privacy & community › Use a key file.")
LB_NAME = "Leaderboard times"
LB_LINE = ("Your best map, boss, trial and act times, with the day but not the time, under your community name. "
           "Needs Community data sharing and a community name.")


def share_rows():
    """r98 (owner: Setup matches Settings): Data sharing's rows, in order -> [(key, name, line, ⓘ or "")]. Settings ›
    Privacy & community and Setup's last page both draw these, so their names, lines and order can't differ."""
    from . import errorreports as ER
    from . import usage as US
    from .online import usagestats_send as USS
    return [("usage", "Count me as a user", US.LINE, US.DETAIL),
            ("stats", USS.NAME, USS.LINE, ""),
            ("share", "Community data sharing", CM.SHARE_LINE_HERE, ""),
            ("lb", LB_NAME, LB_LINE, ""),
            ("errors", ER.NAME, ER.LINE_HERE, "")]


def share_now():
    """Data sharing's switches as set now -> {key: bool}. Each is off until you tick it."""
    from . import errorreports as ER
    from . import usage as US
    from .online import usagestats_send as USS
    return {"usage": US.on(), "stats": USS.on(), "share": CM.sharing(), "lb": bool(SETTINGS.get("lb_share", False)), "errors": ER.on()}


def chip_text(me=None):
    me = B.signed_in() if me is None else me
    if not me:
        return "👤 Community name"
    return f"👤 {me.get('name', '?')}" + (" (admin)" if me.get("admin") else " (reviewer)" if me.get("reviewer") else "")


class CommunityPage:
    """Mixed into App."""

    def community_open(self):
        """The 👤 chips (Money Makers, Leaderboards) and every "pick a name" hint lead here."""
        self.open_settings_tab(PAGE)
        self.cy_paint()

    def build_privacy_community(self, section):
        P2 = C["panel2"]
        row = section(PAGE, "What leaves your PC", LEAVES_PC, more=LEAVES_PC_MORE)
        ttk.Button(row, text="What's shared, and why?", style="Quiet.TButton",
                   command=lambda: self.cm_ask(info=True)).pack(side="left")
        # ---- data sharing
        # 2.116.0 (P10): one line each - the whole story is behind "What's shared, and why?" (communitymods.WHAT)
        row = section(PAGE, "Data sharing", CM.SHARE_SUB_SETTINGS)
        g = tk.Frame(row, bg=P2)
        g.pack(fill="x")
        self.cm_share_var = tk.BooleanVar(value=self.cm_sharing())
        self.cy_lb_var = tk.BooleanVar(value=bool(SETTINGS.get("lb_share", False)))
        from . import errorreports as ER
        self.er_var = tk.BooleanVar(value=ER.on())
        from . import usage as US
        self.usage_var = tk.BooleanVar(value=US.on())
        from .online import usagestats_send as USS
        self.ustats_var = tk.BooleanVar(value=USS.on())
        how = {"usage": (self.usage_var, lambda: US.set_on(bool(self.usage_var.get()))),
               "stats": (self.ustats_var, lambda: USS.set_on(bool(self.ustats_var.get()))),
               "share": (self.cm_share_var, self.cm_share_changed),
               "lb": (self.cy_lb_var, self.cy_lb_switch),
               "errors": (self.er_var, lambda: self.er_set(bool(self.er_var.get())))}
        self.cy_rows = {}
        for i, (key, label, what, more) in enumerate(share_rows()):
            var, cmd = how[key]
            cb = ttk.Checkbutton(g, text=label, variable=var, command=cmd)
            cb.grid(row=i, column=0, sticky="nw", pady=2)
            if more:                                        # d11: which ID it is, one hover away
                tip = tk.Label(g, text="ⓘ", bg=P2, fg=C["muted"], font=("Segoe UI", 9))
                tip.grid(row=i, column=2, sticky="nw", padx=(4, 0), pady=2)
                Tooltip(tip, more)
            wl_ = tk.Label(g, text=what, bg=P2, fg=C["muted"], font=("Segoe UI", 9), justify="left", wraplength=520,
                           anchor="w")
            wl_.grid(row=i, column=1, sticky="ew", padx=(12, 0), pady=2)
            autowrap(wl_, pad=4, minw=200)                  # D3: wraps at Drawer width
            g.columnconfigure(1, weight=1)
            self.cy_rows[label] = cb
        ttk.Button(row, text="What error reports send", style="Quiet.TButton",
                   command=lambda: self.er_ask(info=True)).pack(anchor="w", pady=(4, 0))     # 2.137.0
        hr = tk.Frame(row, bg=P2)                                                               # 2.96.0
        hr.pack(fill="x", pady=(8, 0))
        # 2.120.0: Rate Mods is a page under Price Checks now (it was a window opened from here); nav phase 1: in Trade
        tk.Label(hr, text="Your mod ratings are part of it:", bg=P2, fg=C["muted"], font=("Segoe UI", 9)).pack(
            side="left")
        lk = tk.Label(hr, text="Settings › Price checking › Mod Lab ›", bg=P2, fg=C["accent"], cursor="hand2",
                      font=("Segoe UI", 9, "bold"))
        lk.pack(side="left", padx=(8, 0))
        lk.bind("<Button-1>", lambda e: self.rm_open())
        # ---- your community name
        row = section(PAGE, "Your community name", "Shown on what you post on Farming Strategies and beside your Leaderboard "
                                                   "times. Nothing else uses it.")
        from .privacy import NAME_RULE
        tk.Label(row, text=NAME_RULE, bg=P2, fg=C["accent"], font=("Segoe UI", 9), justify="left", wraplength=640,
                 anchor="w").pack(fill="x", pady=(0, 8))
        box = tk.Frame(row, bg=P2)
        box.pack(fill="x")
        self.cy_name_lbl = tk.Label(box, text="", bg=P2, fg=C["text"], font=("Segoe UI", 12, "bold"), anchor="w")
        self.cy_name_lbl.pack(fill="x")
        tk.Label(box, text=NAME_STORED, bg=P2, fg=C["muted"], font=("Segoe UI", 9), justify="left", wraplength=640,
                 anchor="w").pack(fill="x", pady=(2, 8))
        self.cy_btns = tk.Frame(box, bg=P2)
        self.cy_btns.pack(fill="x")
        self.cy_msg = tk.Label(box, text="", bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                               wraplength=640)
        self.cy_msg.pack(fill="x", pady=(8, 0))
        # ---- your rights
        row = section(PAGE, "Your rights", RIGHTS, more=RIGHTS_MORE)
        self.cy_rights = tk.Label(row, text="", bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w")
        self.cy_rights.pack(fill="x")
        lr = tk.Frame(row, bg=P2)
        lr.pack(fill="x", pady=(4, 0))
        tk.Label(lr, text="Privacy notes:", bg=P2, fg=C["muted"], font=("Segoe UI", 9)).pack(side="left")
        from .about_page import open_link                       # 2.116.0 (P10): links, not plain words
        for name in ("TOS.md", "README.md"):
            ln = tk.Label(lr, text=name + " ›", bg=P2, fg=C["blue"], font=("Segoe UI", 9, "bold"), cursor="hand2")
            ln.pack(side="left", padx=(8, 0))
            ln.bind("<Button-1>", lambda e, n=name: open_link(f"https://github.com/StashOfExile/StashOfExile2/blob/main/{n}"))
        self.cy_paint()

    # ---------------------------------------------------------------- the name part
    def cy_paint(self):
        """Redraw the name, its buttons and every 👤 chip."""
        for b in (getattr(self, "lb_acct", None),):           # (3.0.6: Farming Strategies' ⋯ menu says the name)
            if b is not None:
                try:
                    b.config(text=chip_text() + " ▾")
                except tk.TclError:
                    pass
        box = getattr(self, "cy_btns", None)
        if box is None:
            return
        try:
            for w in box.winfo_children():
                w.destroy()
        except tk.TclError:
            return
        me = B.signed_in()
        try:                                                     # 2.116.0: no name - nothing of yours on the board
            self.cy_rights.config(text="")
        except (AttributeError, tk.TclError):
            pass
        if not B.configured():
            self.cy_name_lbl.config(text="The community board isn't set up yet.")
            return
        self.cy_name_lbl.config(text=(f"You're {me.get('name', '?')}" + (" - admin" if me.get("admin") else
                                                                         " - reviewer" if me.get("reviewer") else ""))
                                if me else "No community name on this PC")
        self.cy_buttons = {}

        def btn(text, cmd, primary=False, state="normal"):
            b = ttk.Button(box, text=text, command=cmd, style="Primary.TButton" if primary else "TButton")
            b.pack(side="left", padx=(0, 8), pady=2)
            if state != "normal":
                b.state(["disabled"])
            self.cy_buttons[text] = b
            return b
        if not me:
            btn("Pick a name…", lambda: self.mm_join("join the community board"), primary=True)
            btn("Use a key file…", self.cy_import_key)
            btn("Leave and delete my data…", self.mm_leave)          # d11: your install's data, with no account too
            return
        nxt = self.bm_next_rename()
        btn("Change name…" + (f" (from {nxt})" if nxt else ""), self.mm_rename,
            state="disabled" if nxt and not me.get("admin") else "normal")
        btn("Inbox…", self.bm_inbox)
        if me.get("reviewer") or me.get("admin"):
            btn("Review queue…", self.bm_review_queue)
        if me.get("admin"):                                      # n20261130zi: read-only, admins only
            btn("Unmatched mods review…", self.ur_open)
            btn("Usage Statistics…", self.us_open)                # owner 14 Dec 2026: the weekly totals
        if me.get("reviewer"):
            btn("Stop reviewing", lambda: self.bm_reviewer(False))
        elif not me.get("admin"):
            btn("Become a reviewer", self.bm_reviewer)
        if not me.get("admin"):
            btn("Become admin…", self.mm_admin_key)
        btn("Move to another PC…", self.cy_export_key)
        btn("Leave and delete my data…", self.mm_leave)

    def cy_lb_switch(self):
        """Leaderboard times on / off (the same switch as Leaderboards › Share my times)."""
        return self.cy_lb_set(bool(self.cy_lb_var.get()))

    def cy_lb_set(self, on, ask=True):
        """Leaderboard times to on / off: Settings' switch and Setup's Done. ask=False: no name question (Setup
        asks for the name on its own page)."""
        on = bool(on)
        cv = getattr(self, "cy_lb_var", None)
        if cv is not None and bool(cv.get()) != on:
            cv.set(on)
        v = getattr(self, "lb_share_var", None)
        if v is not None and bool(v.get()) != on:
            v.set(on)
        if hasattr(self, "lb_share_switch") and v is not None:
            return self.lb_share_switch(ask=ask)
        SETTINGS["lb_share"] = on
        save_json("settings.json", SETTINGS)

    def cy_export_key(self, path=None):
        from tkinter import filedialog, messagebox
        if path is None:
            if not messagebox.askokcancel("Move to another PC", KEY_WARN, parent=self.root):
                return False
            path = filedialog.asksaveasfilename(parent=self.root, title="Save your community key",
                                                initialfile="soe2-community-key.json", defaultextension=".json",
                                                filetypes=[("Key file", "*.json")])
            if not path:
                return False
        ok, why = B.export_key(path)
        self.cy_say("Saved. Delete the file after the other PC uses it." if ok else why)
        return ok

    def cy_import_key(self, path=None):
        from tkinter import filedialog
        if path is None:
            path = filedialog.askopenfilename(parent=self.root, title="Your community key file",
                                              filetypes=[("Key file", "*.json")])
            if not path:
                return False

        def done(res):
            ok, d = res
            self.cy_say(f"This PC is {d.get('name', '?')} now." if ok else d)
            self.cy_paint()
            if hasattr(self, "mm_board_fetch") and ok:
                self.mm_board_fetch()
        self._bm_bg(lambda: B.import_key(path), done)
        return True

    def cy_say(self, text):
        m = getattr(self, "cy_msg", None)
        if m is not None:
            try:
                m.config(text=text)
            except tk.TclError:
                pass
        self._say(text, 6)

    def ur_admin(self):
        return bool((B.signed_in() or {}).get("admin"))

    def us_open(self):
        """Usage Statistics: the board's weekly totals of pages and tools, admins only, read-only."""
        from .pages import usage_review
        return usage_review.open_list(self)

    def ur_open(self):
        """n20261130zi: the admins' Review list of unmatched mods, read-only."""
        from .pages import unmatched_review
        return unmatched_review.open_list(self)
