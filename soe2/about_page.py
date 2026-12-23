"""Settings > About (2.10.0).

About: version, what's new in this version, the GitHub page, the Discord (feedback and help), the license and credits.
(3.0.6: the quick start is gone - the first start's Setup is the guide; About has Run setup again.)"""
import tkinter as tk
import webbrowser
from tkinter import ttk

from . import buglog
from .core.notices import DISCORD_INVITE
from .config import APP_VERSION, pretty_version, save_json, SETTINGS
from .style import C, FONT_TITLE, Tooltip
from .updates import REPO
from .features_page import GAME_LOG_LINE

GITHUB_URL = f"https://github.com/{REPO}"
# Owner, 15 Dec: both report buttons open the permanent SoE2 invite; the copied text names the forum to post in.
DISCORD_URL = BUGS_INVITE = IDEAS_INVITE = DISCORD_INVITE
SECURITY_EMAIL = "stashofexile@gmail.com"
DISCORD = "#5865F2"
DISCORD_HOVER = "#4752c4"


def _keep_discord():
    """2.116.0 (P10: the Join the Discord button came out gray in some themes): Discord's own colors stay."""
    try:
        from . import themes as _th
        _th.KEEP.update({DISCORD.lower(), DISCORD_HOVER})
    except Exception:
        buglog.caught()


_keep_discord()

def open_link(url):
    try:
        webbrowser.open(url)
    except Exception:
        buglog.caught()


# 2.98.3: who we thank, and their GitHub pages (CREDITS.md says the same)
CREDITS = (
    ("Claude by Anthropic", "Turned my ADHD spaghetti thoughts into a tangible, working program.",
     "https://www.anthropic.com/claude"),                                          # 3.3.0 owner's ask
    ("Aeske", "Created the custom sound used in the app. ♥", "https://soundcloud.com/aeskemeanything",
     "Check out their SoundCloud!"),                                                # 3.3.0 owner: first, the owner's words
    ("RePoE (repoe-fork)", "the game data behind the mod lists, Regex, Game Search and tiers - exported from Path of "
                           "Exile 2's own files.", "https://github.com/repoe-fork/repoe-fork"),
    ("poe.ninja (rasmuskl)", "the economy data: Exchange Rates, the rates window on the Overlay, Remnant prices and "
                             "currency values.", "https://github.com/rasmuskl"),
    ("Krakenbul and the Prohibited Library Discord", "Path of Exile 2 weighting data: each mod's chance in Make an "
                                                     "Item, and the crafting sheets from the Discord's members.",
     "https://discord.gg/FyH8MEvSPz"),
    ("hypr-exiled (gfsd3v)", "the idea for the Trade Whisper Watcher - ours is built from scratch, none of its code "
                             "is used.", "https://github.com/gfsd3v/hypr-exiled"),
    ("Loot Sense", "the idea for Settings backup: a copy each day, the last 7 kept. None of its code is used.", ""),
    ("Linux testers", "reports that brought KDE Plasma support, the build's own venv and the scaled screen picture "
                      "to the Linux build.", ""),
    ("gruvbox by Pavel Pertsev (morhetz)", "the colors of the Gruvbox Dark and Gruvbox Light themes (MIT)",
     "https://github.com/morhetz/gruvbox"),
    ("Catppuccin by the Catppuccin team", "the colors of the Catppuccin Mocha theme (MIT)",
     "https://github.com/catppuccin/catppuccin"),
    ("Dracula by Zeno Rocha and the Dracula Theme team", "the colors of the Dracula theme (MIT)",
     "https://github.com/dracula/dracula-theme"),
    ("Tokyo Night by Enkia", "the colors of the Tokyo Night theme (MIT)",
     "https://github.com/enkia/tokyo-night-vscode-theme"),
    ("Everforest by sainnhe", "the colors of the Everforest Dark theme (MIT)",
     "https://github.com/sainnhe/everforest"),
    ("Kanagawa by Tommaso Laurenzi (rebelot)", "the colors of the Kanagawa theme (MIT)",
     "https://github.com/rebelot/kanagawa.nvim"),
    ("NeverSink and Ryonnen", "the game's hidden setting that applies your item filter to the Ritual window "
                                       "(Filter in the Ritual window).", "https://www.youtube.com/watch?v=6hiQtcQhB3k"),
    ("Path of Building PoE2 (PathOfBuildingCommunity)", "the anoint recipes.", "https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2"),
    ("poe2db (poe2db.tw)", "game data in atlasmasters.json, bossdata.json and unique_map_tips.json, CC BY-NC-SA 3.0.", "https://poe2db.tw"),
    ("poe2leveling.com by William Jouot", "the Campaign Helper's route order for Acts 1 to 6. Every line is our own.",
     "https://poe2leveling.com"),
    ("Exile Companion", "a check on the Campaign Helper's route and rewards.",
     "https://www.exilecompanion.com/poe2-campaign-guide"),
    ("GGG Tracker by ccbrown", "Patch notes also come from GGG Tracker by ccbrown, MIT license.",
     "https://github.com/ccbrown/gggtracker"),                                     # owner's OK, 21 Dec 2026
    ("Cinzel (Natanael Gama)", "a font of the ornate overlay styles. SIL Open Font License.",
     "https://github.com/NDISCOVER/Cinzel"),
    ("EB Garamond (Georg Duffner, Octavio Pardo)", "a font of the ornate overlay styles. SIL Open Font License.",
     "https://github.com/octaviopardo/EBGaramond12"),
    ("Cormorant (Christian Thalmann)", "the fonts of the Gloom overlay style. SIL Open Font License.",
     "https://github.com/CatharsisFonts/Cormorant"),
    ("Marcellus SC (Brian J. Bonislawsky, Astigmatic)", "the font of the Warbanner overlay style. SIL Open Font "
                                                        "License.", "https://github.com/google/fonts/tree/main/ofl/marcellussc"),
    ("Marcellus (Brian J. Bonislawsky, Astigmatic)", "the Psionic overlay style's text. SIL Open Font License.",
     "https://github.com/google/fonts/tree/main/ofl/marcellus"),
    ("Metamorphous (Sorkin Type)", "the font of the Hellfire overlay style. SIL Open Font License.",
     "https://github.com/google/fonts/tree/main/ofl/metamorphous"),
    ("IM FELL English SC (Igino Marini)", "the font of the Guildhall overlay style. SIL Open Font License.",
     "https://github.com/google/fonts/tree/main/ofl/imfellenglishsc"),
)


# 3.3.0 owner: the credits in groups that open and close. A name not listed here goes under Ideas.
CREDIT_GROUPS = (
    ("Made with", ("Claude by Anthropic",)),
    ("Sound", ("Aeske",)),
    ("Data sources", ("RePoE (repoe-fork)", "poe.ninja (rasmuskl)",
                      "Krakenbul and the Prohibited Library Discord", "Path of Building PoE2 (PathOfBuildingCommunity)",
                      "poe2db (poe2db.tw)", "poe2leveling.com by William Jouot", "Exile Companion",
                      "GGG Tracker by ccbrown")),
    ("Ideas", ()),
    ("Themes", ("gruvbox by Pavel Pertsev (morhetz)", "Catppuccin by the Catppuccin team",
                "Dracula by Zeno Rocha and the Dracula Theme team",
                "Tokyo Night by Enkia", "Everforest by sainnhe",
                "Kanagawa by Tommaso Laurenzi (rebelot)")),
    ("Fonts", ("Cinzel (Natanael Gama)", "EB Garamond (Georg Duffner, Octavio Pardo)",
               "Cormorant (Christian Thalmann)", "Marcellus SC (Brian J. Bonislawsky, Astigmatic)",
               "Marcellus (Brian J. Bonislawsky, Astigmatic)", "Metamorphous (Sorkin Type)",
               "IM FELL English SC (Igino Marini)")),
)
OPEN_GROUPS = ("Made with", "Sound")


def credit_groups(credits):
    """[(group, [credit rows])] in CREDIT_GROUPS order; any credit not named in a group goes under Ideas."""
    named = {n for _g, names in CREDIT_GROUPS for n in names}
    out = []
    for g, names in CREDIT_GROUPS:
        rows = [c for c in credits if c[0] in names] if names else [c for c in credits if c[0] not in named]
        if rows:
            out.append((g, rows))
    return out


class AboutPage:
    """Mixed into App."""

    # ================================================================ Settings > About
    def build_about(self, wrap):
        from .whatsnew import notes_between, plain_lines
        P1, P2 = C["panel"], C["panel2"]
        head = tk.Frame(wrap, bg=C["panel2"], padx=16, pady=16, highlightthickness=1, highlightbackground=C["line"])
        head.pack(fill="x", pady=(0, 8))
        tk.Label(head, text="StashOfExile2", bg=C["panel2"], fg=C["text"], font=(FONT_TITLE, 18, "bold"),
                 anchor="w").pack(fill="x")
        from .config import TAGLINE
        tk.Label(head, text=TAGLINE, bg=C["panel2"], fg=C["accent"], font=(FONT_TITLE, 12, "italic"),
                 anchor="w").pack(fill="x")                                               # 2.73.2
        tk.Label(head, text=f"Version {pretty_version()}  ·  a toolkit for Path of Exile 2  ·  free and open source "
                            "(AGPL-3.0)", bg=C["panel2"], fg=C["muted"], anchor="w").pack(fill="x")
        try:                                                     # 2.133.0 (feedback: show an active user count)
            from .communitymods import installs
            got = installs()
        except Exception:
            got = None
        if got:
            row = tk.Frame(head, bg=C["panel2"])
            row.pack(fill="x")
            act = f"  ·  {got[1]} active this week" if got[1] is not None else ""
            tk.Label(row, text=f"Community: {got[0]} installs share data{act}", bg=C["panel2"], fg=C["muted"],
                     anchor="w").pack(side="left")
            ci = tk.Label(row, text="ⓘ", bg=C["panel2"], fg=C["muted"], cursor="question_arrow")
            ci.pack(side="left", padx=(4, 0))
            Tooltip(ci, "Installs with Community data sharing on that sent data in the last 7 days.")
        btns = tk.Frame(head, bg=C["panel2"])
        btns.pack(fill="x", pady=(8, 0))
        self.about_discord = tk.Label(btns, text="  💬  Join the Discord  ", bg=DISCORD, fg="#ffffff", cursor="hand2",
                                      font=("Segoe UI", 12, "bold"), padx=8, pady=8)
        self.about_discord.pack(side="left")
        self.about_discord.bind("<Button-1>", lambda e: open_link(DISCORD_URL))
        self.about_discord.bind("<Enter>", lambda e: self.about_discord.config(bg=DISCORD_HOVER))
        self.about_discord.bind("<Leave>", lambda e: self.about_discord.config(bg=DISCORD))
        ttk.Button(btns, text="GitHub page", command=lambda: open_link(GITHUB_URL), style="Quiet.TButton").pack(side="left", padx=(8, 0))
        rs = ttk.Button(btns, text="Run setup again", command=self.features_picker)   # 3.0.6 (owner: the first-start
        rs.pack(side="left", padx=(8, 0))                                               # setup, not a quick start)
        Tooltip(rs, "Setup: your features, the Overlay and its helpers - one question a screen.")
        try:                                                     # A116: below the oldest supported version
            from .ui import noticebox
            upd = noticebox.about_update(self, wrap, P2, C["text"])
            if upd is not None:
                upd.pack(fill="x", pady=(0, 8))
        except Exception:
            buglog.caught()
        tk.Label(wrap, text="Report bugs and ideas on our Discord. Code, releases and the roadmap are on GitHub.", bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w",
                 justify="left", wraplength=620).pack(fill="x", pady=(0, 8))

        box = tk.Frame(wrap, bg=P2, padx=16, pady=8, highlightthickness=1, highlightbackground=C["line"])
        box.pack(fill="x", pady=(0, 8))
        tk.Label(box, text=f"What's new in {pretty_version()}", bg=P2, fg=C["accent"], font=("Segoe UI", 12, "bold"),
                 anchor="w").pack(fill="x")
        entry = dict(notes_between(None, APP_VERSION)).get(APP_VERSION)
        groups = entry.get("lead") if isinstance(entry, dict) and entry.get("lead") else \
            [("•", "Notes", [("•", x) for x in plain_lines(entry or ["Nothing listed."])])]
        # r74 owner: New, Improved, Fixes, Removed - each a colored heading that opens and closes
        col_of = {"New": C["green"], "Improved": C["blue"], "Changed": C["orange"], "Fixes": C["accent"],
                  "Removed": C["red"]}
        for mark, head, lines in groups:
            gbox = tk.Frame(box, bg=P2)
            gbox.pack(fill="x", pady=(8, 0))
            body = tk.Frame(gbox, bg=P2)
            hd = tk.Label(gbox, text="", bg=P2, fg=col_of.get(head, C["text"]), anchor="w",
                          font=("Segoe UI", 10, "bold"), cursor="hand2")
            hd.pack(fill="x")

            def flip(_e=None, b=body, h=hd, g=head, mk=mark, n=len(lines), st={"open": head == "New"}):
                if _e is not None:
                    st["open"] = not st["open"]
                h.configure(text=f"{'▾' if st['open'] else '▸'} {mk} {g} · {n}")
                if st["open"]:
                    b.pack(fill="x", padx=(16, 0))
                else:
                    b.pack_forget()
            hd.bind("<Button-1>", flip)
            flip()
            for _i, line in lines:
                tk.Label(body, text="•  " + line, bg=P2, fg=C["text"], anchor="w", justify="left", wraplength=600,
                         font=("Segoe UI", 9)).pack(fill="x", pady=(4, 0))
        # (3.0.6: the "Every version's notes" line showed only this version's - removed)

        box = tk.Frame(wrap, bg=P2, padx=16, pady=8, highlightthickness=1, highlightbackground=C["line"])
        box.pack(fill="x", pady=(0, 8))
        tk.Label(box, text="About this app", bg=P2, fg=C["accent"], font=("Segoe UI", 12, "bold"),
                 anchor="w").pack(fill="x")
        for line in (
                "AI-built: Claude writes all the code. I'm not a programmer; I'm an ideas person.",
                "The ideas are mine, my friends', and some come from other projects.",
                "It began as a way to price-check tablets in bulk, and it kept growing.",
                "It's free and open source. Most features, and all optional data sharing, can be turned on or off.",
                "Anyone may use it, change it and share it under the AGPL-3.0 license - and anything made from it "
                "stays open source too.",
                "It reads the game's log file (Client.txt), and your clipboard or screen only once per key press - "
                "a copy key in the game, or your Read Key: Ctrl+Shift+R, or a key you pick that the game doesn't use. "
                "Never on a timer or a click; each read shows for a second. It respects the trade site's limits. "
                "One key press = one action.",
                "The app never touches the game's memory or network traffic, and never changes game files. "
                "It only reads the game's log, Client.txt.",
                GAME_LOG_LINE,
                "Prices come from the official trade site and poe.ninja.",
                "This product isn't affiliated with or endorsed by Grinding Gear Games in any way."):
            tk.Label(box, text=line, bg=P2, fg=C["text"], anchor="w", justify="left", wraplength=600,
                     font=("Segoe UI", 9)).pack(fill="x", pady=(4, 0))
        more = tk.Label(box, text="More about this project ›", bg=P2, fg=C["blue"], anchor="w", cursor="hand2",
                        font=("Segoe UI", 9, "bold"), takefocus=1,
                        highlightthickness=1, highlightbackground=P2, highlightcolor=C["blue"])
        more.pack(anchor="w", pady=(4, 0))
        for ev in ("<Button-1>", "<Return>", "<space>"):        # (a keyboard user opens it too)
            more.bind(ev, lambda e: open_link("https://github.com/StashOfExile/StashOfExile2#about-this-project"))
        # 2.98.3 (feedback): credit where it's due - each with a link to its developers' GitHub page
        box = tk.Frame(wrap, bg=P2, padx=16, pady=8, highlightthickness=1, highlightbackground=C["line"])
        box.pack(fill="x", pady=(0, 8))
        tk.Label(box, text="Credits - thank you!", bg=P2, fg=C["accent"], font=("Segoe UI", 12, "bold"),
                 anchor="w").pack(fill="x")
        from .remnant import CREDIT_NAME, CREDIT_URL
        allc = CREDITS + ((CREDIT_NAME, "the idea for the Expedition Remnant Price Checker. None of its code is used "
                                        "(it isn't open source).", CREDIT_URL),)
        for group, rows in credit_groups(allc):          # 3.3.0 owner: groups that open and close
            gbox = tk.Frame(box, bg=P2)
            gbox.pack(fill="x", pady=(8, 0))
            body = tk.Frame(gbox, bg=P2)
            hd = tk.Label(gbox, text="", bg=P2, fg=C["text"], anchor="w", font=("Segoe UI", 10, "bold"),
                          cursor="hand2")
            hd.pack(fill="x")

            def flip(_e=None, b=body, h=hd, g=group, n=len(rows), st={"open": group in OPEN_GROUPS}):
                if _e is not None:
                    st["open"] = not st["open"]
                h.configure(text=f"{'▾' if st['open'] else '▸'} {g} · {n}")
                if st["open"]:
                    b.pack(fill="x", padx=(16, 0))
                else:
                    b.pack_forget()
            hd.bind("<Button-1>", flip)
            flip()
            for name, what, url, *extra in rows:
                row = tk.Frame(body, bg=P2)
                row.pack(fill="x", pady=(8, 0))
                ln = tk.Label(row, text=name + (" ›" if url else "") + (f" {extra[0]}" if extra else ""), bg=P2,
                              fg=C["blue"] if url else C["text"], anchor="w", font=("Segoe UI", 9, "bold"),
                              cursor="hand2" if url else "")
                ln.pack(anchor="w")
                if url:                              # (3.3.0: a credit with no page of its own is plain words)
                    ln.bind("<Button-1>", lambda e, u=url: open_link(u))
                tk.Label(row, text=what, bg=P2, fg=C["text"], anchor="w", justify="left", wraplength=600,
                         font=("Segoe UI", 9)).pack(fill="x")
