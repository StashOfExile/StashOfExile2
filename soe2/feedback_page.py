"""The update badge and Report a bug (2.48.0), both on the taskbar so they're there whatever window you're in.
2.74.2: a new version shows in the sidebar instead, above Toolkit and Settings (the taskbar badge is for no sidebar).

Update badge: a quiet look at GitHub's latest release a little after start and every hour. A newer version puts
"⬆ Update x.y.z" on the taskbar; clicking it is the same as Settings > Updates > Check for updates (asks before
downloading). It never downloads by itself (that's still the Settings option).

Report a bug: a small form - what happened, how to make it happen, what you expected - and, if you tick them, the
app's log and the screen setup. Owner, 14 Dec 2026: the app sends nothing. One press copies the message, shown word for
word, and opens the bug-reports forum on our Discord, where the player posts it under their own account. Older
versions still send through the board to GitHub; the board keeps that route for them.

Suggest a Feature or Improvement (3.2.0, owner; renamed 14 Dec 2026): the same way for an idea - a small form: the idea, how it would help, a name to be
credited by if it ships, all but the idea optional. Owner, 14 Dec 2026: copied and posted on the feature-or-improvement
forum, like a bug report."""
import os
import platform
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import ttk

from . import buglog
from .config import APP_VERSION, SETTINGS
from .style import C, Tooltip, over_app
from .core import reportmsg
from .ui import fieldmark

FAILED = object()                                    # the log's cleaning failed: the log part is left out

UPDATE_EVERY = 3600                 # 2.79.1 (feedback): every hour (was 6 h)



PREVIEW_LABEL = "Your message, as it is copied"
SETUP_LABEL = "Include screen configuration"
LOG_LABEL = "Include logs"
SAVE_LOGS_BTN = "Save logs"
LOGS_SAVED = "✓ Saved. Attach the file to your post in Discord."
LOGS_NOT_SAVED = "Couldn't save your logs. Try again."
# Owner, 14 Dec 2026: reports are posted by the player on our Discord; the app copies the message and opens the forum.
REPORT_HEAD = "Post your bug report in bug-reports on our Discord."
SECURITY_LINE = "Have a security problem? Don't post it, email it."
COPY_BTN = "Copy and open Discord"
BUG_COPIED = "✓ Copied. In Discord, open bug-reports, click New Post and press Ctrl+V."
BUG_NOT_COPIED = "Couldn't copy your report. Try again."
SHOT_HEAD = "Screenshots are encouraged to help figure out your problem."
SHOT_LINES = ("Windows: Win+Shift+S, then Ctrl+V in Discord.", "Linux: your desktop's screenshot key.")
# Owner, 13 Dec 2026: malware comments on app issues. The same words close every issue the board opens.
NO_COMMANDS = "We will never ask you to run commands. Don't run code from comments."


def os_line():
    """3.0.6 (bug reports say the OS and the version): "Windows 11" / "Windows 10", or on Linux the distro
    family, the desktop and the session ("Linux (arch) · Hyprland · wayland") - never a build number or user name."""
    import sys
    if sys.platform == "win32":
        try:
            build = int((platform.version() or "0").split(".")[-1])
        except ValueError:
            build = 0
        return "Windows 11" if build >= 22000 else f"Windows {platform.release()}"
    if sys.platform.startswith("linux"):
        try:
            from . import linsys
            d = linsys.distro() or "?"
            return f"Linux ({d}) · {linsys.desktop() or '?'} · {linsys.session_type() or '?'}"
        except Exception:
            return "Linux"
    return platform.system() or "?"

class FeedbackPage:
    """Mixed into App."""

    # ================================================================ taskbar
    def build_feedback(self):
        tb = "#111b30"
        self.upd_badge = tk.Label(self.shell.task_right, text="", bg=C["accent"], fg="#1a1206", padx=8, pady=4,
                                  cursor="hand2", font=("Segoe UI", 9, "bold"))
        self.upd_badge.bind("<Button-1>", lambda e: self.update_go())
        self.bug_btn = tk.Label(self.shell.task_right, text="🐞 Report a bug", bg=tb, fg="#cfdaf0", padx=8, pady=4,
                                cursor="hand2", font=("Segoe UI", 9), highlightthickness=1,
                                highlightbackground="#3d5582")
        self.bug_btn.pack(in_=self.shell.task_right, side="left", padx=4, before=self.league_chip)
        self.bug_btn.bind("<Button-1>", lambda e: self.bug_report_open())
        self.idea_btn = tk.Label(self.shell.task_right, text="💡 Suggest a Feature or Improvement", bg=tb, fg="#cfdaf0", padx=8,
                                 pady=4, cursor="hand2", font=("Segoe UI", 9), highlightthickness=1,
                                 highlightbackground="#3d5582")
        self.idea_btn.pack(in_=self.shell.task_right, side="left", padx=4, before=self.bug_btn)
        self.idea_btn.bind("<Button-1>", lambda e: self.idea_open())
        from .ui import discordmark
        self.discord_btn = discordmark.button(self.shell.task_right, self.discord_open, beside=self.bug_btn)
        self.discord_btn.pack(in_=self.shell.task_right, side="left", padx=4, before=self.league_chip)
        self.upd_latest = None
        self.root.after(15000, self.quiet_update_check)

    def discord_open(self):
        """The status bar's Discord button: our server, from the app's one invite."""
        from .about_page import DISCORD_URL, open_link
        open_link(DISCORD_URL)

    def quiet_update_check(self):
        """Every hour: is there a newer release? Shows the badge. 2.100.0 (feedback): it follows Preview builds (it
        only ever looked at full releases, so with previews on it never found one), and with Settings' update
        switches on, a newer version also gets a card, or is fetched quietly and installs when the app next starts."""
        from .config import SETTINGS, TEST_BUILD
        if TEST_BUILD:                                  # 3.3.0: a test build never updates itself
            return

        def work():
            from .updates import latest_release
            try:
                kind, data = latest_release()
            except Exception:
                kind, data = "error", {}
            self.ui_q.put(("update_badge", data.get("tag_name") if kind == "ok" else None))
        threading.Thread(target=work, daemon=True).start()
        self.root.after(UPDATE_EVERY * 1000, self.quiet_update_check)

    def update_found(self, tag):
        """A check during the session found a newer version: a card once per version (when an update switch is on)."""
        from .config import SETTINGS, pretty_version
        if getattr(self, "_upd_told", None) == tag or getattr(self, "_upd_busy", False):
            return False
        if not (SETTINGS.get("auto_update") or SETTINGS.get("auto_check_updates")):
            return False
        self._upd_told = tag
        from .config import APP_DIR
        from .core import readyupdate
        if SETTINGS.get("auto_update") and readyupdate.failed(APP_DIR) != tag:   # owner, 24 Dec 2026: fetched quietly, no card; it installs
            self.check_updates("auto")                   # when the app next starts
            return True
        self.info_card(f"Version {pretty_version(tag)} is out - you have {pretty_version()}.",
                       [("Update now", lambda: self.check_updates("ask")), ("Later", lambda: None)], secs=120)
        return True

    def update_go(self):
        """The update button: Restart to update once the new version is downloaded, else what's new and Update now."""
        ready = getattr(self, "upd_ready", None)
        return self.update_restart() if ready and ready == getattr(self, "upd_latest", None) else self.check_updates("ask")

    def ev_update_badge(self, tag):
        from .updates import is_newer
        from .config import pretty_version
        sb = getattr(self.shell, "sidebar", None)
        if tag and is_newer(tag, APP_VERSION):
            self.upd_latest = tag
            try:
                self.update_found(tag)
            except Exception:
                buglog.caught()
            ready = getattr(self, "upd_ready", None) == tag
            self.upd_badge.config(text="⬆ Restart to update" if ready else f"⬆ Update {pretty_version(tag)}")
            if sb is not None:                               # 2.74.2: in the sidebar, above Settings
                sb.redraw()
                return
            if not self.upd_badge.winfo_ismapped():
                self.upd_badge.pack(in_=self.shell.task_right, side="left", padx=4,
                                    before=getattr(self, "idea_btn", None) or self.bug_btn)
            from .style import Tooltip
            Tooltip(self.upd_badge, f"Version {pretty_version(tag)} is ready. Installs it now; else it installs at the next start."
                    if ready else f"Version {pretty_version(tag)} is out; opens what's new and asks before updating.")
        else:
            self.upd_latest = None
            self.upd_badge.pack_forget()
            if sb is not None:
                sb.redraw()

    # ================================================================ Report a bug
    def bug_report_text(self, what, steps, expected, contact, with_log, with_setup=False):
        """Exactly what is sent, shown in the form before you send it. with_setup: 3.2.0, the screen setup part."""
        from .privacy import public_league, scrub_names
        try:
            sh = self.root.winfo_screenheight()
        except tk.TclError:
            sh = 0
        parts = [f"**What happened**\n{what.strip()}"]
        if steps.strip():
            parts.append(f"**How to make it happen**\n{steps.strip()}")
        if expected.strip():
            parts.append(f"**What I expected**\n{expected.strip()}")
        # 2.89.3: no exact Windows build or screen size (they help pick one person out); a private league's name stays here
        res = "4K" if sh >= 2000 else "1440p" if sh >= 1400 else "1080p" if sh >= 1000 else "under 1080p" if sh else "?"
        parts.append(f"**App** {APP_VERSION} · {os_line()} · {res} · "
                     f"league {public_league(SETTINGS.get('league')) or '?'}")
        if with_setup:
            parts.append(getattr(self, "bug_setup", "") or "**Screen setup**\nReading it…")
        if with_log:                                 # 2.115.0: the one log - the last crash / freeze / slow report and
            diag = self._bug_diag_text()             # the newest entries of app_log.txt, cleaned, capped
            parts.append("**App log**\nReading it…" if diag is None else
                         "**App log**\nLeft out: it couldn't be cleaned." if diag is FAILED else
                         diag or "**App log**\n(nothing logged - no errors, crashes or freezes)")
        return scrub_names("\n\n".join(parts))      # 2.89.3: every word - your names / paths never reach the issue

    def _bug_diag_text(self):
        """The log part, cleaned once per open form, off the window thread. None until it's ready; FAILED when the
        cleaning failed, and then the log is left out. The raw log is never shown or sent."""
        diag = getattr(self, "_bug_diag", None)
        if diag is None and not getattr(self, "_bug_diag_busy", False) and getattr(self, "bug_win", None) is not None:
            self._bug_diag_busy = True
            from . import buglog

            def work():
                try:
                    return buglog.diagnostics() or ""
                except Exception:
                    buglog.caught()
                    return FAILED

            def done(t):
                self._bug_diag, self._bug_diag_busy = t, False
                if getattr(self, "_bug_diag_async", False):
                    self._bug_preview()
            self._bug_diag_async = False
            self.run_bg(work, done)
            self._bug_diag_async = True
        return getattr(self, "_bug_diag", None)

    def bug_report_open(self, title="", what=""):
        """A82, owner 22 Dec 2026: the one Report a Bug form, sent through the board as B-n. title and what: filled in
        for you, as the "app closed by itself" message's Report it does."""
        from .ui.reportform import open_form
        return open_form(self, "bug", "\n".join(t for t in (title, what) if t))

    def idea_open(self):
        """A82: the one Suggest a Feature or Improvement form, sent through the board as S-n."""
        from .ui.reportform import open_form
        return open_form(self, "idea")

    def bug_copy_open(self, title="", what=""):
        """The copy-and-open form from 14 Dec. title / what (2.115.0): filled in for you."""
        P1, P2 = C["panel"], C["panel2"]
        if getattr(self, "bug_win", None) is not None:
            try:
                self.bug_win.lift()
                return self.bug_win
            except tk.TclError:
                pass
        win = tk.Toplevel(self.root)
        self._bug_diag, self._bug_diag_busy = None, False
        over_app(win, self.dlg_parent())               # 2.114.3: over the app, on its monitor
        win.title("Report a bug")
        win.configure(bg=P1)
        win.transient(self.root)
        try:                                           # the preview needs room: tall, but never past the screen
            tall = max(560, min(900, win.winfo_screenheight() - 80))
        except tk.TclError:
            tall = 660
        win.geometry(f"640x{tall}")
        win.minsize(520, 560)
        self.bug_win = win
        win.protocol("WM_DELETE_WINDOW", self._bug_close)
        f = tk.Frame(win, bg=P1, padx=16, pady=12)
        f.pack(fill="both", expand=True)
        tk.Label(f, text="Report a bug", bg=P1, fg=C["accent"], font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(f, text=REPORT_HEAD, bg=P1,
                 fg=C["muted"], font=("Segoe UI", 9), wraplength=600, justify="left", anchor="w").pack(fill="x",
                                                                                                       pady=(2, 4))
        tk.Label(f, text="⚠ " + NO_COMMANDS, bg=P1, fg=C["text"], font=("Segoe UI", 9, "bold"), wraplength=600,
                 justify="left", anchor="w").pack(fill="x", pady=(0, 4))
        sec = tk.Frame(f, bg=P2, highlightthickness=1, highlightbackground=C["line"], padx=8, pady=8)
        sec.pack(fill="x", pady=(0, 8))
        tk.Label(sec, text=SECURITY_LINE, bg=P2, fg=C["text"], font=("Segoe UI", 9)).pack(side="left")
        from .about_page import SECURITY_EMAIL, open_link
        mail = tk.Label(sec, text=SECURITY_EMAIL, bg=P2, fg=C["accent"], font=("Segoe UI", 9, "underline"),
                        cursor="hand2", takefocus=1)
        mail.pack(side="left", padx=(8, 0))
        mail.bind("<Button-1>", lambda e: open_link("mailto:" + SECURITY_EMAIL))
        mail.bind("<Return>", lambda e: open_link("mailto:" + SECURITY_EMAIL))
        self.bug_vars = {}

        def field(key, label, h=0):
            tk.Label(f, text=label, bg=P1, fg=C["text"], anchor="w").pack(fill="x", pady=(4, 2))
            if h:
                t = fieldmark.nolinks(
                    tk.Text(f, height=h, bg=P2, fg=C["text"], insertbackground=C["text"], relief="flat",
                            highlightthickness=1, highlightbackground=C["line"], wrap="word", font=("Segoe UI", 9)))
                t.pack(fill="x")
                t.bind("<KeyRelease>", lambda e: self._bug_preview())
                # 2.50.0: Tab moves on to the next box (in a text box it typed a tab character)
                t.bind("<Tab>", lambda e: (e.widget.tk_focusNext().focus_set(), "break")[1])
                t.bind("<Shift-Tab>", lambda e: (e.widget.tk_focusPrev().focus_set(), "break")[1])
                self.bug_vars[key] = t
            else:
                v = tk.StringVar()
                fieldmark.nolinks(ttk.Entry(f, textvariable=v)).pack(fill="x")
                v.trace_add("write", lambda *a: self._bug_preview())
                self.bug_vars[key] = v
        field("title", "Describe the issue.")
        field("what", "What happened?", 3)
        field("steps", "What steps can be done to reproduce the issue?", 3)
        field("expected", "What did you expect? Optional", 2)
        self.bug_log = tk.BooleanVar(value=False)                # ticked only by you
        logs = tk.Frame(f, bg=P1)
        logs.pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(logs, text=LOG_LABEL, variable=self.bug_log, command=self._bug_preview,
                        style="Bar.TCheckbutton").pack(side="left")
        self.bug_save_logs = ttk.Button(logs, text=SAVE_LOGS_BTN, command=self.bug_logs_save)
        self.bug_save_logs.pack(side="left", padx=(12, 0))
        self.bug_setup_on = tk.BooleanVar(value=False)     # ticked only by you; shown before it is copied
        ttk.Checkbutton(f, text=SETUP_LABEL, variable=self.bug_setup_on, style="Bar.TCheckbutton",
                        command=self._bug_preview).pack(anchor="w")
        shot = tk.Frame(f, bg=P2, highlightthickness=1, highlightbackground=C["orange"], padx=8, pady=8)
        shot.pack(fill="x", pady=(8, 4))
        tk.Label(shot, text=SHOT_HEAD, bg=P2, fg=C["text"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
        for line in SHOT_LINES:
            tk.Label(shot, text=line, bg=P2, fg=C["text"], font=("Segoe UI", 9), anchor="w").pack(fill="x")
        self.bug_setup = ""
        b = tk.Frame(f, bg=P1)                   # 2.50.0: the buttons first, at the bottom - never cut off
        b.pack(side="bottom", fill="x", pady=(8, 0))
        self.bug_msg = tk.Label(f, text="", bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                                wraplength=600)          # its own row above the buttons: the Copied steps fit
        self.bug_msg.pack(side="bottom", fill="x", pady=(8, 0))
        tk.Label(f, text=PREVIEW_LABEL, bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w").pack(fill="x")
        self.bug_prev = fieldmark.shown(
            tk.Text(f, height=6, bg=C["bg"], fg=C["muted"], relief="flat", wrap="word",
                    font=("Consolas", 9), highlightthickness=1, highlightbackground=C["line"],
                    takefocus=0))
        self.bug_prev.pack(fill="both", expand=True)
        self.bug_send_btn = ttk.Button(b, text=COPY_BTN, style="Primary.TButton", command=self.bug_copy)
        self.bug_send_btn.pack(side="right")
        ttk.Button(b, text="Cancel", style="Quiet.TButton", command=self._bug_close).pack(side="right", padx=(0, 8))
        if title:
            self.bug_vars["title"].set(title)
        if what:
            self.bug_vars["what"].insert("1.0", what)
        self._bug_preview()
        self._bug_setup_read()
        return win

    def bug_logs_save(self, path=None):
        """Save logs: one cleaned text file of every log, saved where you pick, for your Discord post. path: tests."""
        from .core import logbundle as LB
        now = time.strftime("%Y-%m-%d %H:%M")
        if path is None:
            from tkinter import filedialog
            start = os.path.join(os.path.expanduser("~"), "Downloads")
            path = filedialog.asksaveasfilename(initialfile=LB.file_name(now), defaultextension=".txt",
                                                initialdir=start if os.path.isdir(start) else None,
                                                filetypes=[("Text", "*.txt")])
        if not path:
            return

        def work():
            from .config import DATA_DIR
            text, _used = LB.build(DATA_DIR, version=APP_VERSION, now=now)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            return True

        def done(ok):
            try:
                self.bug_msg.config(text=LOGS_SAVED if ok else LOGS_NOT_SAVED, fg=C["green"] if ok else C["orange"])
            except (tk.TclError, AttributeError):
                pass

        def safe():
            try:
                return work()
            except Exception:
                buglog.caught()
                return False
        self.run_bg(safe, done)

    def _bug_close(self):
        w, self.bug_win = getattr(self, "bug_win", None), None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass

    def _bug_val(self, key):
        v = self.bug_vars[key]
        return v.get("1.0", "end-1c") if isinstance(v, tk.Text) else v.get()

    def _bug_ready(self):
        """3.0.6 (Send appeared to do nothing - the title or the text was too short and the red line went unseen):
        Send stays gray, and the line under it says what's still needed, until both are long enough."""
        need = []
        if len(self._bug_val("title").strip()) < 4:
            need.append("a title of 4+ letters")
        if len(self._bug_val("what").strip()) < 10:
            need.append("10+ letters on what happened")
        if self._bug_log_waiting():
            need.append("the app log to finish reading")
        try:
            if getattr(self, "bug_send_btn", None) is not None and str(self.bug_send_btn.cget("text")) == COPY_BTN:
                self.bug_send_btn.config(state="disabled" if need else "normal")
            if getattr(self, "bug_msg", None) is not None and self.bug_msg.cget("fg") not in (C["orange"], C["green"]):
                self.bug_msg.config(text=("Still needed: " + " and ".join(need) + ".") if need else "",
                                    fg=C["muted"])
        except tk.TclError:
            pass
        return not need

    def _bug_preview(self):
        if getattr(self, "bug_win", None) is None:
            return
        text = self.bug_report_text(self._bug_val("what"), self._bug_val("steps"), self._bug_val("expected"), "",
                                    self.bug_log.get(), self._bug_setup_wanted())
        self._bug_ready()                            # after the text: the log may have just finished reading
        self.bug_prev.config(state="normal")
        self.bug_prev.delete("1.0", "end")
        from .privacy import scrub_names
        self.bug_prev.insert("1.0", reportmsg.message("Bug", scrub_names(self._bug_val("title")), text))
        self.bug_prev.config(state="disabled")

    def _bug_log_waiting(self):
        v = getattr(self, "bug_log", None)
        return bool(v is not None and v.get() and getattr(self, "_bug_diag", None) is None)

    def _bug_setup_wanted(self):
        v = getattr(self, "bug_setup_on", None)
        return bool(v.get()) if v is not None else False

    def _bug_setup_read(self):
        """The screen setup, read once as the form opens - off the window thread, then the preview shows it."""
        from . import sysinfo
        root = self.root

        def done(t):
            self.bug_setup = t or ""
            self._bug_preview()
        self.run_bg(lambda: sysinfo.report_part(root), done)

    def bug_copy(self):
        """Owner, 14 Dec: the report goes to the clipboard and the bug-reports forum opens; the player posts it.
        Nothing is sent by the app. Returns the copied message, or None when the form isn't ready."""
        if not fieldmark.ok_in(getattr(self, "bug_win", None) or self.root):     # owner, 9 Dec: no links
            return None
        if not self._bug_ready():
            return None                              # a short title or text, or the log still being cleaned
        body = self.bug_report_text(self._bug_val("what"), self._bug_val("steps"), self._bug_val("expected"), "",
                                    self.bug_log.get(), self._bug_setup_wanted())
        from .privacy import scrub_names
        text = reportmsg.message("Bug", scrub_names(self._bug_val("title")), body)
        from .about_page import BUGS_INVITE
        return self._copy_and_open(text, BUGS_INVITE, self.bug_msg, BUG_COPIED, BUG_NOT_COPIED)

    def _copy_and_open(self, text, invite, msg, copied, not_copied):
        """One press: the message onto the clipboard, then the forum's invite in the browser."""
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
        except tk.TclError:
            buglog.caught()
            msg.config(text=not_copied, fg=C["red"])
            return None
        try:
            webbrowser.open(invite)
        except Exception:
            buglog.caught()
        msg.config(text=copied, fg=C["green"])
        return text

    # ================================================================ Suggest a Feature or Improvement
    IDEA_INTRO = "Post your idea in feature-or-improvement on our Discord."
    IDEA_COPIED = "✓ Copied. In Discord, open feature-or-improvement, click New Post and press Ctrl+V."
    IDEA_NOT_COPIED = "Couldn't copy your idea. Try again."
    IDEA_CREDIT = "If your idea ships, What's new and the README thank you by this name. Leave it empty for no credit."

    def idea_text(self, what, why, credit):
        """Exactly what is copied, shown in the form before you copy it."""
        from .privacy import scrub_names
        parts = [f"**The idea**\n{what.strip()}"]
        if why.strip():
            parts.append(f"**How it would help**\n{why.strip()}")
        if credit.strip():
            parts.append(f"**Credit me as** {credit.strip()[:40]}")
        parts.append(f"**App** {APP_VERSION} · {os_line()}")
        return scrub_names("\n\n".join(parts))

    def idea_copy_open(self):
        P1, P2 = C["panel"], C["panel2"]
        if getattr(self, "idea_win", None) is not None:
            try:
                self.idea_win.lift()
                return self.idea_win
            except tk.TclError:
                pass
        win = tk.Toplevel(self.root)
        win.withdraw()                                  # (built hidden, shown once: no flicker)
        over_app(win, self.dlg_parent())
        win.title("Suggest a Feature or Improvement")
        win.configure(bg=P1)
        win.transient(self.root)
        try:                                           # the preview needs room, never past the screen
            tall = max(520, min(720, win.winfo_screenheight() - 80))
        except tk.TclError:
            tall = 620
        win.geometry(f"640x{tall}")
        win.minsize(520, 520)
        self.idea_win = win
        win.protocol("WM_DELETE_WINDOW", self._idea_close)
        f = tk.Frame(win, bg=P1, padx=16, pady=12)
        f.pack(fill="both", expand=True)
        tk.Label(f, text="Suggest a Feature or Improvement", bg=P1, fg=C["accent"], font=("Segoe UI", 12, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(f, text=self.IDEA_INTRO, bg=P1, fg=C["muted"], font=("Segoe UI", 9), wraplength=600, justify="left",
                 anchor="w").pack(fill="x", pady=(2, 8))
        self.idea_vars = {}

        def field(key, label, h=0, note=""):
            tk.Label(f, text=label, bg=P1, fg=C["text"], anchor="w").pack(fill="x", pady=(4, 2))
            if h:
                t = fieldmark.nolinks(
                    tk.Text(f, height=h, bg=P2, fg=C["text"], insertbackground=C["text"], relief="flat",
                            highlightthickness=1, highlightbackground=C["line"], wrap="word", font=("Segoe UI", 9)))
                t.pack(fill="x")
                t.bind("<KeyRelease>", lambda e: self._idea_preview())
                t.bind("<Tab>", lambda e: (e.widget.tk_focusNext().focus_set(), "break")[1])
                t.bind("<Shift-Tab>", lambda e: (e.widget.tk_focusPrev().focus_set(), "break")[1])
                self.idea_vars[key] = t
            else:
                v = tk.StringVar()
                fieldmark.nolinks(ttk.Entry(f, textvariable=v)).pack(fill="x")
                v.trace_add("write", lambda *a: self._idea_preview())
                self.idea_vars[key] = v
            if note:
                tk.Label(f, text=note, bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                         wraplength=600).pack(fill="x")
        field("title", "Your idea, in a few words")
        field("what", "What would you like?", 3)
        field("why", "How would it help you? Optional", 2)
        field("credit", "A name to credit you by. Optional", note=self.IDEA_CREDIT)
        b = tk.Frame(f, bg=P1)                          # (the buttons first, at the bottom - never cut off)
        b.pack(side="bottom", fill="x", pady=(8, 0))
        self.idea_msg = tk.Label(f, text="", bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                                 wraplength=600)         # its own row above the buttons: the Copied steps fit
        self.idea_msg.pack(side="bottom", fill="x", pady=(8, 0))
        tk.Label(f, text=PREVIEW_LABEL, bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w").pack(fill="x",
                                                                                                  pady=(8, 0))
        self.idea_prev = fieldmark.shown(
            tk.Text(f, height=5, bg=C["bg"], fg=C["muted"], relief="flat", wrap="word",
                    font=("Consolas", 9), highlightthickness=1, highlightbackground=C["line"],
                    takefocus=0))
        self.idea_prev.pack(fill="both", expand=True)
        self.idea_send_btn = ttk.Button(b, text=COPY_BTN, style="Primary.TButton", command=self.idea_copy)
        self.idea_send_btn.pack(side="right")
        ttk.Button(b, text="Cancel", style="Quiet.TButton", command=self._idea_close).pack(side="right", padx=(0, 8))
        self._idea_preview()
        win.deiconify()
        return win

    def _idea_close(self):
        w, self.idea_win = getattr(self, "idea_win", None), None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass

    def _idea_val(self, key):
        v = self.idea_vars[key]
        return v.get("1.0", "end-1c") if isinstance(v, tk.Text) else v.get()

    def _idea_ready(self):
        """Send stays gray, and the line beside it says what's still needed, until the title and the idea are there."""
        need = []
        if len(self._idea_val("title").strip()) < 4:
            need.append("a title of 4+ letters")
        if len(self._idea_val("what").strip()) < 10:
            need.append("10+ letters on your idea")
        try:
            if str(self.idea_send_btn.cget("text")) == COPY_BTN:
                self.idea_send_btn.config(state="disabled" if need else "normal")
            if self.idea_msg.cget("fg") not in (C["orange"], C["green"]):
                self.idea_msg.config(text=("Still needed: " + " and ".join(need) + ".") if need else "", fg=C["muted"])
        except (tk.TclError, AttributeError):
            pass
        return not need

    def _idea_preview(self):
        if getattr(self, "idea_win", None) is None or getattr(self, "idea_prev", None) is None:
            return
        self._idea_ready()
        text = self.idea_text(self._idea_val("what"), self._idea_val("why"), self._idea_val("credit"))
        self.idea_prev.config(state="normal")
        self.idea_prev.delete("1.0", "end")
        from .privacy import scrub_names
        self.idea_prev.insert("1.0", reportmsg.message("Idea", scrub_names(self._idea_val("title")), text))
        self.idea_prev.config(state="disabled")

    def idea_copy(self):
        """Owner, 14 Dec: the idea goes to the clipboard and the feature-or-improvement forum opens; the player posts it.
        Returns the copied message, or None when the form isn't ready."""
        if not fieldmark.ok_in(getattr(self, "idea_win", None) or self.root):    # owner, 9 Dec: no links
            return None
        if not self._idea_ready():
            return None
        from .privacy import scrub_names
        body = self.idea_text(self._idea_val("what"), self._idea_val("why"), self._idea_val("credit"))
        text = reportmsg.message("Idea", scrub_names(self._idea_val("title")), body)
        from .about_page import IDEAS_INVITE
        return self._copy_and_open(text, IDEAS_INVITE, self.idea_msg, self.IDEA_COPIED, self.IDEA_NOT_COPIED)
