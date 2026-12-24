"""The main window: Price checks page (was Items), Mod book (with the mod rules inside), side panel, hotkeys, updates.

Part of StashOfExile2. Split out of the single-file app in 1.37 (see the launcher's VERSION HISTORY)."""

from .pricefmt import sig
from .core import leagues as LG
from . import pricefmt as _pf
import collections
import csv
import json
import math
import os
import queue
import random
import re
import sys
import threading
import time
import types
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import filedialog
from tkinter import messagebox
from tkinter import ttk
from . import buglog
from . import ratewatch
from .settings_page import SettingsPage      # 2.117.0: split out of this file
from .config import (
    DATA_UPDATED, APP_DIR, APP_TITLE, APP_VERSION, pretty_version, DATA_DIR, load_json, MIGRATED, MODBOOK, MODBOOK_NOTE, P,
    save_json, save_modbook, SETTINGS, RESOURCE_DIR,
)
from . import clipread
from . import packcheck
from .util import _amt, _num, mmss
from .inplace import set_cfg, tv_sync
from .net import _STATUS_HOOK, fmt_stamp, LIMITER, per_text, rate_blocked_text
from .updates import clean_env, cleanup_update, download_asset, FROZEN, has_checksum, latest_release, NO_CHECKSUM, \
    pick_asset, REPO, is_newer
from .rates import RATES
from .mods import (
    auto_impact, COMMUNITY, COMMUNITY_ACTIVE, COMMUNITY_DISAGREE, default_impact, impact_key,
    IMPACTS, JEWEL_KINDS, JEWELS, learned_info, mod_cat, norm, parse_item, pretty, rebuild_community,
    RULES, SHARE_MAX_HIGH, SIDTEXT, TAB_KINDS, TABS, TEXT2SID, vfilter, rule_key, SCOPED_CATS,
    scoped, tier_key, TIER_ORDER, TIERS, SHOWN_TIERS, TIER_F, F_TIP,
)
from .mods import DUPS, find_stat, current_key
from .mods import strip_markup as _strip_markup
from .trade import ago, mod_impact, CURRENCY_CHOICES, STATUS_CHOICES
from .market import MARKET
from .pricefmt import fmt_div, fmt_price, parse_price
from .wealth import WEALTH, parse_stack, WPRICES
from .engine import Engine
from . import gear, waystone
from .toasts import Toasts
from .style import C, MOD_COL, FONT_TITLE, hotkey_blocked, MONO, Plate, SegBook, SegBar, setup_style, Toast, TagTip, Tooltip, flowify, trade_icon, bind_own_configure
from .chrome import BarNote, SectionBar, Viewport, section as chrome_section
from .ui.dropdown import dropdown
from .ui import itempaste as _itempaste     # r188 owner: a copied item into The Forge
from .ui.sortable import sortable
from .winsys import ICON_B64, KeyWatch, Tray
from .wealth_page import WealthPage
from .listkeys import ListKeys
from .alerts_page import AlertsPage
from .about_page import AboutPage
from .bulk_tabs import BulkTabsPage
from .bulk_page import BulkPage, conf_words
from .searchopts_page import SearchOptsPage
from .valuelog import VALUE_LOG
from .exchange_page import ExchangePage
from .library_page import LibraryPage
from .regex_page import RegexPage
from .calc import CalcOverlay
from .helpers.stopwatch_ov import StopwatchOverlay
from .helpers.session_ask_ov import SessionAsk
from .helpers.ovgate_ov import OverlayGate
from .music_page import MusicPage
from .ovparts import OverlayParts
from .campaign_ui import CampaignUI
from .insights_page import InsightsPage
from .moneymakers_page import MoneyMakersPage
from .maplib_page import MapLibraryPage
from .ovhelp import OverlayHelp
from .plan_page import FocusPokes, GamePlanPage
from .stashscan_page import StashScanPage      # 2.102.0: Wealth › Scan stash (beta)
from .remnant_page import RemnantPage         # 2.37.0: Expedition Remnant Price Checker
from .favours_page import FavoursPage       # 2.128.0: Favours prices (the Ritual helper)
from .features_page import FeaturesPage     # 2.131.0: Setup and Settings › General › Features
from .topup_page import TopUpPage           # 2.131.0: Top Up Reminders
from .mapprofit_page import MapProfitPage   # 2.132.0: Map profit
from .temple_page import TemplePage         # 2.132.1: Temple Helper
from .sekhemas_page import SekhemasPage     # Trial of the Sekhemas (BETA)
from .mapboss_page import MapBossPage       # 3.3.0 Map Boss (BETA)
from .share_page import SharePage           # 2.132.6: shared Regex / trade favorites
from .hover_page import HoverPage           # 2.132.3: one look round the mouse (Vaal Lens)
from .ledger_page import LedgerPage           # 2.45.0: Money Makers > Strat Tracker
from .feedback_page import FeedbackPage       # 2.48.0: the update badge and Report a bug (taskbar)
from .feed_page import FeedPage               # 2.51.0: Mod book › Manual feed
from .merged_page import MergedOverlay        # 2.55.0: one overlay window for timer, Mechanic Helper and Notes
from .ovlight import LightOverlay             # 2.101.0: the light looks (Hairline, Slate, Micro)
from .ovframed import FramedOverlay
from .ovsplit import SplitOverlay             # the Split layout: two halves by the orbs, in every style
from .utilities_page import UtilitiesPage
from .look_page import LookPage
from .readmark import ReadMarkPage          # GGG policy: the read mark - each screen / clipboard read shows
from .tracker_page import TrackerPage
from .search_page import SearchPage
from .pricecheck_page import PriceCheckPage    # 2.80.0: Price Checks (one item, the trade site's listings)
from .pcpop import PricePopup                  # 2.113.0: the price check in a card over the game
from .ovrates import OverlayRates              # 2.91.0: exchange rates over the game
from .ovquick import OverlayQuick              # P4 (2.108.0): right-click the cog - Quick settings
from .community_page import CommunityPage      # 2.94.0: Settings › Privacy & community
from .ratemods_page import RateModsPage
from .wellsouls_page import WellSoulsPage      # 2.81.0: Desecration Helper (tiers at The Well of Souls)
from .rumours_page import RumoursPage          # 2.83.0: Island Rumors; where the Remnant watcher looks
from .favorites_page import FavoritesPage      # 2.84.0: Price Checks ↳ Favorites
from .boardmod_page import BoardModPage        # 2.85.0: your community name, Suggest an edit, History, reviewers
from .gearbook_page import GearBookPage, rate_btns_state  # 2.99.0: Mod book › Gear rules, Unique rules, Learned per tab
from .leaderboard_page import LeaderboardPage  # 2.86.0: Overlay ↳ Leaderboards
from .calendar_page import CalendarPage        # 3.3.0 owner: Dashboard ↳ Calendar
from .datareports_page import DataReportsPage  # 3.3.0 owner: Report a Problem on Codex pages
from . import gamedata
from . import modules
from .shell import Shell


from .config import PAGE_CHECKS       # 1.40: was "Items"
from .listkit import _menu as menu_theme   # 3.3.0 owner: one menu look across the app
from .ui import fieldmark


CARD_BOX = 46                 # 2.78.3: a Min / Max / item level box on the item card (px)
REQ_NAMES = {"lvl": "Level", "str": "Str", "dex": "Dex", "int": "Int"}
REQ_COLORS = {"str": "#e0574a", "dex": "#7fd17f", "int": "#6fa8ff"}       # 3.3.0 owner: as the game draws them         # 2.79.0
MISC_ROWS = (("corrupted", "Corrupted"), ("twice_corrupted", "Twice Corrupted"), ("fractured", "Fractured"),
             ("desecrated", "Desecrated"), ("sanctified", "Sanctified"), ("mirrored", "Mirrored"),
             ("unrevealed", "Unrevealed"), ("crafted", "Crafted"), ("cultivated", "Cultivated Vaal Unique"),
             ("unidentified", "Unidentified"), ("foreseeing", "Foreseeing"))
# what "Yes" keeps, for each Miscellaneous filter's tip (the trade site's own names)
MISC_WHAT = {"corrupted": "corrupted listings", "twice_corrupted": "twice corrupted listings",
             "fractured": "listings with a fractured mod, which can't be changed",
             "desecrated": "listings with a desecrated mod", "sanctified": "sanctified listings",
             "mirrored": "mirrored listings, which can't be changed",
             "unrevealed": "listings with an unrevealed desecrated mod", "crafted": "listings with a crafted mod",
             "cultivated": "Cultivated Vaal Uniques: a unique with a Cultivation mod",
             "unidentified": "unidentified listings"}
# owner decision C: the trade site's other numbers a copied item can have - Trade filters, off until ticked
EXTRA_NUMS = (("aps", "Attacks per second", "equipment_filters", "aps"),
              ("crit", "Critical chance", "equipment_filters", "crit"),
              ("dps", "Damage per second", "equipment_filters", "dps"),
              ("reload", "Reload time", "equipment_filters", "reload_time"),
              ("block", "Block", "equipment_filters", "block"),
              ("spirit", "Spirit", "equipment_filters", "spirit"),
              ("ward", "Runic ward", "equipment_filters", "ward"),
              ("stack", "Stack size", "misc_filters", "stack_size"))
FLOAT_OPTS = ("aps", "crit", "reload")       # numbers with decimals (Min / Max)


def misc_tip(key, label):
    """One line: what a Miscellaneous filter's Yes / No / Any keep."""
    if key == "foreseeing":
        return "Foreseeing: the trade site's own Yes / No filter."
    return f"{label} - Yes: only {MISC_WHAT[key]}. No: none of those. Any: either."


def plain_notes(md):
    """2.112.3: the release notes as plain lines for the update question - GitHub's markdown (## headings, **bold**,
    the download / not-affiliated footer) showed as raw symbols in the Windows dialog."""
    out, skip = [], False
    for line in md.replace("\r", "").split("\n"):
        t = line.strip()
        # 2.134.1 (feedback: drop that from the update available screen): the release page's
        # "Check your download" block (SHA-256s, VirusTotal link) is for the GitHub page - the app checks the
        # checksum itself, and a link in this dialog can't be clicked
        if t.startswith(">"):
            continue        # the release page's "Coming from 2.x?" box: this app already updates by itself
        if t.startswith("**Check your download"):
            skip = "head"
            continue
        if skip and t.startswith(("- ", "* ")):
            skip = "items"
            continue
        if skip == "head" and not t:
            continue
        skip = False
        if not t or t.startswith(("**Download:**", "This product isn't affiliated")):
            continue
        if t.startswith("#"):
            t = t.lstrip("#").strip()
            if t.lower().startswith("what's new in"):
                continue                                  # (the dialog already says which version)
            t = t + ":"
        t = re.sub(r"\*\*(.+?)\*\*", r"\1", t).replace("`", "")
        t = "• " + t[2:] if t.startswith(("- ", "* ")) else t
        out.append(t)
    return "\n".join(out).strip()




def _wp_struct():
    import ctypes
    from ctypes import wintypes

    class WINDOWPLACEMENT(ctypes.Structure):
        _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT), ("showCmd", wintypes.UINT),
                    ("ptMinPosition", wintypes.POINT), ("ptMaxPosition", wintypes.POINT),
                    ("rcNormalPosition", wintypes.RECT)]
    return WINDOWPLACEMENT


def get_placement(hwnd):
    """2.123.6: Windows' own record of a window's normal place -> [left, top, right, bottom] or None."""
    try:
        import ctypes
        W = _wp_struct()
        wp = W()
        wp.length = ctypes.sizeof(W)
        if ctypes.windll.user32.GetWindowPlacement(hwnd, ctypes.byref(wp)):
            r = wp.rcNormalPosition
            if r.right - r.left > 200 and r.bottom - r.top > 200:
                return [r.left, r.top, r.right, r.bottom]
    except Exception:
        buglog.caught()
    return None


def one_monitor(rect, area):
    """A79, Montgo, 15 Dec: the app came back from the tray stretched across both monitors. A saved place (left, top,
    right, bottom) bigger than its monitor's area is brought down to that monitor; any other place stays as it was.
    A window's unseen edge, up to 8 px a side, doesn't count."""
    left, top, right, bottom = (int(v) for v in rect)
    al, at, ar, ab = area
    w, h = right - left, bottom - top
    if w > ar - al + 16:
        left, w = al, ar - al
    if h > ab - at + 16:
        top, h = at, ab - at
    return left, top, left + w, top + h


def _on_one_monitor(rect):
    """one_monitor() for a place Windows kept, on the monitor that holds its title bar's left part."""
    try:
        from .gamemon import ui_dpi
        from .style import _monitor_rect_win
        left, top, right, _b = (int(v) for v in rect)
        with ui_dpi():
            area = _monitor_rect_win(left + min((right - left) // 2, 200), top + 10)
        got = one_monitor(rect, area)
        if got != tuple(int(v) for v in rect):
            buglog.debug("window place", f"bigger than its monitor: {tuple(rect)} -> {got}")
        return got
    except Exception:
        buglog.caught()
        return rect


def set_placement(hwnd, rect, zoomed, show=None):
    """Put a window back where get_placement saw it, maximized or not. Windows moves it onto a screen if that
    monitor is gone. show: another showCmd (the Drawer: 4 = SW_SHOWNOACTIVATE, 7 = SW_SHOWMINNOACTIVE, 0 = SW_HIDE)."""
    import ctypes
    W = _wp_struct()
    wp = W()
    wp.length = ctypes.sizeof(W)
    ctypes.windll.user32.GetWindowPlacement(hwnd, ctypes.byref(wp))
    wp.rcNormalPosition.left, wp.rcNormalPosition.top, wp.rcNormalPosition.right, wp.rcNormalPosition.bottom = \
        [int(v) for v in _on_one_monitor(rect)]
    wp.showCmd = (3 if zoomed else 1) if show is None else int(show)    # SW_SHOWMAXIMIZED / SW_SHOWNORMAL
    wp.flags = 0
    return bool(ctypes.windll.user32.SetWindowPlacement(hwnd, ctypes.byref(wp)))


def frame_move(win, x, y):
    """r123: on Windows, a window's frame top-left to x, y with SetWindowPos; size and order stay. Elsewhere
    nothing: Tk's own geometry is enough there."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = int(win.wm_frame(), 16)
        flags = 0x0001 | 0x0004 | 0x0010                        # SWP_NOSIZE, SWP_NOZORDER, SWP_NOACTIVATE
        ctypes.windll.user32.SetWindowPos(hwnd, None, int(x), int(y), 0, 0, flags)
    except Exception:
        buglog.caught()


def on_a_monitor(x, y):
    """2.123.6: is the point on one of the monitors? True / False on Windows; None elsewhere (can't tell). (The old
    test used the box around all monitors, which can't tell a gap between two monitors from a screen.)"""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.MonitorFromPoint.restype = ctypes.c_void_p
        u.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        return bool(u.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 0))       # MONITOR_DEFAULTTONULL
    except Exception:
        buglog.caught()
        return None


from .ova8 import OverlayA8
from .drawer_page import DrawerHost          # drawer build: the Drawer (drawer.py, drawer_page.py)


# drawer build: the item card in the Drawer's look (mockups.html) - the card's own surface, the mod's kind said in a
# word. A canvas is in it when cv._look is set. Round 18 (feedback: the colors looked dulled to grayscale): the
# theme's own colors as in the Full window - accent ticks, the mods' colors, the rarity color.
def _cl(cv):
    return getattr(cv, "_look", "") == "drawer"


def _card_bg(cv):
    return C["panel2"] if _cl(cv) else C["odd"]


def _tick_fill(cv, on):
    return C["accent"] if on else _card_bg(cv)


def _tick_ink(cv):
    return "#120a04"


def _dim_mod(colr, cv):
    """An unticked mod's color: its own, dimmed toward the card (not gray). Round 18: a light theme (Frost Pane,
    Gruvbox Light) dims toward its muted text instead - halfway to white was too faint to read."""
    from . import themes as _th
    t = _th.ST.theme
    if t is not None and getattr(t, "light", False):
        return _th.mix(colr, C["muted"], .55)
    return _th.mix(colr, _card_bg(cv), .5)


def combo_fit(cb, names):
    """-> (width, height) in px that show any of names in full in the closed box cb, at any Tk scaling and font.
    The box's own requested size gives its frame, padding and arrow as the theme draws them (on Windows they grow
    with the screen's scale, not with the font): its width asks for cb["width"] average digits plus that frame."""
    import tkinter.font as tkfont
    try:
        f = tkfont.Font(root=cb, font=cb.cget("font") or "TkTextFont")
    except tk.TclError:
        f = tkfont.Font(root=cb, font="TkTextFont")
    zero = max(1, f.measure("0"))
    try:
        frame = max(0, cb.winfo_reqwidth() - int(cb.cget("width")) * zero)
        req_h = cb.winfo_reqheight()
    except (tk.TclError, ValueError):
        frame, req_h = 4 * zero, 0
    return (max(f.measure(n) for n in names) + frame + zero,         # (a digit spare: the text's own inset)
            max(req_h, f.metrics("linespace") + 8))


def _box_line(cv, enabled):
    return C["muted"] if enabled else C["line"]


# Owner (Price Checks' card fits the window): the item card is drawn at one scale (cv._k, soe2/cardscale.py) - its
# fonts, rows, boxes and gaps all follow it. Favorites and every other card: 1.
def _k(cv):
    return getattr(cv, "_k", 1.0) or 1.0


def _s(cv, n):
    """n px at the card's scale."""
    return int(round(n * _k(cv)))


def _f(cv, size, *style):
    """The card's font: Segoe UI at its scale (7 pt at least)."""
    from .cardscale import font_size
    return ("Segoe UI", font_size(size, _k(cv))) + style


def _tick(cv, x, y):
    """The tick inside a box at (x, y) (14 px at scale 1)."""
    return [x + _s(cv, 3), y + _s(cv, 7), x + _s(cv, 6), y + _s(cv, 10), x + _s(cv, 11), y + _s(cv, 4)]


def _vbox_x(cv, w, i):
    """Where the Min (i 0) / Max (i 1) box starts on a card row w px wide."""
    return w - _s(cv, _star_room(cv)) - _s(cv, CARD_BOX) * (2 - i) - (_s(cv, 4) if i == 0 else 0)


def card_has_star(rec):
    """3.3.0 owner: no ★ Must match beside a mod on Price Checks and Favorites - every ticked mod must match there
    already. Bulk Pricing keeps it: its search drops unstarred mods first."""
    return (rec or {}).get("src") not in ("pc", "fav")


def _star_room(cv):
    """The room at a card row's right edge: the ★ column, or a small margin where no star is drawn."""
    return 30 if getattr(cv, "_card_star", True) else 10


from .names import CARD_SECTIONS                 # noqa: E402  (the item card's section names)


# 3.4.0 owner: Settings › General › Window - one tray setting, applied immediately (on_x reads it on each X)
X_SWITCH = ("close", "tray")   # 3.4.0 owner: Close to system tray - x_action for OFF, then for ON


KIND_WORD = {"Implicit": "Implicit", "Enchant": "Enchant", "Rune": "Augment"}


def whatsnew_rect(root, want_h=None):
    """(w, h, x, y) of the What's new card: centered on the app window (owner, r112: it sat right of the middle -
    it was centered on the page area beside the sidebar). Not shown yet: the middle of its monitor."""
    try:
        root.update_idletasks()
        rw, rh = root.winfo_width(), root.winfo_height()
        mapped = root.winfo_ismapped() and rw > 300 and rh > 300
    except tk.TclError:
        mapped, rw, rh = False, 0, 0
    if mapped:
        ww, hh = min(660, rw - 20), min(want_h or 600, rh - 20)
        return ww, hh, root.winfo_rootx() + (rw - ww) // 2, root.winfo_rooty() + (rh - hh) // 2
    from . import gamemon                                # 3.4.1 owner: the middle of the game's monitor
    ww, hh = 660, want_h or 600
    x, y = gamemon.center(root, ww, hh)
    return ww, hh, x, y


NEW_LEAGUE = "New league: {league}. Switch?"
UPDATE_LATER = "Can't check for updates right now. Try again later."



# A99, Worm, 20 Dec 2026: what a price check says when the trade site sends a web page instead of results.
TRADE_NO_ANSWER = "The trade site didn't answer the search. Try again in a minute."

class App(CalendarPage, DataReportsPage, BulkPage, SettingsPage, GearBookPage, PriceCheckPage, PricePopup, FavoritesPage, BoardModPage, LeaderboardPage, WellSoulsPage, RumoursPage, ListKeys, AlertsPage, AboutPage, BulkTabsPage, SearchOptsPage, ExchangePage, WealthPage, LibraryPage, RegexPage, UtilitiesPage, TrackerPage, SearchPage, CalcOverlay, StopwatchOverlay, SessionAsk, OverlayGate, InsightsPage, MoneyMakersPage, MapLibraryPage, RemnantPage, FavoursPage, LedgerPage, FeedbackPage, FeedPage, MergedOverlay, LightOverlay, FramedOverlay, SplitOverlay, GamePlanPage, FocusPokes, OverlayHelp, OverlayParts, CampaignUI, OverlayRates, CommunityPage, RateModsPage, StashScanPage, OverlayQuick, FeaturesPage, TopUpPage, MapProfitPage, TemplePage, SekhemasPage, MapBossPage, HoverPage, SharePage, MusicPage, OverlayA8, LookPage, ReadMarkPage, DrawerHost):
    COLS = [("added", "#", 36, "e"), ("name", "Item", 170, "w"), ("type", "Type", 110, "w"), ("mark", "Status", 104, "w"),
            ("est", "Price", 104, "e"), ("conf", "Confidence", 120, "w"), ("listings", "Listings", 70, "e"), ("priced", "Priced at", 130, "w"),
            ("match", "How it was priced", 300, "w"), ("vmods", "★", 36, "center"),
            ("ilvl", "Item level", 80, "e")]              # 2.73.2: item level (last in the data, shown after Type)
    # 2.24.0: "★ Valuable" (how many of the item's mods your Mod book rates High) is the last column in the data, so
    # older code reading values by position keeps working, but it's shown right after the item's name
    SHOW_COLS = ("added", "name", "vmods", "type", "ilvl", "mark", "est", "conf", "listings", "priced", "match")
    # 2.125.3 (feedback: the columns were hidden - show all by default, with options to toggle them off):
    # every column shows; Columns ▾ turns any of them off but Item (SETTINGS bulk_cols_off)
    BASE_COLS = ("name",)
    EXTRA_COLS = (("added", "# (order added)"), ("vmods", "★ Valuable mods"), ("type", "Type"), ("ilvl", "Item level"),
                  ("mark", "Status"), ("est", "Price"), ("conf", "Confidence"), ("listings", "Listings"),
                  ("priced", "Priced at"), ("match", "How it was priced"))
    COL_MAX_W = 420                     # (a remembered width never pushes the other columns out of sight)
    MARK_TEXT = {"new": "", "listed": "✔ listed", "sold": "💰 sold", "removed": "✖ removed"}
    VIEW_MARK = {"Not yet listed": "new", "Listed": "listed", "Sold": "sold", "Removed": "removed"}

    def __init__(self, root):
        self.root = root
        from . import overlaywin as _ow
        _ow.OV_PAL[0] = self.ov_palette                   # 2.109.0: everything over the game in the overlay's style
        self._fresh_install = not SETTINGS.get("seen_version")   # 2.90.0: a new install starts with a clean bar
        from .overlay import keep_hideout_key
        keep_hideout_key(SETTINGS, self._fresh_install)  # 3.4.0 owner: F5 for new installs; an existing one keeps F1
        if self._fresh_install:                          # 2.118.0: every helper starts on (each can go off in
            from .ovlight import new_install_look
            new_install_look(SETTINGS.setdefault("tracker", {}))
            self.sounds_off_new()                        # Overlay › Helpers)                        # (owner: sounds start off on a new install)
        root.title(APP_TITLE)
        if sys.platform == "win32":      # own taskbar entry with our icon (not python's)
            try:
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("StashOfExile2.App")
            except Exception:
                buglog.caught()
        try:
            self.icon_img = tk.PhotoImage(data="".join(ICON_B64.split()))     # keep on self or tk drops it
            root.iconphoto(True, self.icon_img)
        except Exception:
            buglog.caught()
        if self.drawer_boot() == "drawer":                     # drawer build: the Drawer shape starts at its place
            self.drawer_place_start()
        else:
            self._start_geo = self.saved_geometry() or self.first_geometry()
            root.geometry(self._start_geo)                   # 2.23.1: where you left it last time
            root.minsize(1000, 560)
        root._on_ready = self.start_place                    # r123: placed again as the window shows
        bind_own_configure(root, self._note_window)          # (3.0.6: the window only, not its parts)
        from .style import apply_look                   # 2.0.0: Settings > Appearance (the theme)
        apply_look(look_settings(), root)
        root.configure(bg=C["bg"])
        self.paint_titlebar()                            # 2.61.0: Windows' own title bar in the theme's colors
        root.after(1500, self.paint_titlebar)            # (again once the window is really on screen)
        setup_style(root)
        from .style import responsive
        responsive(root)                                   # 2.98.0: wrapped labels follow their width
        from .motion import install as motion_install
        motion_install(root)                               # 2.100.0: hover on list rows and clickable icons
        self.records, self.next_id = {}, 1
        self.ui_q = queue.Queue()
        _STATUS_HOOK[0] = lambda s: self.ui_q.put(("status", s))
        self.engine = Engine(self.records, self.ui_q)
        gamedata.set_fallback(self.trade_stat_lookup)          # 1.40: learn unknown mod wordings from the trade site
        gamedata.load_trade_items()                            # 2.121.0: the trade site's item list (yesterday's copy)
        self.toast = Toast(root)
        self.toasts = Toasts(root)                 # 2.35.0: the app's toasts (in-app); self.toast = over the game
        self.sort_col, self.sort_rev = None, False
        self.last_clip = ""
        self.status_text, self.status_until = MODBOOK_NOTE, time.time() + 25
        if MIGRATED:
            self.status_text = "Copied into your data folder: " + ", ".join(MIGRATED) + ".   " + self.status_text
        if DATA_UPDATED:
            self.status_text = ("Updated from this version: " + ", ".join(DATA_UPDATED)
                                + " (old copies kept as .bak).   " + self.status_text)
        self.status_text = f"Data folder: {DATA_DIR}   " + self.status_text
        self.done_times = collections.deque(maxlen=6)
        self.was_busy, self.batch_ids = False, set()
        self.limit_win = None
        self.price_var = None
        self.detail_vars = []
        self.shown_rec, self._dwidth, self._dafter = None, 0, None
        self.seen_texts = {}
        self._err_seen = {}
        self.dirty, self.last_save = False, 0.0
        self.rt = {}                                # per rules page ("tablet" / "jewel"): its widgets and row -> mod key
        self.run_migrations()                        # 2.117.0: every one-time change, in order (soe2/migrations.py)
        self.keys = KeyWatch()                       # made before the windows (the utility windows ask about it); started below
        self.keys.on_slow = self.hook_slow_note      # 3.3.2: slow keyboard hook answers go to the log
        from . import listkit                        # 2.12.0: keys, right-click menus and striped rows everywhere
        listkit.install(self)
        SETTINGS.setdefault("poe2db_key", "Ctrl+Shift+D")
        SETTINGS.setdefault("ninja_key", "Ctrl+Shift+N")         # 3.3.0 owner: opens poe.ninja
        SETTINGS.setdefault("copy_marker", True)            # 2.19.0: a mark where you pressed Ctrl+Alt+C
        SETTINGS.setdefault("copy_marker_secs", 10)         # 2.24.0: how long it stays
        SETTINGS.setdefault("copy_marker_hold", False)      # 2.24.0: or until Esc is tapped twice (2.25.0)
        SETTINGS.setdefault("copy_marker_colour", "Gold")    # 2.25.0
        self.build()
        self.engine.start()
        self.engine.add(0, "init")
        self.load_session()
        self.last_clip = ""                          # (GGG policy: nothing is read at start - only after a copy key press)
        self.last_heard = None                       # (no clipboard watcher: each copy key press reads once - clip_granted)
        clipread.SAID[0] = lambda src, key, what: self.ui_q.put(("read_mark", src, key, what))   # (any thread)
        root.after(100, self.poll_events)
        self._rates_busy = False
        root.after(1500, self.rates_tick)
        root.protocol("WM_DELETE_WINDOW", self.on_x)       # 3.4.0 owner: X puts the app in the tray (on_x)
        self.keys.start()
        self.root.after(5 * 60 * 1000, self.keys_refresh)   # 2.88.2: a fresh key watcher every 5 minutes
        self.start_utilities()                       # 2.0: chat commands & notes listen to the same keyboard watcher
        root.after(15000, self.cm_start)             # 2.31.0: the community Mod book (hourly)
        self.dr_start()                              # 3.3.0 owner: rows an admin hid from a data report
        from . import usage as _usage                 # UI overhaul: the anonymous usage count (Settings › Privacy)
        _usage.start(root)
        from .online import usagestats_send as _usage_stats   # Usage Statistics: the last full week, if its switch is on
        _usage_stats.start(root)
        root.after(20000, self.er_start)             # 2.137.0: Error reports (opt-in, hourly)
        root.after(4000, self.look_key_notice)       # GGG policy: an old Tab Read Key was cleared - once, why
        root.after(2500, self.calc_ov_restore)
        root.after(2500, self.sw_restore)
        root.after(2600, self.music_sync)            # 2.134.0: Music Controls, if on       # 2.74.0: the calculator over the game, if it was up
        # (2.92.2: which switches go on the bar is asked when you enable the overlay, not at start)
        root.after(3000, self.ovr_restore)           # 2.91.0: the exchange rates window, if it's on
        root.after(10 * 60 * 1000, self.rm_ask_tick)  # 2.96.0: Help rate mods? (once; Not now = once more, later)
        self.dup_pending, self.dup_win, self.own_clip = [], None, ""
        self.tray = Tray(lambda what: self.ui_q.put(("tray", what)))
        self.in_tray = False
        root.bind("<Unmap>", self.on_unmap)
        from .ui.typeahead import everywhere as _typeable_everywhere
        _typeable_everywhere(root)                        # 3.4.6: every dropdown takes typing
        from .ui import slider as _slider
        _slider.install(root)                             # r188 owner: a left click jumps, arrows step
        from .core import sortkeys as _sk
        from .rates import RATES as _rates
        _sk.RATE[0] = _rates.value                        # price columns sort by worth in divines, from the cached rates
        root.bind("<Map>", self.on_map, add="+")          # 1.35: always (also guards against minimizes you didn't ask for)
        bind_own_configure(root, self._remember_rect)    # 1.42: where the title bar was BEFORE a minimize
        self._last_rect = None
        self.apply_topmost()
        root.after(800, self.apply_topmost)
        self.drawer_init()                                   # drawer build: the Drawer key, watcher, strip state
        root.after(packcheck.FIRST_DELAY_MS, self.packs_autocheck)      # the data packs, by themselves (no button)
        root.after(6000, self.startup_update_check)          # 2.0 beta 7: only if turned on in Settings            # again once the window is on screen (some systems drop it before)
        if SETTINGS.get("x_action", "tray") == "tray":
            if not self.tray.available:
                self.status_text = ("System tray is off: run  py -m pip install pystray pillow  and restart to use "
                                    "the tray.  ") + self.status_text

    # ---------------- system tray
    def on_map(self, e):
        """The app's window is back: so are its windows (2.0 beta 13: they are real windows of their own)."""
        if e.widget is self.root and hasattr(self, "shell"):
            self.root.after(20, self.first_center)               # (3.4.1: once, a first start's window)
            self.root.after(30, self.shell.show_all)
            self.root.after(60, self.shell.check_owners)      # 2.10.2: maximize / restore / snap
            self.drawer_on_map()                               # drawer build: a restore we didn't start

    def on_unmap(self, e):
        if e.widget is not self.root or self.in_tray:
            return
        if self.root.state() != "iconic":
            self.drawer_on_unmap()
            return
        drawer = self.drawer_on_unmap()  # drawer build: True in the Drawer shape - put away is never undone here
        if hasattr(self, "shell") and sys.platform != "win32":
            self.shell.hide_all()        # (Windows hides and brings back a minimized window's own windows itself)
        if not drawer and SETTINGS.get("on_top", False) and not self.user_minimized():
            self.root.after(80, self.unminimize)    # minimized without you asking: bring it straight back
            return
        # (3.4.0 owner: one tray setting, Close to system tray - a minimize stays on the taskbar)

    def user_minimized(self):
        """Did YOU minimize the window? Esc, its minimize button or taskbar button (the mouse is there), or a Win-key
        shortcut (Win+D / Win+M / Win+Down) count. Anything else (another program, a game going fullscreen) doesn't."""
        if time.time() < getattr(self, "min_ok_until", 0):
            return True
        if time.time() - getattr(self, "last_unmin", 0) < 8:
            return True                                              # minimized again right after a bring-back: that's you
        if sys.platform != "win32":
            return True
        try:
            import ctypes
            from ctypes import wintypes
            u = ctypes.windll.user32
            if u.GetAsyncKeyState(0x5B) & 0x8000 or u.GetAsyncKeyState(0x5C) & 0x8000:
                return True                                          # a Win key is held
            pt = wintypes.POINT()
            u.GetCursorPos(ctypes.byref(pt))
            # 1.42: a minimized window has already moved off screen (-32000), so use where it was just before
            left, top, right = self._last_rect or (0, 0, -1)
            if left <= pt.x <= right and top - 10 <= pt.y <= top + 60:
                return True                                          # on our title bar: the minimize button
            u.WindowFromPoint.argtypes = [wintypes.POINT]
            u.WindowFromPoint.restype = wintypes.HWND
            u.GetAncestor.restype = wintypes.HWND
            top = u.GetAncestor(u.WindowFromPoint(pt), 2)            # GA_ROOT
            buf = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(top, buf, 64)
            return buf.value in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd")    # the taskbar
        except Exception:
            return True                                              # can't tell: never fight you

    def _remember_rect(self, e=None):
        if e is not None and e.widget is not self.root:
            return
        try:
            if self.root.state() == "iconic":
                return
            if sys.platform == "win32":
                import ctypes
                from ctypes import wintypes
                rc = wintypes.RECT()
                ctypes.windll.user32.GetWindowRect(self._hwnd(), ctypes.byref(rc))
                if rc.left > -30000:
                    self._last_rect = (rc.left, rc.top, rc.right)
            else:
                x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
                self._last_rect = (x, y - 30, x + self.root.winfo_width())
        except Exception:
            buglog.caught()

    def _hwnd(self):
        try:
            return int(self.root.wm_frame(), 16)
        except Exception:
            import ctypes
            return ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()

    def unminimize(self):
        """Show the window again WITHOUT taking the keyboard away from whatever you are doing (the game)."""
        if self.in_tray or self.root.state() != "iconic":
            return
        try:
            if sys.platform == "win32":
                import ctypes
                ctypes.windll.user32.ShowWindow(self._hwnd(), 4)    # SW_SHOWNOACTIVATE
            else:
                self.root.deiconify()
        except Exception:
            self.root.deiconify()
        self.apply_topmost()
        self.last_unmin = time.time()
        self.unmin_count = getattr(self, "unmin_count", 0) + 1
        self._say("The window was minimized without you asking, so it was brought back. Minimize it again (or press "
                  "Esc) and it will stay minimized.", 10)

    def apply_topmost(self):
        # r185 owner, 9 Dec: Always on top covers the Drawer and the full window, and is off by default
        on = self.drawer_topmost_wanted()
        try:
            self.root.attributes("-topmost", on)
            from .overlaywin import OverlayWindow
            from .shell import DeskWindow
            for w in self.root.winfo_children():                     # our own pop-up windows stay above it
                # (2.0 beta 17: not the desktop's windows - they belong to the app's window and stay with it - and not
                # the note / timer, which are always over the game)
                if isinstance(w, tk.Toplevel) and not isinstance(w, (DeskWindow, OverlayWindow)) and w.winfo_exists():
                    w.attributes("-topmost", on)
            if hasattr(self, "shell"):                   # 2.7.1: the desktop's windows follow, and stay above it
                self.shell.restack()
                if not getattr(self, "_restack_bound", False):
                    self._restack_bound = True          # clicking the app's own window mustn't bury them again
                    self.root.bind("<FocusIn>", self._restack_soon, add="+")
        except Exception:
            buglog.caught()

    def _restack_soon(self, e=None):
        if e is not None and e.widget is not self.root:
            return
        if getattr(self, "_restack_job", None):          # (2.7.2: with Always on top off too)
            return

        def go():
            self._restack_job = None
            try:
                self.shell.restack()
            except Exception:
                buglog.caught()
        self._restack_job = self.root.after(30, go)

    def _top_label(self):
        on = bool(self.top_var.get())
        if getattr(self, "pin_lbl", None) is not None:
            self.pin_lbl.config(fg=C["accent"] if on else "#4a5a78")

    def on_top_toggle(self):
        SETTINGS["on_top"] = bool(self.top_var.get())
        save_json("settings.json", SETTINGS)
        self._top_label()
        self.hdr_layout()
        self.apply_topmost()
        self._say("Always on top is " + ("on." if SETTINGS["on_top"] else "off."), 8)   # owner d60: the label says it

    def on_x(self):
        """3.4.0 owner: the window's X keeps the app running in the tray, unless Close to system tray is off
        or there is no tray to come back from. It only hides the window: no reading or timer starts, and the keys work as when
        the app is minimized. Quit (tray menu), the updater and on_close still close the app fully."""
        if SETTINGS.get("x_action", "tray") == "close" or not self.tray.available or not self.tray.show_icon():
            return self.on_close()
        self.in_tray = True
        if hasattr(self, "shell"):
            self.shell.hide_all()
        self.root.withdraw()
        if not SETTINGS.get("x_notice_off"):
            self.root.after(200, self.x_notice)
        return None

    def x_notice(self):
        """The first X: one short notice, with Don't show again."""
        w = tk.Toplevel(self.root)
        from .style import over_app
        over_app(w, self.root)                           # (the app is in the tray: the middle of the screen)
        w.title(APP_TITLE)
        w.configure(bg=C["panel2"], padx=16, pady=12)
        w.attributes("-topmost", True)
        w.resizable(False, False)
        tk.Label(w, text="Still running in the tray. Right-click the tray icon to quit.", bg=C["panel2"],
                 fg=C["text"]).pack(anchor="w")
        var = tk.BooleanVar(value=False)
        ttk.Checkbutton(w, text="Don't show again", variable=var).pack(anchor="w", pady=(8, 8))

        def done():
            if var.get():
                SETTINGS["x_notice_off"] = True
                save_json("settings.json", SETTINGS)
            w.destroy()
        ttk.Button(w, text="OK", command=done, style="Accent.TButton").pack(anchor="e")
        w.protocol("WM_DELETE_WINDOW", done)
        self.x_notice_win = w
        return w

    def ev_tray(self, what):
        if what == "show":                               # drawer build: in the remembered shape (app_show)
            self.app_show(focus=True, why="tray")
        elif what == "updates":                         # 2.100.0: the tray's Check for updates - the app comes back
            self.ev_tray("show")                         # first, so the answer shows over it
            self.root.after(300, lambda: self.check_updates("ask"))
        elif what == "quit":
            self.tray.hide_icon()
            self.on_close()

    def ev_patch_new(self, fresh):
        """New patch notes, found by the Dashboard's own patch notes fetch: the badge redraws; while the app sits in
        the tray, one tray note. No fetch is made for this: with no fetch in the tray, no note."""
        from . import patchnotes as PN
        from .core import patchalert as PA
        dash = getattr(getattr(self, "shell", None), "modules", {}).get("dashboard")
        if getattr(dash, "page", None) is not None:
            dash.page.later()
        try:
            from .overlay import game_active
            if PA.tray_now(PN.alerts_on(), self.in_tray, game_active()):
                self.tray.notify(PA.tray_text(fresh))
        except Exception:
            buglog.caught()

    # ---------------- layout (2.0 beta 7: a desktop with a window per module, see shell.py and modules/)
    def build(self):
        r = self.root
        r.configure(bg=C["bg"])
        self.PAGES = [PAGE_CHECKS, "Wealth", "Mod Book", "Regex", "Notes",
                      "Settings"]
        self.page_var = tk.StringVar(value=PAGE_CHECKS)           # the window in front (kept for older code)
        self.top_var = tk.BooleanVar(value=SETTINGS.get("on_top", False))
        self.league_var = tk.StringVar(value=SETTINGS["league"])
        self.total_txt = ""
        self.shell = Shell(self, r, SETTINGS, lambda: save_json("settings.json", SETTINGS))
        self.parent_dialogs()
        self.mods = modules.load(self)
        self.page_key = {m.title: m.key for m in self.mods}
        from .names import OLD, key_of
        for old in OLD:                                           # 2.126.0: names used before (names.OLD) still
            if key_of(old):                                       # open their page (old saved layouts, links)
                self.page_key.setdefault(old, key_of(old))
        for m in self.mods:
            m.body = self.shell.register(m)
        self.shell.link_children()                                # 2.32.0: child tools under their parent
        _splash_step(i=1)
        for m in self.mods:
            _splash_step(f"Building {m.title}", i=1)
            try:
                m.build(m.body)
            except Exception:
                self.log_error(f"building {m.title}")
                raise

        # ---- status line (above the taskbar): messages, exchange rates, trade-site limits
        strip = self.shell.strip
        from . import themes as _th
        self.limit_lbl = tk.Label(strip, text="", bg=C["bg"], fg=C["muted"], padx=16, cursor="hand2", font=(MONO, 9))
        self.limit_lbl.bind("<Button-1>", self.open_limits)      # (2.60.0: the meters below say it; kept for code)
        # 2.120.0 (UX pass 2: "Search ◇◇◇◇◇ 0/5 (10s)" was jargon): one pill - Trade site: ready / wait 8s /
        # paused 2:30 - with the numbers when you point at it (2.60.0 - 2.119.0 had two meters, Search and Fetch)
        _meter_ws = [tk.Frame(strip, bg=C["bg"], width=8)]
        _meter_ws[0].pack(side="right")
        self.limit_pill = tk.Label(strip, text="● Trade site: ready", bg=C["bg"], fg=C["muted"], cursor="hand2",
                                   font=("Segoe UI", 9), padx=8)
        self.limit_pill.pack(side="right", padx=(16, 0))
        self.limit_pill.bind("<Button-1>", self.open_limits)
        self.limit_tip = Tooltip(self.limit_pill, "")
        _meter_ws.append(self.limit_pill)
        self.rates_lbl = tk.Label(strip, text="Rates: …", bg=C["bg"], fg=C["muted"], padx=8, cursor="hand2", font=("Segoe UI", 9))   # P1: one font in the bar
        # 3.3.0 owner: the Rates text is off the status bar - Exchange Rates says when they were read
        self.rates_lbl.bind("<Button-1>", self.open_rates)
        self.status = tk.Label(strip, text="Starting...", anchor="w", bg=C["bg"], fg=C["muted"], padx=16, pady=4)
        self.status.pack(side="left", fill="x", expand=True)
        self._strip_all = [w for w in strip.pack_slaves() if w in _meter_ws or w is self.rates_lbl]   # (pack order;
        # only the meters and Rates - the taskbar's own pieces are never touched)
        self._strip_pk = {w: {k: v for k, v in w.pack_info().items() if k != "in"} for w in self._strip_all}

        def strip_fit():                                       # 2.98.0: the status message keeps its room - the
            narrow = strip.winfo_width() < 1250               # trade-limit meters step aside in a narrow window
            hide = [w for w in self._strip_all if w is not self.rates_lbl]   # (a click on Rates / the limits
            shown = any(w.winfo_manager() for w in hide)                       # window still has them)
            if narrow and shown:
                for w in hide:
                    w.pack_forget()
            elif not narrow and not shown:
                for w in self._strip_all:
                    w.pack_forget()
                for w in self._strip_all:
                    w.pack(**self._strip_pk[w], before=self.status)
        strip.bind("<Configure>", lambda e: e.widget is strip and strip_fit(), add="+")

        # ---- taskbar, right side: league (opens Settings), clock (2.97.3: no utility dots, no 📌)
        self.league_chip = tk.Label(self.shell.task_right, text="", bg="#162544", fg=C["good"], padx=8, pady=4,
                                    cursor="hand2", font=("Segoe UI", 9, "bold"), highlightthickness=1,
                                    highlightbackground="#3d5582")
        self.shell.add_status(self.league_chip)
        self.league_chip.bind("<Button-1>", lambda e: self.league_chip_click())
        self.league_var.trace_add("write", lambda *a: self._league_chip())
        self._league_chip()
        self.build_feedback()                                  # 2.48.0: ⬆ Update badge, 🐞 Report a bug
        # 3.3.0 owner: the online count is a badge on the title bar's chest and a line under the Dashboard's greeting
        self.root.after(1500, self.online_paint)
        self.shell.make_task_dots()
        # (2.97.3, feedback: no 📌 on the status bar - Always on top is in Settings › General › Window)
        self._top_label()
        from . import shell as _shell
        _shell.CLOCK["format"] = SETTINGS.get("clock_format", "auto")
        _splash_step(i=2)
        self.shell.finish()
        self.shell.set_launcher(self.shell.cfg.get("launcher", "dock"))
        self.root.after(60, self.restore_zoom)                 # 2.23.1: maximized last time -> maximized again
        self.root.after(1500, self.show_whatsnew)              # 2.0 beta 12: once per new version
        self.root.after(4000, self.league_notice)              # 2.130.0: the new league's heads-up, once
        self.root.after(2500, self.features_maybe)             # 2.131.0: Setup, asked once (new installs)
        from .helpers import linkcatch_win as _LCW             # A113: Link Catcher BETA, asked once of players who
        self.root.after(8000, lambda: _LCW.maybe_ask(self))    # had the app before, after What's new and Setup
        self.root.after(4000, self.board_name_check)           # 2.85.0: your community name, asked once (2.86.1: or again if reset)
        if SPLASH[0] is not None:                              # 2.0.0: the start-up screen waits for the mod list,
            _splash_step(i=3)                                  # but never more than 3 seconds
            self.root.after(3000, self.close_splash)
        self.bind_hotkeys()
        self.refresh_total_header()

    # ---------------- 2.130.0: a new league's heads-up (once, from its start day)
    LEAGUE_NOTICE = ("2026-12-11", "2027-01-10", "league_notice_2026_12")   # (from, until, the setting that says shown)

    def league_notice(self, today=None):
        """2.130.0 (feedback): the first time the app opens on or after the new league's day (December 11, 2026 - by
        the PC's own calendar date, however its clock shows dates), one message: some things may not work at first.
        Waits for What's new and the quick start to be closed. -> True when shown."""
        import datetime as _dt
        start, until, key = self.LEAGUE_NOTICE
        today = today or _dt.date.today()
        if SETTINGS.get(key) or not (_dt.date.fromisoformat(start) <= today <= _dt.date.fromisoformat(until)):
            return False
        if self.drawer_defer(self.league_notice):              # (put away: asked at the next show)
            return False
        busy = [getattr(self, "_whatsnew", None)]               # (What's new or the quick start)
        if SPLASH[0] is not None or any(w is not None and w.winfo_exists() for w in busy):
            self.root.after(2000, self.league_notice)
            return False
        SETTINGS[key] = True                                   # (once: it never asks again)
        save_json("settings.json", SETTINGS)
        with self.asking():
            messagebox.showinfo(
                "A new league",
                "A new league has started.\n\nPrice checks and game data can be wrong in a league's first days: league starts bring changes to "
                "the trade site's API, to items and to the game's data. They'll be fixed over time, through league "
                "start.\n\nThanks for your patience - and good luck this league!", parent=self.dlg_parent())
        return True

    # ---------------- welcome / what's new (once per version)
    def show_whatsnew(self, force=False):
        from .whatsnew import INTRO, notes_between, split_notes, lead_of, lead_due
        if SPLASH[0] is not None and not force:            # after the start-up screen
            self.root.after(500, self.show_whatsnew)
            return
        due = not force and getattr(self, "_drawer_wn_due", False)      # drawer build: first start - shown for everyone
        # 3.0.0 (owner): the "Why 3.0" / "How helpers work now" cards show to everyone once - after updating, and on a
        # first start right after the quick start (its version is already seen then: the lead alone brings the card)
        lead_only = not force and SETTINGS.get("seen_version") == APP_VERSION and \
            lead_due(SETTINGS.get("whatsnew_lead"), APP_VERSION)
        if not force and not due and not lead_only and SETTINGS.get("seen_version") == APP_VERSION:
            return                                       # (nothing to show: nothing to hold back either)
        if not force and self.drawer_defer(self.show_whatsnew):
            return
        if due:
            self._drawer_wn_due = False
            force = SETTINGS.get("seen_version") == APP_VERSION
        seen = SETTINGS.get("seen_version")
        if not force and seen == APP_VERSION and not lead_only:
            return
        # (3.0.6, owner: no quick start - a fresh install gets this card, then Setup: close_whatsnew)
        notes = notes_between(None if force or lead_only or not seen else seen, APP_VERSION)
        from . import features as FEAT
        beta = FEAT.any_beta()                            # 2.125.6: beta features' notes only with them on
        lead = lead_of(notes)
        if not lead and not force and lead_due(SETTINGS.get("whatsnew_lead"), APP_VERSION):
            from .whatsnew import NOTES, lead_version         # 3.0.3: the lead lives in 3.0.0's notes - a later
            lead = lead_of([(lead_version(APP_VERSION),       # version's card brings it too (it reopened forever)
                             NOTES.get(lead_version(APP_VERSION)))])
        if seen and not force and not lead and notes and split_notes(notes, beta) == ([], []):
            SETTINGS["seen_version"] = APP_VERSION        # (only beta notes, beta off: nothing to show)
            save_json("settings.json", SETTINGS)
            return
        self._wn_h = None
        old = getattr(self, "_whatsnew", None)
        if old is not None and old.winfo_exists():
            old.destroy()
        P1, P2 = C["panel"], C["panel2"]
        card = tk.Toplevel(self.root, bg=C["accent"], padx=2, pady=2)      # a real window: always above the others
        card.overrideredirect(True)
        try:
            card.transient(self.root)
        except tk.TclError:
            pass
        self._whatsnew = card
        self.whatsnew_follow()
        card.bind("<Map>", self._whatsnew_mapped, add="+")
        inner = tk.Frame(card, bg=P1)
        inner.pack(fill="both", expand=True)
        # 2.111.0: the card follows the app theme (C tokens only); big changes are hero rows, the rest fold away
        head = tk.Frame(inner, bg=P2, padx=16, pady=12)
        head.pack(fill="x")
        welcome = not seen and not force
        self._wn_lead_shown = bool(lead)
        self._wn_notes_card = True                         # (not the quick start: closing it never reopens it)
        # 2.116.0 (P10): the version once - "What's new · 2.116.0", then what you had and how many updates
        tk.Label(head, text="Welcome to StashOfExile2" if welcome else f"What's new  ·  {pretty_version()}",
                 bg=P2, fg=C["text"], font=(FONT_TITLE, 16, "bold"), anchor="w").pack(fill="x")
        ups = f"  ·  {len(notes)} updates" if len(notes) > 1 else ""
        tk.Label(head, text=f"version {pretty_version()}" if welcome or not seen or force or lead_only else
                 f"you had {pretty_version(seen)}{ups}", bg=P2, fg=C["muted"], anchor="w").pack(fill="x")
        tk.Frame(inner, bg=C["accent"], height=2).pack(fill="x")
        # (3.4.0 owner: the league is picked on Setup's first page now - league_combo - not on this card)
        tk.Label(inner, text="Stash of Exile 2 is a fan-made tool. It is not affiliated with or endorsed by "
                             "Grinding Gear Games.", bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w",
                 padx=16).pack(fill="x", pady=(4, 0))           # the non-affiliation line: first start and What's new
        foot = tk.Frame(inner, bg=P1, padx=16, pady=8)
        foot.pack(fill="x", side="bottom")
        ttk.Button(foot, text="Got it", style="Primary.TButton", command=self.close_whatsnew).pack(side="right")
        tk.Label(foot, text="Shows once per version. Settings › About brings it back.", bg=P1, fg=C["muted"],
                 font=("Segoe UI", 9)).pack(side="left")
        t = fieldmark.shown(
            tk.Text(inner, bg=P1, fg=C["text"], relief="flat", wrap="word", padx=12, pady=8, highlightthickness=0,
                    font=("Segoe UI", 10), cursor="arrow"))
        t.pack(fill="both", expand=True, padx=0, pady=(4, 0))
        self.wn_text = t
        t.tag_configure("h", foreground=C["accent"], font=("Segoe UI", 12, "bold"), spacing1=8, spacing3=4)
        t.tag_configure("p", spacing3=8, lmargin1=4, lmargin2=4)
        t.tag_configure("li", spacing3=4, lmargin1=12, lmargin2=26, foreground=C["text"])
        t.tag_configure("area", foreground=C["muted"])
        t.tag_configure("fold", foreground=C["text"], font=("Segoe UI", 10, "bold"), spacing1=8, spacing3=4)
        t.tag_configure("foldhint", foreground=C["muted"], font=("Segoe UI", 9))
        if welcome or force:
            t.insert("end", "What it is\n", "h")
            for line in INTRO:
                t.insert("end", line + "\n", "p")
        big, small = split_notes(notes, beta)
        self.wn_heroes = []
        look = self.look_key_label() if hasattr(self, "look_key_label") else ""
        for icon, title, lines in lead:                    # 3.0.0: the sections the card leads with
            lines = [(i, x.replace("{look}", look or "Ctrl+Shift+R as it comes")) for i, x in lines]
            t.window_create("end", window=self._wn_lead(t, icon, title, lines), padx=4, pady=4)
            t.insert("end", "\n")
        if lead and big:
            t.insert("end", "Also new\n", "h")
        self.wn_small = small
        t.bind("<Configure>", lambda e: self.wn_fit(e.width))
        for icon, title, text, go in big:
            t.window_create("end", window=self._wn_hero(t, icon, title, text, go), padx=4, pady=4)
            t.insert("end", "\n")
        if small:
            self.wn_small_open = False
            areas = ", ".join(dict.fromkeys(a for a, _ in small if a))
            t.mark_set("wn_fold", "end-1c")
            t.mark_gravity("wn_fold", "left")
            t.insert("end", f"▸  {len(small)} smaller change{'s' if len(small) != 1 else ''}", ("fold", "foldbtn"))
            t.insert("end", f"   {areas}\n" if areas else "\n", ("foldhint", "foldbtn"))
            t.mark_set("wn_small", "end-1c")
            t.mark_gravity("wn_small", "left")
            t.tag_bind("foldbtn", "<Button-1>", lambda _e: self.wn_toggle_small())
            t.tag_bind("foldbtn", "<Enter>", lambda _e: t.config(cursor="hand2"))
            t.tag_bind("foldbtn", "<Leave>", lambda _e: t.config(cursor="arrow"))
            if not big:                                     # (nothing big: the small ones show immediately)
                self.wn_toggle_small()
        # (2.4.0: "Coming next" is no longer shown here - the plan lives in ROADMAP.md)
        t.config(state="disabled")
        from .style import wheel_scrolls
        wheel_scrolls(t, card)                  # 3.0.1: the wheel scrolls it anywhere over the card, its cards too
        card.lift()

    def _wn_lead(self, t, icon, title, lines):
        """3.0.0: one section the card leads with - a big icon, a heading, short lines each with its own small icon."""
        P2 = C["panel2"]
        row = tk.Frame(t, bg=P2, highlightthickness=1, highlightbackground=C["accent"])
        tk.Frame(row, bg=C["accent"], width=6).pack(side="left", fill="y")
        tk.Label(row, text=icon, bg=P2, fg=C["accent"], font=("Segoe UI Emoji", 22), width=2).pack(
            side="left", padx=(8, 8), pady=8, anchor="n")
        body = tk.Frame(row, bg=P2)
        body.pack(side="left", fill="both", expand=True, padx=(4, 12), pady=8)
        tk.Label(body, text=title, bg=P2, fg=C["accent"], font=(FONT_TITLE, 16, "bold"), anchor="w",
                 justify="left").pack(fill="x", pady=(0, 4))
        for ic, line in lines:
            lab = tk.Label(body, text=f"{ic}   {line}", bg=P2, fg=C["text"], font=("Segoe UI", 10), anchor="w",
                           justify="left", wraplength=520)
            lab.pack(fill="x", pady=1)
            lab._wn_wrap = 150                         # (its big icon and thick edge: a wider margin than a hero row)
        strut = tk.Frame(body, bg=P2, height=1, width=max(300, t.winfo_width() - 120))
        strut.pack(anchor="w")
        strut._wn_strut = 120
        self.wn_heroes.append(row)
        return row

    def _wn_hero(self, t, icon, title, text, go):
        """2.111.0: one big change on the What's new card - an icon, a bold title, a line, and a link to it."""
        P2 = C["panel2"]
        row = tk.Frame(t, bg=P2, highlightthickness=1, highlightbackground=C["line"])
        tk.Frame(row, bg=C["accent"], width=4).pack(side="left", fill="y")
        tk.Label(row, text=icon, bg=P2, fg=C["accent"], font=("Segoe UI Symbol", 16), width=2).pack(
            side="left", padx=(8, 4), pady=8, anchor="n")
        body = tk.Frame(row, bg=P2)
        body.pack(side="left", fill="both", expand=True, padx=(4, 12), pady=8)
        tk.Label(body, text=title, bg=P2, fg=C["text"], font=("Segoe UI", 12, "bold"), anchor="w",
                 justify="left").pack(fill="x")
        msg = tk.Label(body, text=text, bg=P2, fg=C["muted"], font=("Segoe UI", 10), anchor="w", justify="left",
                       wraplength=520)
        msg.pack(fill="x")
        strut = tk.Frame(body, bg=P2, height=1, width=max(300, t.winfo_width() - 90))   # (the row fills the card)
        strut.pack(anchor="w")
        strut._wn_strut = True
        if go:
            label, target = go
            link = tk.Label(body, text=label + "  ›", bg=P2, fg=C["accent"], font=("Segoe UI", 10, "bold"),
                            cursor="hand2", anchor="w")
            link.pack(fill="x", pady=(2, 0))
            link.bind("<Button-1>", lambda _e, g=target: self.wn_go(g))
        msg._wn_wrap = True
        self.wn_heroes.append(row)
        return row

    def wn_fit(self, width):
        """The hero rows fill the card's width and wrap their line to it."""
        for r in getattr(self, "wn_heroes", []):
            if not r.winfo_exists():
                continue
            for b in r.winfo_children():
                for w in b.winfo_children():
                    m = getattr(w, "_wn_wrap", False)
                    if m:
                        w.config(wraplength=max(200, width - (m if m is not True else 110)))
                    elif getattr(w, "_wn_strut", False):
                        m = w._wn_strut
                        w.config(width=max(300, width - (m if m is not True else 90)))

    def wn_go(self, target):
        """A hero row's link: 'settings:<tab>' opens that Settings tab, anything else is a page key."""
        if target.startswith("settings:"):
            self.open_settings_tab(target.split(":", 1)[1])
        elif target.startswith("tab:"):                 # nav phase 2: 'tab:<page>:<tab>' opens a page on a tab
            _, key, title = target.split(":", 2)
            self.shell.open_tab(key, title)
        else:
            self.shell.open(target)

    def wn_toggle_small(self):
        """▸ N smaller changes: unfolds into one line each (area · what changed); click again to fold."""
        t, small = self.wn_text, self.wn_small
        t.config(state="normal")
        self.wn_small_open = not self.wn_small_open
        t.delete("wn_fold", "wn_fold +1c")
        t.insert("wn_fold", "▾" if self.wn_small_open else "▸", ("fold", "foldbtn"))
        if self.wn_small_open:
            for area, line in small:
                if area:
                    t.insert("end", "•  ", "li")
                    t.insert("end", area + " · ", ("li", "area"))
                    t.insert("end", line + "\n", "li")
                else:
                    t.insert("end", "•  " + line + "\n", "li")
        else:
            t.delete("wn_small", "end-1c")
        t.config(state="disabled")

    def whatsnew_follow(self):
        w = getattr(self, "_whatsnew", None)
        if w is None or not w.winfo_exists():
            return
        ww, hh, x, y = whatsnew_rect(self.root, getattr(self, "_wn_h", None))
        w.geometry(f"{ww}x{hh}+{x}+{y}")
        if getattr(self, "_wn_logged", None) != (ww, hh, x, y):
            self._wn_logged = (ww, hh, x, y)
            from . import gamemon
            gamemon.log_place("What's new", w, (x, y, ww, hh),
                              f"app window mapped {self.root.winfo_ismapped()} at {self.root.winfo_rootx()},"
                              f"{self.root.winfo_rooty()} {self.root.winfo_width()}x{self.root.winfo_height()}")

    def _whatsnew_mapped(self, e):
        """r123 owner: window_place_log.txt showed the card at 0,0 although it was placed in the middle. Once it is
        on screen it is placed again, and the log says where Windows put it."""
        w = getattr(self, "_whatsnew", None)
        if w is None or e.widget is not w or getattr(w, "_placed_shown", False):
            return
        w._placed_shown = True

        def again():
            try:
                if not w.winfo_exists():
                    return
                ww, hh, x, y = whatsnew_rect(self.root, getattr(self, "_wn_h", None))
                w.geometry(f"{ww}x{hh}+{x}+{y}")
                frame_move(w, x, y)
                from . import gamemon
                gamemon.log_place("What's new, shown", w, (x, y, ww, hh))
            except tk.TclError:
                pass
        self.root.after(50, again)

    def keep_on_top(self):
        """The welcome / what's new card stays above the windows until you press Got it."""
        w = getattr(self, "_whatsnew", None)
        if w is not None and w.winfo_exists():
            w.lift()
            n = getattr(self, "cm_name_win", None)        # 2.125.8: the name question it asked stays above it
            try:
                if n is not None and n.winfo_exists():
                    n.lift()
            except tk.TclError:
                pass

    def close_whatsnew(self):
        from .whatsnew import lead_due, lead_version
        SETTINGS["seen_version"] = APP_VERSION
        notes_card, self._wn_notes_card = getattr(self, "_wn_notes_card", False), False
        if getattr(self, "_wn_lead_shown", False) or notes_card:     # 3.0.0: "Why 3.0" seen - once for everyone
            SETTINGS["whatsnew_lead"] = lead_version(APP_VERSION)
            self._wn_lead_shown = False
        save_json("settings.json", SETTINGS)
        w = getattr(self, "_whatsnew", None)
        if w is not None:
            w.destroy()
            self._whatsnew = None
        if lead_due(SETTINGS.get("whatsnew_lead"), APP_VERSION):     # (the quick start just closed: the lead next)
            self.root.after(300, self.show_whatsnew)
        self.root.after(400, self.features_maybe)              # 2.131.1: Setup next, one at a time

    def online_paint(self):
        """The online count on the title bar's chest. Looked at again every minute; only a changed number is drawn."""
        from . import usage as US
        try:
            c = US.counts() or (0, 0)
            strip = getattr(self, "drawer_strip", None)
            if strip is not None:
                strip.set_online(c[0], US.tip() if (c[0] or c[1]) else "")
        except Exception:
            buglog.caught()
        try:
            self.root.after(60000, self.online_paint)
        except Exception:
            pass

    def league_chip_click(self):
        """r98 (owner): the status bar's league badge opens Settings › General at League, whichever tab was open last."""
        self.settings_open("General", "league")

    def _league_chip(self):
        self.league_chip.config(text="⚑ " + (self.league_var.get() or "pick a league"))

    def menu_subtitle(self):
        from .config import TAGLINE                    # 2.73.2
        return f"{TAGLINE}  ·  v{pretty_version()}  ·  {self.league_var.get() or 'no league picked'}"

    def on_focus_module(self, key):
        """A window came to the front (shell.py calls this)."""
        mod = next((m for m in self.mods if m.key == key), None) if hasattr(self, "mods") else None
        if mod is not None:
            self.page_var.set(mod.title)
        if key == "regex" and hasattr(self, "rx_refresh_values"):       # 2.0 beta 20: Mod book changes show there
            self.rx_refresh_values()

    def page_open(self, title):
        """Is that module's window open (on the desktop, not minimized)?"""
        sh = getattr(self, "shell", None)
        return sh is None or sh.is_open(self.page_key.get(title, title))

    # ---------------- the Bulk Pricing page: bulk_page.py (BulkPage.build_checks)

    # ---------------- the Mod book window: what the app learned + your mod rules
    def build_modbook(self, book_tab):
        """2.99.0: one tab per rule set - Tablets, Jewels, Waystones, Relics, Gear (by item class), Uniques - each with
        its own "What the app learned" view (that tab is gone: its rows sit with the rules they belong to)."""
        self.mb_nb = SegBook(book_tab)                         # real buttons, not notebook tabs (2.0 beta 7)
        self.mb_nb.pack(fill="both", expand=True, padx=8, pady=8)
        self.MEM_VIEWS = ["Mod priority", "Single mods", "Mod combinations", "Old mod book"]
        self.mem_view = tk.StringVar(value=self.MEM_VIEWS[0])
        self.mem_filter = tk.StringVar()
        self.mem_filter.trace_add("write", lambda *a: self.refresh_memory(True))
        self.mem_tv = None
        self.mb_show = {}
        tabs = {}
        for cat, title in self.MB_TABS:
            tabs[cat] = tk.Frame(self.mb_nb, bg=C["panel"])
            self.mb_nb.add(tabs[cat], text=title)
        feed_tab = tk.Frame(self.mb_nb, bg=C["panel"])                 # 2.51.0
        self.mb_nb.add(feed_tab, text="Manual feed")
        self.mb_nb.bind("<<NotebookTabChanged>>", lambda e: (self.refresh_rules(), self.refresh_memory()))
        if getattr(self, "shell", None) is not None:          # 2.64.0: its tabs are listed in the sidebar
            self.shell.register_tabs("modbook", self.mb_nb)
        for cat, _title in self.MB_TABS:
            rf, lf, show, _v = self.mb_split(tabs[cat], cat)
            if cat in ("gear", "unique"):
                self.build_picker_rules(rf, cat)
            else:
                self.build_rules_page(rf, cat)
            self.mb_learned(lf, self.rt[cat])
            self.mb_show[cat] = show
        self.build_feed(feed_tab)


    # (key, name, kind, low, high, step, what it does) - 2.59.0: Settings › Advanced › Fine tuning
    # 2.123.1 (feedback: other price checkers offer 20% / 15% / 10% / 5% / 0%): the Min a search asks for, as
    # how far below your roll - 0% = your exact roll. Saved as before (range_factor 0.9 = 10% below).
    FINE = (("range_factor", "Search Min", "below", 0, 30, 5, "your item's roll. A bigger share finds more listings; "
                                                               "0% is its exact roll."),
            ("min_results", "Fewest listings for a price", "int", 1, 20, 1, "With fewer listings you get a hint, not a "
                                                                            "price."),
            ("spread_warn", "Warn when prices vary", "int", 0, 200, 5, "times the lowest listing (0 turns the warning "
                                                                      "off)"),
            ("x_action", "Close to system tray", "switch", X_SWITCH, 0, 0, ""))
    # (3.0.6: the "messages stay for x seconds" setting is removed - toasts keep their default time)

    FINE_WINDOW = ("x_action",)               # 2.116.0 (P10): on General › Window, not Price checking













    def dlg_parent(self):
        """The window a question / file box belongs to: the window in front (2.0 beta 21)."""
        sh = getattr(self, "shell", None)
        w = sh.windows.get(sh.active) if sh is not None and sh.active else None
        try:
            if w is not None and w.state_ == "open" and w.winfo_ismapped():
                return w.winfo_toplevel()        # (a page is drawn inside the app's window: that window)
        except tk.TclError:
            pass
        return self.root

    def parent_dialogs(self):
        """2.0 beta 21: every "Are you sure?" / file box opens over the window you are using. They belonged to the
        app's main window, so a question asked from Wealth came up behind or instead of it (Wealth seemed to hide)."""
        from tkinter import filedialog as fd, messagebox as mb, simpledialog as sd
        if getattr(mb, "_soe2_parented", False):
            return
        app = self

        def wrap(fn):
            def call(*a, **kw):
                try:                              # drawer build: a native box under a put-away window would freeze
                    if app.drawer_is_away():      # the window's thread - the app comes forward first
                        app.app_show(focus=True, why="dialog")
                except Exception:
                    buglog.caught()
                if kw.get("parent") is None:
                    kw["parent"] = app.dlg_parent()
                if fn.__module__ in ("tkinter.messagebox", "tkinter.filedialog"):   # 3.4.1: Windows' own boxes
                    from .dlgcenter import call_centered
                    return call_centered(fn, kw["parent"], *a, **kw)
                return fn(*a, **kw)
            return call
        for mod, names in ((mb, ("askyesno", "askokcancel", "askyesnocancel", "askquestion", "askretrycancel",
                                 "showinfo", "showwarning", "showerror")),
                           (fd, ("askopenfilename", "asksaveasfilename", "askdirectory", "askopenfilenames")),
                           (sd, ("askstring", "askinteger", "askfloat"))):
            for n in names:
                if hasattr(mod, n):
                    setattr(mod, n, wrap(getattr(mod, n)))
        mb._soe2_parented = True

    def open_path(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(path)                           # (the folder in Explorer)
            else:
                webbrowser.open("file://" + str(path))
        except Exception as e:
            self._say(f"Couldn't open {path}: {e}", 8)



    def relook(self):
        from .style import relook
        from .hangwatch import step
        step("theme change: re-color every window")
        n, secs = relook(self.root, SETTINGS.get("theme"))
        step("theme change: theme cards")
        self._paint_look_cards()
        step("theme change: title bar")
        self.paint_titlebar()
        if getattr(self, "mg_win", None) is not None and self.ov_look() == "classic":
            # the overlay over the game is built again only in Classic - the one style that takes the app theme's
            # colors (2.112.4: the others keep their own, so closing and reopening every window over the game on
            # each swap was slow - and risky on Windows - for nothing)
            step("theme change: overlay rebuild")
            try:
                self.merged_set()
            except Exception:
                buglog.caught()
        step("theme change: done")
        if getattr(self, "shown_rec", None) is not None or hasattr(self, "detail"):
            try:
                self.show_detail(self.shown_rec)
            except Exception:
                buglog.caught()
        if hasattr(self, "update_limit_ui"):
            try:
                self.update_limit_ui()
            except Exception:
                buglog.caught()
        self.look_stats = (n, secs)             # (tests read it: how many widgets, how long)



    def paint_titlebar(self):
        """2.61.0: the app window's own (Windows) title bar in the theme's colors - Windows 11 takes any color,
        Windows 10 only dark or light. Elsewhere nothing happens."""
        from . import themes as _th
        from .winsys import set_titlebar
        cap, txt, edge = _th.window_colors()
        try:                                     # 2.112.2: only before the window first shows - forcing every
            if not self.root.winfo_ismapped():   # pending redraw here on each theme change could spin forever
                self.root.update_idletasks()     # (a page relaying itself out in a loop - see style.SbGuard)
        except tk.TclError:
            return
        self.titlebar_colors = (cap, txt, edge)
        set_titlebar(self.root, cap, txt, edge, dark=not _th.ST.theme.light)


    def sounds_off_new(self):
        """A new install starts quiet: the overlay's Sound switch (every helper's alert) and League Plan's Soft sound
        are off until you turn them on. Someone updating keeps what they had (only a fresh install comes here)."""
        SETTINGS.setdefault("helpers_sound", False)
        for key in ("breach_alert", "whispers"):
            c = SETTINGS.setdefault(key, {})
            if isinstance(c, dict):
                c.setdefault("sound", False)
        f = SETTINGS.setdefault("focus", {})
        if isinstance(f, dict):
            f.setdefault("pokes", {}).setdefault("sound", False)

    def restart_app(self):
        """Close and start again (2.0.0: for Appearance changes). Windows, lists and settings are saved first."""
        import subprocess
        self.save_window_place()                     # (saves settings.json too)
        try:
            from .updates import appimage
            if FROZEN:
                cmd = [appimage() or sys.executable, "--restarted"]
            else:
                cmd = [sys.executable, os.path.join(APP_DIR, "stashofexile2.py"), "--restarted"]
            flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0     # detached, own process group
            # 2.26.1: a fresh start of the one-file exe. Without this the new copy reused THIS copy's unpacked
            # folder (PyInstaller passes it on to child processes), which is deleted when this one closes - then
            # cv2 (Delirium / Ritual helpers) and the data files were gone: "No module named 'cv2'".
            env = clean_env()
            subprocess.Popen(cmd, close_fds=True, creationflags=flags, cwd=APP_DIR, env=env)
        except Exception as e:
            return self._say(f"Couldn't restart by itself ({e}); close and open the app to see the change.", 10)
        self.on_close()
















        # (2.98.3, feedback: One-key copy is gone - not a viable way to copy; Ctrl+Alt+C is)







    # ---------------- key bar, hotkeys
    def hdr_layout(self):
        """2.0 beta 7: there is no header any more (kept so older callers don't break)."""

    def refresh_total_header(self):
        self.update_total()

    HOTKEYS = [("Ctrl+Alt+C", "add the item under the mouse", "add"), ("C", "copy its name", "copy"),
               ("O", "open on the trade site", "trade"), ("Esc", "put away", "min")]

    def build_keybar(self, parent):
        """The bottom bar with the shortcuts drawn as little keys (click one to do the same thing). Owner pick
        (mockup A): muted - the page's own colors, "● Prices each copied item" (a mark and a word)."""
        P1 = C["panel"]
        kb = Plate(parent, 36, top=P1, mid=P1, low=P1, bottom=P1, edge=C["line"])
        kb.pack(fill="x")
        tk.Frame(parent, height=12, bg=C["bg"]).pack(fill="x", side="bottom")       # breathing room under the key bar
        self.keybar, self.key_texts = kb, {}
        x = 24
        self.key_dot = kb.create_text(x, 18, text="●", anchor="w", fill=C["green"], font=("Segoe UI", 9))
        x = kb.bbox(self.key_dot)[2] + 4
        self.key_state = kb.create_text(x, 18, text="Prices each copied item", anchor="w", fill=C["text"],
                                        font=("Segoe UI", 9))
        x = kb.bbox(self.key_state)[2] + 24
        keys_on_bar = []
        for cap, text, name in self.HOTKEYS:
            lb = tk.Label(kb, text=cap, bg=C["panel2"], fg=C["text"], font=(MONO, 9), padx=4, pady=0, bd=0,
                          highlightthickness=1, highlightbackground=C["line"],
                          cursor="hand2" if name != "add" else "arrow")
            wid = kb.create_window(x, 18, window=lb, anchor="w")
            kb.update_idletasks()
            x = kb.bbox(wid)[2] + 8
            t = kb.create_text(x, 18, text=text, anchor="w", fill=C["muted"], font=("Segoe UI", 9))
            self.key_texts[name] = t
            keys_on_bar.append((wid, t, kb.bbox(t)[2]))
            x = kb.bbox(t)[2] + 24
            if name != "add":
                act = {"copy": self.hk_copy, "trade": self.hk_trade, "min": self.hk_min}[name]
                lb.bind("<Button-1>", lambda e, f=act: f())
                kb.tag_bind(t, "<Button-1>", lambda e, f=act: f())
        self.upd_btn = ttk.Button(kb, text="Check for updates", command=self.check_updates)   # (Settings > General now)
        # 2.0 beta 21: what Bulk Pricing prices, where the update button used to be (muted, ⓘ: more on a click)
        self.key_upd = kb.create_text(1000, 18, text="Tablets, jewels, waystones & coins  ⓘ", anchor="e",
                                      fill=C["muted"], font=("Segoe UI", 9))
        kb.tag_bind(self.key_upd, "<Button-1>", lambda e: self.explain_scope())
        kb.tag_bind(self.key_upd, "<Enter>", lambda e: kb.config(cursor="hand2"))
        kb.tag_bind(self.key_upd, "<Leave>", lambda e: kb.config(cursor=""))
        self.key_end = x

        def place_scope(e):                                  # only where it fits next to the keys
            kb.coords(self.key_upd, e.width - 24, 18)
            box = kb.bbox(self.key_upd)
            fits = box is not None and e.width - 24 - (box[2] - box[0]) > self.key_end
            kb.itemconfigure(self.key_upd, state="normal" if fits else "hidden")
            for wid_, t_, right in keys_on_bar:               # D3: a key that doesn't fit is left off, not cut in half
                kb.itemconfigure(wid_, state="normal" if right <= e.width - 8 else "hidden")
                kb.itemconfigure(t_, state="normal" if right <= e.width - 8 else "hidden")
        kb.bind("<Configure>", place_scope, add="+")

    EMPTY_TEXT = "Nothing to price yet\nCopy items with Ctrl+Alt+C to add them."

    @property
    def empty_text(self):
        """The hint for an empty list."""
        return self.EMPTY_TEXT

    SCOPE_TEXT = ("Bulk Pricing prices tablets, jewels, waystones and coins. When the listings found don't back a "
                  "price up, it says Price manually: then press O on the item to check it on the trade site.")

    def explain_scope(self):
        self.info_card(self.SCOPE_TEXT, secs=40)

    # ---------------- data packs (Craft Helper, Campaign guide): checked on their own, once a day
    def packs_autocheck(self):
        """soe2/packcheck.py: after the start, then at most once in 24 hours, in the background. A long-running app
        looks at the clock every half hour and only fetches when a day is up."""
        try:
            self.root.after(packcheck.LOOK_MS, self.packs_autocheck)
        except tk.TclError:
            return
        if not packcheck.due() or getattr(self, "_packs_checking", False):
            return
        self._packs_checking = True
        from . import campaign as CP
        from . import crafthelper as CH
        self.run_bg(lambda: packcheck.run(lambda: CH.fetch_live(force=True), CP.fetch_live), self.packs_done)

    def packs_done(self, res):
        self._packs_checking = False
        save_json("settings.json", SETTINGS)
        try:
            if (res.get("craft") or ("",))[0] == "new" and hasattr(self, "mm_ch_kind"):
                from . import crafthelper as CH
                self.mm_ch_pick(CH.KINDS[self.mm_ch_kind]["label"])
            if (res.get("campaign") or ("",))[0] == "new" and hasattr(self, "camp_refresh"):
                self.camp_refresh()
        except Exception:
            buglog.caught()
        self.packs_status_refresh()

    def packs_status_refresh(self):
        """The one-line status of each pack follows the last check (updated in place, no redraw)."""
        from . import crafthelper as CH
        st = packcheck.state()
        for attr, text, tip in (("mm_ch_pack_lbl", CH.pack_line(st), ""),      # owner, 8 Dec 2026: no tip
                                ("tk_camp_pack", self.camp_pack_text(), packcheck.CAMP_TIP)):
            lab = getattr(self, attr, None)
            if lab is None:
                continue
            try:
                if lab.winfo_exists():
                    lab.config(text=text)
                    if getattr(lab, "_tip", None) is not None:
                        lab._tip.text = packcheck.tip(tip)
            except tk.TclError:
                pass

    # ---------------- updates
    def startup_update_check(self):
        """2.0 beta 7: Settings > Updates. Auto-update installs a newer version without asking; auto-check only
        tells you (a card with Update now). Both stay quiet when you are up to date or GitHub can't be reached.
        2.100.0: every start looks once (closing and reopening the app checks again) - with both switches off it only
        lights the update badge; the hourly look (feedback_page.quiet_update_check) carries on from there."""
        from .config import TEST_BUILD
        try:                                            # 3.3.0 owner: new game data, once a day, test builds too
            from . import datasync
            datasync.refresh()
        except Exception:
            buglog.caught()
        if TEST_BUILD:                                  # 3.3.0: a test build never updates itself
            return
        if SETTINGS.get("auto_update"):
            self.check_updates(mode="auto")
        elif SETTINGS.get("auto_check_updates"):
            self.check_updates(mode="silent")
        else:
            self.check_updates(mode="badge")

    def check_updates(self, mode="ask"):
        """mode: "ask" (the button: tells you the result, asks before downloading), "silent" (at start: only speaks up
        when there is a new version), "auto" (at start: downloads and installs a new version by itself)."""
        if getattr(self, "_upd_busy", False):
            return
        self._upd_busy = True
        self._upd_mode = mode
        self.upd_btn.config(state="disabled")
        if mode == "ask":
            self._say("Checking GitHub for a new version...", 15)

        def work():
            kind, data = latest_release()
            self.ui_q.put(("update", kind, data))
        threading.Thread(target=work, daemon=True).start()

    def _upd_done(self):
        self._upd_busy = False
        self.upd_btn.config(state="normal")

    def ev_update(self, kind, data):
        self._upd_done()
        if kind == "ok":                                    # 2.100.0: this check speaks for itself - no second card
            self._upd_told = data.get("tag_name")
        if kind == "ok" and hasattr(self, "upd_badge"):            # 2.48.0: the taskbar badge follows every check
            self.ev_update_badge(data.get("tag_name"))
        mode = getattr(self, "_upd_mode", "ask")
        if kind == "later":                                 # GitHub's rate limit: the next app start checks again
            if mode == "ask":
                self._say(UPDATE_LATER)
            return
        if mode == "badge":                                 # 2.100.0: start-up look with the switches off: badge only
            return
        if mode != "ask":                                   # automatic check at start: quiet unless there is news
            if kind != "ok" or not is_newer(data.get("tag_name", ""), APP_VERSION):
                self.status_text, self.status_until = ("Update check: " + (f"you have the newest version ({pretty_version()})."
                                                       if kind == "ok" or kind == "none" else "GitHub couldn't be reached.")), time.time() + 8
                return
            asset = pick_asset(data)
            tag = data.get("tag_name", "")
            if not asset:
                return
            if not has_checksum(asset):
                self.no_checksum_note(tag)
                return
            if mode == "auto":
                self.info_card(f"Updating to version {pretty_version(tag)} (auto-update is on in Settings). The app restarts "
                               "by itself when the download is done.", secs=60)
                self._download_update(asset, tag)
            else:
                self.info_card(f"Version {pretty_version(tag)} is available (you have {pretty_version()}).",
                               [("Update now", lambda: self.check_updates("ask")), ("Settings", lambda: self.shell.open("settings"))],
                               secs=120)
            return
        if kind != "ok":
            self.app_toast(data if kind == "none" else "Could not check for updates.\n" + data, "Check for updates",
                           kind="info" if kind == "none" else "warning")
            self._say(data if kind == "none" else "Update check failed.")
            return
        tag = data.get("tag_name", "")
        if not is_newer(tag, APP_VERSION):
            self.app_toast(f"You are up to date (version {pretty_version()}).", "Check for updates", kind="success")
            self._say("You have the newest version.")
            return
        asset = pick_asset(data)
        notes = plain_notes(data.get("body") or "")
        notes = (notes[:700] + " ...") if len(notes) > 700 else notes
        if not asset:
            messagebox.showinfo("Check for updates", f"Version {tag.lstrip('vV')} is out, but it has no download file attached yet.\n\n"
                                                    f"See https://github.com/{REPO}/releases")
            return
        mb = asset.get("size", 0) / 1048576
        if not has_checksum(asset):
            self.no_checksum_note(tag)
            return
        verify = "GitHub's checksum will be checked."
        from .updates import APPIMAGE_HOW, appimage
        how = ("The app will close, swap in the new version and start again. Your settings and data are kept."
               if FROZEN and sys.platform == "win32" else APPIMAGE_HOW if appimage()
               else "The file will be saved next to the app; you start it yourself.")
        if not messagebox.askyesno("Update available", f"Version {pretty_version(tag)} is available (you have {pretty_version()}).\n\n"
                                   + (f"What's new:\n{notes}\n\n" if notes else "") +
                                   f"Download {asset['name']} ({mb:.1f} MB) now?\n{verify}\n{how}"):
            self._say("Update skipped.")
            return
        self._download_update(asset, tag)

    def no_checksum_note(self, tag):
        """A release with no checksum: this update is skipped, the app runs on as it is."""
        url = f"https://github.com/{REPO}/releases"
        self.app_toast(f"Version {pretty_version(tag)} is out, but the app can't check its file, so it won't install it.",
                       "Check for updates", [("Open releases page", lambda: webbrowser.open(url))], secs=60, kind="warning")
        self._say("Update skipped: the new version has no checksum.")

    def _download_update(self, asset, tag=""):
        """2.125.5 (feedback: some players updated twice in a row): the version was picked when the update was
        offered - and the question could sit open while a newer version came out, so they got the older one, then
        were offered the newer one straight after. Now GitHub is asked again just before the download, and the newest
        version is the one fetched. Only one download at a time, and none once one is being installed."""
        if getattr(self, "_upd_installing", False) or getattr(self, "_upd_downloading", False):
            return
        self._upd_busy = self._upd_downloading = True
        self._upd_offer_tag = tag
        self.upd_btn.config(state="disabled")
        base = APP_DIR
        self._upd_splash_open()

        def work():
            use, use_tag = asset, tag
            try:
                kind, data = latest_release()
                if kind == "ok" and is_newer(data.get("tag_name", ""), use_tag or APP_VERSION):
                    newer = pick_asset(data)
                    if newer and has_checksum(newer):
                        use, use_tag = newer, data.get("tag_name", "")
            except Exception:
                buglog.caught()
            from .updates import appimage_dest
            dest = appimage_dest() or os.path.join(base, ("StashOfExile2_update.exe" if FROZEN and sys.platform == "win32"
                                                          else use["name"]))

            last = [-1]

            def prog(got, total):
                pct = got * 100 // total if total else 0
                self.status_text = f"Downloading the update... {pct}%"
                self.status_until = time.time() + 5
                if pct != last[0]:                         # (the splash's bar: once per percent)
                    last[0] = pct
                    self.ui_q.put(("update_progress", pct))
            ok, msg, verified = download_asset(use, dest, prog)
            self.ui_q.put(("update_downloaded", ok, msg, dest, verified, use_tag if use_tag != tag else ""))
        threading.Thread(target=work, daemon=True).start()

    # ---------------- 2.31.0: the community Mod book (communitymods.py)
    def cm_start(self):
        from . import communitymods as CM
        from . import board as BRD
        if not BRD.configured():
            self.root.after(CM.EVERY * 1000, self.cm_start)       # the board may get switched on later
            return
        from . import features as FEAT
        if not self.cm_asked():
            # 2.131.1 (bug): never over the quick start, What's new or Setup - asked once Setup is answered (the
            # start-up Setup asks it next itself: setup_then_ask)
            if FEAT.asked() in ("done", "never") and not self._qs_open() and getattr(self, "feat_win", None) is None:
                if not self.drawer_defer(self.cm_ask):    # (drawer build: put away - asked at the next show;
                    self.cm_ask()                         # the hourly sharing below starts either way)
        elif self.cm_sharing() and FEAT.asked() in ("done", "never"):
            if not self.drawer_defer(self.cm_name_ask):
                self.cm_name_ask()                        # 2.125.8: sharing, but no name yet - asked once
        self.root.after(60000, self.cm_tick)

    def _qs_open(self):
        w = getattr(self, "_whatsnew", None)
        try:
            return bool(w is not None and w.winfo_exists() and getattr(self, "qs_body", None) is not None
                        and self.qs_body.winfo_exists())
        except tk.TclError:
            return False

    # ---------------- 2.125.8: a community name, asked once
    def cm_name_ask(self, force=False):
        """2.125.8 (feedback: nobody else's times on the Leaderboards - every board said Players 1): sharing alone
        sent no times; they also need a community name, which was only asked when you posted on Money Makers or
        flicked Share my times. Players who share are asked once for one (No thanks is never asked again).
        -> the window, or None."""
        from . import board as BRD
        if not BRD.configured() or BRD.signed_in() or not self.cm_sharing():
            return None
        if SETTINGS.get("lb_name_asked") and not force:
            return None
        old = getattr(self, "cm_name_win", None)
        if old is not None and old.winfo_exists():
            old.lift()
            return old
        SETTINGS["lb_name_asked"] = True
        save_json("settings.json", SETTINGS)
        P2 = C["panel2"]
        w = self.cm_name_win = tk.Toplevel(self.root, bg=P2)
        w.title("Your community name")
        qs = getattr(self, "_whatsnew", None) if self._qs_open() else None
        w.transient(qs or self.root)                      # (over the quick start when it asks)
        if qs is not None:
            try:
                w.attributes("-topmost", True)
            except tk.TclError:
                pass
        w.resizable(False, False)
        box = tk.Frame(w, bg=P2, padx=16, pady=16)
        box.pack(fill="both", expand=True)
        tk.Label(box, text="Pick a community name?", bg=P2, fg=C["text"], font=("Segoe UI", 12, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(box, text="You share with the community. With a name, your best map, boss and campaign times show "
                           "on the Leaderboards next to everyone else's - and you can post strats on Farming Strategies.",
                 bg=P2, fg=C["text"], justify="left", wraplength=460, anchor="w").pack(fill="x", pady=(8, 4))
        from .privacy import NAME_RULE, NAME_TIP
        rr = tk.Frame(box, bg=P2)
        rr.pack(fill="x", pady=(0, 8))
        tk.Label(rr, text=NAME_RULE, bg=P2, fg=C["accent"], justify="left", wraplength=440,
                 anchor="w").pack(side="left", fill="x", expand=True)
        ti = tk.Label(rr, text="ⓘ", bg=P2, fg=C["muted"], cursor="question_arrow")
        ti.pack(side="left", anchor="n", padx=(4, 0))
        Tooltip(ti, NAME_TIP)
        var = tk.StringVar()
        ent = fieldmark.nolinks(ttk.Entry(box, textvariable=var, width=28))
        ent.pack(anchor="w")
        msg = tk.Label(box, text="", bg=P2, fg=C["red"], anchor="w", justify="left", wraplength=460)
        msg.pack(fill="x", pady=(4, 8))
        row = tk.Frame(box, bg=P2)
        row.pack(fill="x")

        def join():
            if not fieldmark.ok(ent):                   # owner, 9 Dec: no links in a name
                return None
            name = var.get().strip()
            if not name:
                return msg.config(text="Type a name first.")
            ok, d = BRD.join(name)
            if not ok:
                return msg.config(text=str(d))
            try:
                self.mm_account_paint()
            except Exception:
                buglog.caught()
            w.destroy()
            self.cm_name_win = None
            self._say(f"You're on the board as {d.get('name', name)} - your times go up within a few minutes.", 8)
            try:
                self.lb_send(force=True)
            except Exception:
                buglog.caught()
            return None
        go = ttk.Button(row, text="Use this name", style="Primary.TButton", command=join, state="disabled")
        go.pack(side="right")
        var.trace_add("write", lambda *_a: go.config(state="normal" if var.get().strip() else "disabled"))
        ent.bind("<Return>", lambda _e: join())
        ttk.Button(row, text="No thanks", command=lambda: (w.destroy(), setattr(self, "cm_name_win", None))).pack(
            side="right", padx=(0, 8))
        w.protocol("WM_DELETE_WINDOW", lambda: (w.destroy(), setattr(self, "cm_name_win", None)))
        try:
            from .style import center_over
            center_over(w, qs or self.dlg_parent())       # (the app hidden: the middle of the screen)
            if qs is None:
                self.popup_over_app(w)                    # 2.131.1: never lost behind the app
            w.lift()
            ent.focus_set()
        except tk.TclError:
            pass
        return w

    # 2.69.1: sharing is opt-in - the first run asks; nothing is sent until you say yes
    def cm_sharing(self):
        from . import communitymods as CM
        return CM.sharing()

    def cm_asked(self):
        return bool(SETTINGS.get("share_asked"))

    def cm_set_sharing(self, on, say=True):
        # 3.3.0: off only stops sending. Times already on the board stay; Leave and delete my data removes them.
        from . import communitymods as CM
        if bool(SETTINGS.get("share_prices")) != bool(on):
            CM.drop_waiting()                            # d11: nothing collected before this click is ever sent
        SETTINGS["share_prices"] = bool(on)
        SETTINGS["share_asked"] = True
        save_json("settings.json", SETTINGS)
        if hasattr(self, "cm_share_var"):
            self.cm_share_var.set(bool(on))
        w = getattr(self, "cm_ask_win", None)
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass
            self.cm_ask_win = None
        if say:
            self._say(CM.ON_SAY if on else CM.OFF_SAY, 6)

    def cm_opt_out(self):
        self.cm_set_sharing(False)

    def cm_ask(self, then=None, info=False):
        """The first-run question (and the one before an upload while sharing is off). A small window in the middle
        of the app; closing it without an answer asks again next time - and shares nothing. then(on) runs after an
        answer. 2.89.2: it says what each thing sent is, what it's for and where it goes (communitymods.DETAILS);
        info=True is the same page from Settings ("What's shared?"), with just a Close."""
        from . import communitymods as CM
        old = getattr(self, "cm_ask_win", None)
        if old is not None and old.winfo_exists():
            old.lift()
            return old
        P2 = C["panel2"]
        w = self.cm_ask_win = tk.Toplevel(self.root, bg=P2)
        w.title("Community data sharing")
        w.transient(self.root)
        w.resizable(False, False)
        box = tk.Frame(w, bg=P2, padx=16, pady=16)
        box.pack(fill="both", expand=True)
        tk.Label(box, text="What's shared, and why" if info else CM.SHARE_TITLE, bg=P2,
                 fg=C["text"], font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x")
        # 3.3.0 owner: the same words, made to scan - each block leads with its point in bold, color by meaning
        def rich(parent, text, lead_color, bg, lead_end=None):
            """A wrapped paragraph whose first sentence (or text up to lead_end) is bold in lead_color."""
            cut = (text.index(lead_end) + len(lead_end)) if lead_end and lead_end in text else text.find(". ") + 1
            t = fieldmark.shown(tk.Text(parent, bg=bg, fg=C["text"], relief="flat", wrap="word", width=74, height=1,
                                        highlightthickness=0, font=("Segoe UI", 9), cursor="arrow", padx=0, pady=0))
            t.tag_configure("lead", foreground=lead_color, font=("Segoe UI", 9, "bold"))
            t.insert("end", text[:cut], "lead")
            t.insert("end", text[cut:])
            t.config(state="disabled")

            def fit(_e=None):
                try:
                    t.config(height=max(1, int(t.count("1.0", "end", "displaylines")[0])))
                except (tk.TclError, TypeError):
                    pass
            t.bind("<Configure>", fit)
            t.after_idle(fit)
            return t
        promise = tk.Frame(box, bg=P2, highlightthickness=1, highlightbackground=C["green"], padx=8, pady=8)
        promise.pack(fill="x", pady=(8, 8))
        rich(promise, "It's off until you turn it on, and you get everyone's ratings and map ranks either way. "
             "It is never sold or used for ads.", C["green"],
             P2).pack(fill="x")
        g = tk.Frame(box, bg=P2)
        g.pack(fill="x")
        for c, h in enumerate(("WHAT", "WHAT EXACTLY", "WHAT IT'S FOR")):
            tk.Label(g, text=h, bg=P2, fg=C["muted"], font=("Segoe UI", 9, "bold"), anchor="w").grid(
                row=0, column=c, sticky="w", padx=(8, 12), pady=(0, 2))
        for r, (what, exact, why) in enumerate(CM.DETAILS, start=1):
            rb = C["odd"] if r % 2 else P2                   # striped rows: the eye keeps its line
            for c, (t, wl, col, fn) in enumerate(((what, 150, C["text"], ("Segoe UI", 9, "bold")),
                                                  (exact, 190, C["muted"], ("Segoe UI", 9)),
                                                  (why, 170, C["accent"], ("Segoe UI", 9)))):
                tk.Label(g, text=t, bg=rb, fg=col, font=fn, justify="left", wraplength=wl, anchor="nw",
                         padx=8, pady=4).grid(row=r, column=c, sticky="nsew")
        self.cm_ask_rows = len(CM.DETAILS)
        rich(box, CM.WHERE, C["text"], P2).pack(fill="x", pady=(8, 0))
        never = tk.Frame(box, bg=P2, highlightthickness=1, highlightbackground=C["red"], padx=8, pady=8)
        never.pack(fill="x", pady=(8, 0))
        rich(never, CM.NEVER, C["red"], P2).pack(fill="x")
        tk.Label(box, text="Change it any time: Settings › Privacy & community.", bg=P2, fg=C["muted"],
                 justify="left", wraplength=520, anchor="w").pack(fill="x", pady=(8, 16))
        row = tk.Frame(box, bg=P2)
        row.pack(fill="x")

        def answer(on):
            self.cm_set_sharing(on)
            if then:
                then(on)
            if on:                                       # 2.125.8: then a name, so your times can show
                self.root.after(300, self.cm_name_ask)
        if info:
            ttk.Button(row, text="Close", command=lambda: (w.destroy(), setattr(self, "cm_ask_win", None))).pack(
                side="right")
        else:
            ttk.Button(row, text="Share", style="Primary.TButton", command=lambda: answer(True)).pack(side="right")
            ttk.Button(row, text="No thanks", command=lambda: answer(False)).pack(side="right", padx=(0, 8))
        w.protocol("WM_DELETE_WINDOW", lambda: (w.destroy(), setattr(self, "cm_ask_win", None)))
        try:
            from .style import center_over
            center_over(w, self.dlg_parent())             # (the app hidden: the middle of the screen)
            self.popup_over_app(w)                        # 2.131.1: never lost behind the app
            w.lift()
        except tk.TclError:
            pass
        return w

    # ---------------- 2.137.0: Error reports (errorreports.py) - opt-in, its own switch, asked once
    def er_set(self, on, say=True):
        from . import errorreports as ER
        ER.set_on(on)
        if hasattr(self, "er_var"):
            self.er_var.set(ER.on())
        w = getattr(self, "er_ask_win", None)
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass
            self.er_ask_win = None
        if say:
            self._say(ER.ON_SAY if on else ER.OFF_SAY, 6)
        if on:
            self.root.after(5000, self.er_tick_once)

    def er_start(self):
        """At start: ask once (never over Setup), then send hourly while on."""
        from . import errorreports as ER
        from . import features as FEAT
        if not ER.asked() and FEAT.asked() in ("done", "never") and not self._qs_open() and \
                getattr(self, "feat_win", None) is None:
            if not self.drawer_defer(self.er_ask):        # (drawer build: put away - asked at the next show)
                self.er_ask()
        self.root.after(60000, self.er_tick)

    def er_tick(self):
        from . import errorreports as ER
        self.er_tick_once()
        self.root.after(ER.EVERY * 1000, self.er_tick)

    def er_tick_once(self):
        from . import errorreports as ER
        if ER.on() or ER.admin():
            threading.Thread(target=self._er_work, daemon=True).start()

    def _er_work(self):
        from . import errorreports as ER
        try:
            ER.send()
        except Exception:
            buglog.caught()
        try:
            n = ER.fetch_pool()                          # board admins: everyone's, to this PC only (once a day)
            if n:
                self.ui_q.put(("er_pooled", n))
        except Exception:
            buglog.caught()

    def ev_er_pooled(self, n):
        """2.137.0 (feedback: ask the admin first): the admin is told - nothing is fixed by itself."""
        self._say(f"Error reports: {n} new kind{'' if n == 1 else 's'} since the last look. They're in "
                  f"error_reports.json in your data folder - ask Claude to go through them.", 15)

    def er_ask(self, info=False):
        """The question (asked once - a no is final), or with info=True what's sent, word for word (Settings)."""
        from . import errorreports as ER
        old = getattr(self, "er_ask_win", None)
        try:
            if old is not None and old.winfo_exists():
                old.lift()
                return old
        except tk.TclError:
            pass
        P2 = C["panel2"]
        w = self.er_ask_win = tk.Toplevel(self.root, bg=P2)
        w.title(ER.NAME)
        w.transient(self.root)
        w.resizable(False, False)
        box = tk.Frame(w, bg=P2, padx=16, pady=16)
        box.pack(fill="both", expand=True)
        tk.Label(box, text="What error reports send" if info else "Send error reports?", bg=P2, fg=C["text"],
                 font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(box, text=ER.WHAT, bg=P2, fg=C["text"], justify="left", wraplength=520, anchor="w").pack(
            fill="x", pady=(8, 8))
        g = tk.Frame(box, bg=P2)
        g.pack(fill="x")
        for r, (what, exact) in enumerate(ER.DETAILS):            # FINAL_LINES_V2 item 2: one fact per line
            tk.Label(g, text=what + ":", bg=P2, fg=C["text"], font=("Segoe UI", 9, "bold"), justify="left",
                     anchor="nw").grid(row=r, column=0, sticky="nw", padx=(0, 8), pady=2)
            tk.Label(g, text=exact, bg=P2, fg=C["muted"], font=("Segoe UI", 9), justify="left", wraplength=400,
                     anchor="nw").grid(row=r, column=1, sticky="nw", pady=2)
        tk.Label(box, text=ER.NEVER, bg=P2, fg=C["muted"], justify="left", wraplength=520, anchor="w").pack(
            fill="x", pady=(8, 8))
        if info:
            tk.Label(box, text="The next send, word for word:", bg=P2, fg=C["text"], font=("Segoe UI", 9, "bold"),
                     anchor="w").pack(fill="x")
            txt = fieldmark.shown(
                tk.Text(box, height=8, width=70, bg=C["panel"], fg=C["text"], font=("Consolas", 9), wrap="none",
                        relief="flat"))
            txt.insert("1.0", ER.preview())
            txt.config(state="disabled")
            txt.pack(fill="x", pady=(2, 12))
            self.er_preview_txt = txt
        row = tk.Frame(box, bg=P2)
        row.pack(fill="x")
        if info:
            ttk.Button(row, text="Close", command=lambda: (w.destroy(), setattr(self, "er_ask_win", None))).pack(
                side="right")
        else:
            ttk.Button(row, text="Send reports", style="Primary.TButton", command=lambda: self.er_set(True)).pack(
                side="right")
            ttk.Button(row, text="No thanks", command=lambda: self.er_set(False)).pack(side="right", padx=(0, 8))
        w.protocol("WM_DELETE_WINDOW", lambda: (w.destroy(), setattr(self, "er_ask_win", None)))
        try:
            from .style import center_over
            center_over(w, self.dlg_parent())             # (the app hidden: the middle of the screen)
            self.popup_over_app(w)
            w.lift()
        except tk.TclError:
            pass
        return w

    def cm_need_sharing(self, then):
        """Before anything goes up to the community board: sharing must be on. -> True when it is (run it now);
        otherwise asks, and then(…) runs if you say Share."""
        if self.cm_sharing():
            return True
        if self.cm_asked():                              # 2.98.5: you said no - never asked again; just say where it is
            self._say("Community data sharing is off - nothing was sent. Settings › Privacy & community turns it on.", 8)
            return False
        self.cm_ask(lambda on: on and then())
        return False

    def cm_tick(self):
        from . import communitymods as CM
        threading.Thread(target=self._cm_work, daemon=True).start()
        try:
            self.lb_send()                               # 2.86.0: your best times to the leaderboards (opt-in)
        except Exception:
            self.log_error("leaderboards")
        self.root.after(CM.EVERY * 1000, self.cm_tick)

    def _cm_work(self):
        from . import communitymods as CM
        try:
            res = CM.sync(MARKET, dict(RULES))
        except Exception:
            res = None
        if res and res[1][0]:
            self.ui_q.put(("cm_synced",))

    def ev_cm_synced(self):
        MARKET.refresh_learned()                     # the shared ratings join what the Mod book knows
        try:
            self.refresh_all()
            self.refresh_rules()
        except Exception:
            buglog.caught()

    def cm_share_changed(self):
        self.cm_set_sharing(bool(self.cm_share_var.get()), say=False)

    def _upd_splash_open(self):
        """3.3.0 owner: while the update downloads and installs, the app steps aside for the splash, with a bar.
        (Windows app only - elsewhere the file is saved for you to start.)"""
        if not (FROZEN and sys.platform == "win32"):
            return
        try:
            from .splash import Splash
            self.save_window_place()
            self._upd_splash = sp = Splash(self.root, ICON_B64, pretty_version(), SETTINGS.get("league") or "")
            sp.keep_open()
            sp.progress(0, "Downloading the update…")
            self.root.withdraw()
        except Exception:
            buglog.caught()
            self._upd_splash = None

    def _upd_splash_close(self):
        sp = getattr(self, "_upd_splash", None)
        self._upd_splash = None
        if sp is not None:
            sp.close(fade=False)
            try:
                self.app_show(focus=True, why="restore")      # the one way forward keeps the Drawer or Full window shape
            except tk.TclError:
                buglog.caught()

    def ev_update_progress(self, pct):
        sp = getattr(self, "_upd_splash", None)
        if sp is not None:
            sp.progress(pct / 100, f"Downloading the update… {pct}%")

    def ev_update_downloaded(self, ok, msg, dest, verified, newer=""):
        self._upd_downloading = False
        if not ok:
            self._upd_splash_close()
        elif getattr(self, "_upd_splash", None) is not None:
            self._upd_splash.progress(1.0, "Installing the update…")
        if newer:
            self._say(f"Version {pretty_version(newer)} came out meanwhile - installing that one instead.", 10)
        if ok and FROZEN and sys.platform == "win32":     # (2.125.5: still busy - it's being installed)
            self._upd_installing = True
        else:
            self._upd_done()
        if not ok and NO_CHECKSUM in msg:
            self.no_checksum_note(newer or getattr(self, "_upd_offer_tag", ""))
            return
        if not ok and getattr(self, "_upd_mode", "ask") == "auto":
            self.info_card("Auto-update: the download failed, nothing was changed. " + msg, secs=60)
            return
        if not ok:
            messagebox.showerror("Update", msg)
            self._say("Update failed - nothing was changed.")
            return
        from .updates import appimage
        if appimage():
            self._upd_swap_appimage(dest, appimage())
            return
        if not (FROZEN and sys.platform == "win32"):
            messagebox.showinfo("Update", f"Downloaded to:\n{dest}\n\nClose this program and start that file to use the new version.")
            return
        self.save_window_place()
        self._upd_start_new(dest, sys.executable, 0)

    def _upd_swap_appimage(self, new, image):
        """A117: the AppImage update renames the checked download over the .AppImage file, then asks to restart.
        The running copy keeps working from its own mount until it closes."""
        from .core.appimage import install
        from .updates import APPIMAGE_DONE, APPIMAGE_FAILED
        why = install(new, image)
        name = os.path.basename(image)
        if why:
            messagebox.showerror("Update", APPIMAGE_FAILED.format(new=new, file=name, why=why))
            self._say("Update failed - nothing was changed.")
            return
        if messagebox.askyesno("Update", APPIMAGE_DONE.format(file=name)):
            self.restart_app()

    UPD_TRIES = 40                                   # x 0.5 s

    def _upd_start_new(self, dest, old, n):
        """2.29.1: the new exe does the swap itself (no .bat, no console windows) - see updates.finish_update.
        2.125.2 (feedback screenshot: [WinError 32], file in use by another process): a file just downloaded is
        often still held by the virus scanner for a few seconds - tried again every 0.5 s for up to 20 s before
        giving up."""
        import subprocess
        try:
            subprocess.Popen([dest, "--finish-update", old], close_fds=True, env=clean_env())
        except OSError as e:
            busy = getattr(e, "winerror", None) in (5, 32, 33, 225) or isinstance(e, PermissionError)
            if busy and n < self.UPD_TRIES:
                if n == 0:
                    self._say("Installing the update - waiting for Windows to finish checking the file…")
                self.root.after(500, lambda: self._upd_start_new(dest, old, n + 1))
                return
            self._upd_installing = False
            self._upd_done()
            self._upd_splash_close()
            messagebox.showerror("Update", f"The new version was downloaded to:\n{dest}\n\nbut could not be installed automatically ({e}).\n"
                                           "Close this program and replace the old file with it yourself.")
            return
        except Exception as e:
            self._upd_installing = False
            self._upd_done()
            self._upd_splash_close()
            messagebox.showerror("Update", f"The new version was downloaded to:\n{dest}\n\nbut could not be installed automatically ({e}).\n"
                                           "Close this program and replace the old file with it yourself.")
            return
        self.on_close()
        os._exit(0)                                  # 2.26.3: really gone (no thread left keeping the exe in use)

    def bind_hotkeys(self):
        """C, O and Esc work only while THIS window is focused (the game uses those keys too).
        Ctrl+Alt+C is the one global one: it's the game's copy that the clipboard watcher listens for."""
        r = self.root
        for seq, fn, needs_text_ok in (("c", self.hk_copy, False), ("C", self.hk_copy, False), ("o", self.hk_trade, False),
                                       ("O", self.hk_trade, False), ("Escape", self.hk_esc, False)):
            r.bind_all(f"<KeyPress-{seq}>", lambda e, f=fn, ok=needs_text_ok: self.on_hotkey(e, f, ok))   # every window
        for seq, act in (("<Control-a>", "all"), ("<Control-A>", "all"), ("<Control-z>", "undo"),
                         ("<Control-Z>", "undo"), ("<KeyPress-Delete>", "delete")):
            r.bind_all(seq, lambda e, a=act: self.on_list_key(a))

    def on_list_key(self, action):
        """Ctrl+A, Ctrl+Z and Del act on the list in the window in front - not while you type in a box (there they
        keep their usual job). 2.4.0: every window's lists, not only Price checks (listkeys.py)."""
        if callable(action):                                   # (older callers passed the function itself)
            action = {self.hk_select_all: "all", self.undo_mark: "undo", self.hk_clear: "delete"}.get(action, "")
        try:
            cls = self.root.focus_get().winfo_class()
        except Exception:
            cls = ""
        if cls in ("TEntry", "Entry", "TSpinbox", "Spinbox", "TCombobox", "Text"):
            return None
        # 3.3.0 owner: Del did nothing on Favorites. Keys went to the page in front, by name, and Favorites now
        # lives inside Price Checks. They go to the list that has the keyboard first, whatever page it sits on.
        if cls == "Treeview" and self.list_key_on(self.root.focus_get(), action):
            return "break"
        if self._on_checks():
            {"all": self.hk_select_all, "undo": self.undo_mark, "delete": self.hk_clear}[action]()
            return "break"
        sh = getattr(self, "shell", None)
        if sh is not None and sh.active and self.list_key(sh.active, action):
            return "break"
        return None

    def hk_select_all(self):
        kids = self.tree.get_children()
        if kids:
            self.tree.selection_set(kids)
            self.tree.focus(kids[0])

    def hk_clear(self):
        self.remove_selected()                    # 2.0 beta 19: Del deletes the selected items (Clear list empties it)

    def on_hotkey(self, e, fn, even_when_typing):
        if hotkey_blocked(e.state):                                      # Ctrl / Alt held: not ours (Ctrl+C etc.)
            return
        typing = ("TEntry", "Entry", "TSpinbox", "Spinbox", "TCombobox", "Text")
        classes = []
        for get in (lambda: e.widget, self.root.focus_get):          # 2.10.0: the key's own box counts too, and
            try:                                                      # "don't know" never swallows a typed letter
                classes.append(get().winfo_class())
            except Exception:
                classes.append(None)
        if classes[1] is None:
            return                                                       # 3.4.0: the app hasn't the keyboard
        if not even_when_typing and (None in classes or any(c in typing for c in classes)):
            return                                                       # you're typing in a box
        fn()
        return "break"

    def hk_esc(self):
        """Esc: 2.55.1 - first closes an item box (Price checks / Insights), else minimizes as before (drawer build:
        the Drawer is put away)."""
        if not self.ins_preview_dismiss():
            if self.drawer_eff() == "drawer":
                self.drawer_put_away("esc")
            else:
                self.hk_min()

    def hk_copy(self):
        sel = self.tree.selection() if self._on_checks() else ()
        if len(sel) >= 1 and int(sel[0]) in self.records:
            self.copy_name(self.records[int(sel[0])], True)
        else:
            self.status_text, self.status_until = "Select an item first, then press C to copy its name.", time.time() + 5

    def hk_trade(self):
        if self._on_checks() and self.tree.selection():
            self.open_trade()
        else:
            self.status_text, self.status_until = "Select an item first, then press O to open its search on the trade site.", time.time() + 5

    def hk_min(self):
        if self.drawer_eff() == "drawer":         # drawer build: the Drawer is put away (drawer_page.py)
            return self.drawer_put_away("min")
        self.min_ok_until = time.time() + 3       # YOU asked for it: on_unmap lets it go through
        self.root.iconify()                       # goes to the system tray when that is available (see on_unmap)

    # ---------------- settings handlers
    def on_league(self, _e=None):
        old = SETTINGS.get("league")
        SETTINGS["league_picked"] = True                   # a pick in the league box: it stays until the player changes it
        self.league_changed(self.league_var.get())
        self.league_moved_note(old, SETTINGS.get("league"))

    def league_moved_note(self, old, new):
        """The league changed, by the player or by itself."""
        # 3.0.7 (GGG policy): a league change searches nothing by itself - say where the prices are from.
        # 3.4.1 owner: no button that searches every item; each item's Search again is one press for one item.
        if old and new and old != new and any(r.get("state") == "done" for r in self.records.values()):
            self.notes_set("league", f"Prices are from {old}")
        elif old == new or not old:
            self.notes_set("league")

    def league_changed(self, new):
        """Switch the market memory to `new`. Prices never mix between leagues; on a new league the list of
        valuable mods is carried over (after one yes/no)."""
        old = SETTINGS.get("market_league") or SETTINGS.get("league")
        SETTINGS["league"] = new
        from .core import leagues as LG
        if LG.is_new_league(new, SETTINGS.get("league_newest")):   # the leaderboards' league start; never Standard
            SETTINGS.setdefault("league_since", {}).setdefault(new, int(time.time()))
        if old and old != new:
            # 3.4.1 owner (Finish Line 2: after Standard the league couldn't be changed at all): no question box -
            # it could open behind the game or the Drawer and hold every later pick. A league the app has no data
            # for keeps what was learned about valuable mods; prices always start fresh.
            carry = MARKET.has_data(old) and not MARKET.has_data(new)
            if carry:
                n = MARKET.snapshot_league(old)
                self.status_text, self.status_until = f"New league: kept {n} valuable mods from {old}; prices start fresh.", time.time() + 12
        SETTINGS["market_league"] = new
        MARKET.refresh_learned()
        save_json("settings.json", SETTINGS)




    def league_link(self, parent, bg):
        """2.59.0: the league, shown with a link to Settings › General where it is set (one home for it)."""
        lbl = tk.Label(parent, textvariable=self.league_var, bg=bg, fg=C["accent"], cursor="hand2",
                       font=("Segoe UI", 10, "underline"))
        lbl.bind("<Button-1>", lambda e: (self.close_whatsnew() if getattr(self, "_whatsnew", None) else None,
                                          self.settings_open("General", "league")))
        return lbl

    def ev_rate_stop(self, msg):
        """3.0.7: the trade site said 429 - the searches stopped (paused); a new Search after the wait goes on. The
        limit line counts the wait down (update_limit_ui)."""
        self.status_text, self.status_until = rate_blocked_text() or msg, time.time() + 30
        self.stop_queue()                                        # waiting items go back to Not priced
        self.toggle_pause(set_to=True)
        self.engine.rate_stopped = True

    def queue_new(self, rid):
        """A copy's press: its one search. While stopped by a 429, the item says Not priced."""
        if getattr(self.engine, "rate_stopped", False):
            self.records[rid]["state"] = "idle"
            if self.tree.exists(str(rid)):
                self.update_row(rid)
            return
        self.engine.add(1, "resolve", rid)

    def stop_queue(self):
        """Every waiting item goes back to Not priced; each searches again with its own press."""
        for rid in self.engine.drain():
            rec = self.records.get(rid)
            if rec and rec.get("state") == "queued":             # the search already sent finishes
                rec["state"] = "idle"
                self.update_row(rid)
        self.batch_ids.clear()

    def toggle_pause(self, set_to=None):
        """Stop: the waiting items go back to Not priced."""
        if set_to is None:
            self.stop_queue()
            if not self.engine.rate_stopped:                         # a 429's stop stays until a Search
                self.engine.paused = False
            said = rate_blocked_text() or "Stopped: waiting items say Not priced, new copies and Search still price."
            self.status_text, self.status_until = said, time.time() + 8
            return
        self.engine.paused = set_to
        if not self.engine.paused:
            self.engine.rate_stopped = False
        self.pause_btn.config(text="⏹ Stop")
        if getattr(self, "bk_tb", None) is not None:
            from .bulk_page import bk_flow
            bk_flow(self.bk_tb)
        kb = self.keybar
        kb.itemconfigure(self.key_state, text="Paused" if self.engine.paused else "Prices each copied item")
        kb.itemconfigure(self.key_dot, text="⏸" if self.engine.paused else "●",
                         fill=C["good"] if self.engine.paused else C["green"])

    # ---------------- rate limit display
    def limit_banner(self, parent, before):
        """2.103.3: the same "Staying under the trade site's limits" line as Bulk Pricing, on another page."""
        ban = tk.Label(parent, text="", anchor="w", padx=12, pady=2, font=("Segoe UI", 9), justify="left")
        self.limit_banners = getattr(self, "limit_banners", []) + [(ban, before)]
        return ban

    def trade_used_this_run(self):
        """True once this run of the app has searched the trade site; a wait left from the last run, or from the
        app's own start-up data download, is not shown."""
        since = getattr(self, "_run_started", None)
        if since is None:
            since = self._run_started = time.time()
        return any(t >= since for cls in ("search", "fetch", "exchange") for t in LIMITER.hits.get(cls, ()))

    def update_limit_ui(self):
        st = LIMITER.state()
        waiting = sum(1 for r in self.records.values() if r["state"] in ("queued", "pricing"))
        warn_look = ("#2e2514", C["good"])
        if st["blocked"] > 0:
            # rate limited: the wait counts down here; nothing is searched until the person presses Search again
            txt = ratewatch.blocked_text(mmss(math.ceil(st["blocked"]))) + "\n" + ratewatch.RL_WHY
            bg, fg = "#3a1a16", C["red"]
        elif getattr(self.engine, "rate_stopped", False):
            txt, (bg, fg) = ratewatch.RL_READY, warn_look
        elif self.engine.paused:                                 # only a 429 pauses
            txt, (bg, fg) = ratewatch.RL_READY, warn_look
        elif st["wait"] > 20:
            txt = (f"⏳  Staying under the trade site's limits - next check in {mmss(st['wait'])} ({st['why']}).  "
                   + (f"{waiting} queued." if waiting else ""))
            bg, fg = warn_look
        else:
            near = LIMITER.watch.notice(time.time())    # at 80% of a window the site reported: once per window
            txt, (bg, fg) = (ratewatch.near_text(near) if near else ""), warn_look
        for ban, before in [(self.banner, self.checks_area)] + list(getattr(self, "limit_banners", [])):
            try:                                   # 2.103.3 (feedback): Price Checks and Favorites show it too
                if txt:
                    ban.config(text=txt, bg=bg, fg=fg)
                    if not ban.winfo_manager():
                        ban.pack(fill="x", padx=8, pady=(0, 4), before=before)
                elif ban.winfo_manager():            # (not winfo_ismapped: a page that isn't open drops its line too)
                    ban.pack_forget()
            except tk.TclError:
                pass
        parts, worst = [], 0
        for cls in ("search", "fetch"):
            h, mx, per = max(LIMITER.usage(cls), key=lambda u: u[0] / u[1])
            worst = max(worst, h / mx)
            parts.append(f"{cls.title()} {h}/{mx} ({per_text(per)})")
        dot = C["red"] if (st["blocked"] > 0 or worst >= 0.8) else C["good"] if worst >= 0.5 else C["green"]
        pill = getattr(self, "limit_pill", None)
        if pill is not None:
            if st["blocked"] > 0:
                ptxt, pfg = f"● Trade site: paused {mmss(st['blocked'])}", C["red"]
            elif not self.trade_used_this_run():                 # i0502 #7: nothing until the first check
                ptxt, pfg = "", C["muted"]
            elif st["wait"] >= 2:
                ptxt, pfg = f"● Trade site: wait {mmss(st['wait'])}", C["good"]
            else:
                ptxt, pfg = "● Trade site: ready", C["green"]
            try:
                pill.config(text=ptxt, fg=pfg)
                self.limit_tip.text = ("How much of the trade site's limits the app has used (it stays well under "
                                       "them):\n" + "\n".join(parts) + "\nClick for the details.")
            except tk.TclError:
                pass
        self.limit_lbl.config(text="    ".join(p.split(" ", 1)[1] for p in parts) + "   ", fg=dot)

    # ---------------- exchange rates
    def rates_tick(self):
        """Every 30 s: show how fresh the rates are, and fetch new ones (in the background) when they're over an hour old."""
        try:
            lg = SETTINGS.get("league")
            age = RATES.age()
            stale = RATES.league != lg or age is None or age > 3600
            if lg and stale and not self._rates_busy and time.time() - RATES.attempt > 600:
                self._rates_busy = True
                threading.Thread(target=self._rates_worker, args=(lg, False), daemon=True).start()
            old = age is None or age > 7200
            self.rates_lbl.config(text=RATES.status_text() + "  ", fg=C["good"] if (old or RATES.error) else C["muted"])
            if self.rates_win and self.rates_win.winfo_exists():
                self.draw_rates()
        except Exception:
            self.log_error("exchange rates")
        finally:
            self.root.after(30000, self.rates_tick)
        from .pages import settings_backup              # i0516 owner: one copy of the settings a day; fails soft
        settings_backup.tick(self)

    def _rates_worker(self, league, force):
        try:
            RATES.ensure(league, force=force)
        finally:
            self._rates_busy = False
            self.ui_q.put(("rates_done",))       # 2.114.0 (P9: the status bar said "none yet" for up to 30 s after)

    def ev_rates_done(self):
        age = RATES.age()
        old = age is None or age > 7200
        self.rates_lbl.config(text=RATES.status_text() + "  ", fg=C["good"] if (old or RATES.error) else C["muted"])
        if self.rates_win and self.rates_win.winfo_exists():
            self.draw_rates()

    def on_rates_auto(self):
        SETTINGS["rates_auto"] = self.rates_auto_var.get()
        save_json("settings.json", SETTINGS)

    def open_rates(self, _e=None):
        """2.0 beta 7: Exchange rates is its own utility window."""
        self.shell.open("rates")

    def rates_status_dot(self):
        age = RATES.age()
        if not RATES.table:
            return False
        return "warn" if (RATES.error or age is None or age > 7200) else True

    def build_rates_window(self, win):
        self.rates_win = win
        # 2.4.0: tabs - Rates, Exchange Helper (2.92.0: Arbitrage removed; its flip check is under Exchange Helper)
        # 3.3.0 owner: the Stockpile lives here now; League Plan has a Stock up goal for it
        self.rates_view = SegBar(win, ["Rates", "Exchange Helper", "Stockpile"],
                                 command=lambda v: self.rates_show_page(),
                                 size=10, pad=(16, 4))
        self.rates_view.pack(anchor="w", padx=16, pady=(8, 0))
        if getattr(self, "shell", None) is not None:          # 2.64.0: its tabs are listed in the sidebar
            self.shell.register_tabs("rates", self.rates_view)
        self.rates_pages = {k: tk.Frame(win, bg=C["panel"]) for k in ("Rates", "Exchange Helper", "Stockpile")}
        from .style import ScrollArea as _SA
        ssa = _SA(self.rates_pages["Stockpile"], bg=C["panel"])
        ssa.pack(fill="both", expand=True)
        sp = tk.Frame(ssa.inner, bg=C["panel"], padx=16, pady=8)
        sp.pack(fill="both", expand=True)
        self._gp_stock(sp)
        self._gp_stock_rows()
        w = self.rates_pages["Rates"]
        w.pack(fill="both", expand=True)
        # UI overhaul: each currency a row with its picture (rates_view.py); search first, then the sort
        from .rates_view import RatesList
        self.rates_list = RatesList(w, self)
        self.rates_list.pack(fill="both", expand=True)
        top = tk.Frame(w, bg=C["panel"])                  # (the old status line: kept for its callers, not shown)
        self.rates_status = tk.Label(top, text="", bg=C["panel"], fg=C["text"], anchor="w", justify="left", wraplength=360)
        # (3.3.0 owner: no Refresh now - rates are read hourly on their own, never on a press: poe.ninja's limits)
        # (2.105.0, feedback: no "Check for new rates every hour" switch - they're always checked hourly)
        # ---- 2.2.0: what to post on the in-game Currency Exchange (2.4.0: its own tab, "Exchange Helper")
        from .style import ScrollArea
        hsa = ScrollArea(self.rates_pages["Exchange Helper"], bg=C["panel"])    # the page scrolls, so Compare a
        hsa.pack(fill="both", expand=True)                                       # currency gets its full height
        hp = hsa.inner
        exo, ex = chrome_section(hp, "Exchange Helper")
        exo.pack(fill="x", padx=16, pady=8)
        # UI overhaul: each currency with its picture; the market rate, then the three ratios to post as cards
        tk.Label(ex, text="Pick what you sell and what you want. It shows the ratio to post on the Currency Exchange.",
                 bg=C["panel2"], fg=C["muted"], anchor="w", justify="left", wraplength=560).pack(fill="x")
        er = tk.Frame(ex, bg=C["panel2"])
        er.pack(fill="x", pady=(12, 0))
        tk.Label(er, text="I sell", bg=C["panel2"], fg=C["text"], font=("Segoe UI", 10)).pack(side="left")
        self.ex_amt = tk.StringVar(value="10")
        fieldmark.nolinks(ttk.Entry(er, textvariable=self.ex_amt, width=7)).pack(side="left", padx=8)
        self.ex_have = tk.StringVar(value="Divine Orb")
        self.ex_want = tk.StringVar(value="Exalted Orb")
        self.ex_boxes, self.ex_pics = [], []
        from .rates_view import Icons
        self.ex_icons = Icons(self.root, lambda: self.draw_exchange(), size=28)
        for i, var in enumerate((self.ex_have, self.ex_want)):
            if i:
                swap = ttk.Button(er, text="⇄", width=3, command=self.ex_swap, style="Quiet.TButton")
                swap.pack(side="left", padx=8)
                Tooltip(swap, "Swap what you sell and what you want")
                tk.Label(er, text="for", bg=C["panel2"], fg=C["text"], font=("Segoe UI", 10)).pack(side="left",
                                                                                                padx=(0, 8))
            if not hasattr(self, "ex_blank"):               # (an empty picture keeps the size in pixels)
                self.ex_blank = tk.PhotoImage(master=self.root, width=28, height=28)
            pic = tk.Label(er, bg=C["panel2"], image=self.ex_blank, bd=0)
            pic.pack(side="left", padx=(0, 4))
            self.ex_pics.append(pic)
            cb = dropdown(er, var, [], width=22, on_pick=lambda _v: self.draw_exchange())
            cb.pack(side="left")
            self.ex_boxes.append(cb)
        flowify(er)                                         # D3: the pickers wrap at Drawer width
        self.ex_page = hp
        hp.bind("<Configure>", lambda e: e.widget is hp and self.ex_cards_layout(), add="+")
        self._drawer_look_hooks = getattr(self, "_drawer_look_hooks", []) + [lambda on: self.ex_cards_layout()]
        self.ex_market = tk.Label(ex, text="", bg=C["panel2"], fg=C["text"], font=(FONT_TITLE, 16), anchor="w")
        self.ex_market.pack(fill="x", pady=(16, 0))
        self.ex_back = tk.Label(ex, text="", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9), anchor="w")
        self.ex_back.pack(fill="x")
        self.ex_cards = tk.Frame(ex, bg=C["panel2"])
        self.ex_cards.pack(fill="x", pady=(12, 0))
        for c in range(3):
            self.ex_cards.columnconfigure(c, weight=1, uniform="ex")
        self.ex_out = tk.Label(ex, text="", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 10), anchor="w",
                               justify="left")
        self.ex_out.pack(fill="x", pady=(8, 0))
        tk.Label(ex, text="The Currency Exchange takes whole numbers only: these are the closest whole-number ratios to "
                          "the market. Rates are poe.ninja's and move during the day.",
                 bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                 wraplength=560).pack(fill="x", pady=(8, 0))
        self.ex_amt.trace_add("write", lambda *a: self.draw_exchange())
        cvo, conv = chrome_section(hp, "Convert")   # 2.105.0 (feedback): under Exchange Helper (was on Rates)
        cvo.pack(fill="x", padx=16, pady=8)
        row = tk.Frame(conv, bg=C["panel2"])
        row.pack(fill="x")
        tk.Label(row, text="What is", bg=C["panel2"], fg=C["muted"]).pack(side="left")
        sel = self.tree.selection() if hasattr(self, "tree") else ()
        start = ""
        if len(sel) == 1 and self.records.get(int(sel[0]), {}).get("est"):
            start = _num(self.records[int(sel[0])]["est"])
        self.conv_var = tk.StringVar(value=start or "8.5")
        fieldmark.nolinks(ttk.Entry(row, textvariable=self.conv_var, width=9)).pack(side="left", padx=8)
        tk.Label(row, text="divines worth in the other currencies?", bg=C["panel2"], fg=C["muted"]).pack(side="left")
        self.conv_out = tk.Label(conv, text="", bg=C["panel2"], fg=C["good"], font=("Segoe UI", 10, "bold"), anchor="w", justify="left",
                                 wraplength=580)
        self.conv_out.pack(fill="x", pady=(8, 0))
        self.conv_var.trace_add("write", lambda *a: self.draw_rates())
        cols = [("cur", "Currency", 200, "w"), ("worth", "In divines", 120, "e"), ("per", "1 divine buys", 120, "e"),
                ("vol", "Volume (div)", 110, "e")]
        rvp = Viewport(w)                                      # (the old table: kept for its callers, not shown)
        tv = ttk.Treeview(rvp.body, columns=[c[0] for c in cols], show="headings")
        for cid, title, width, anchor in cols:
            tv.heading(cid, text=title)
            tv.column(cid, width=width, anchor=anchor, stretch=(cid == "cur"))
        sortable(tv, {"cur": "word", "worth": "number", "per": "number", "vol": "number"})
        sb = ttk.Scrollbar(rvp.body, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(fill="both", expand=True)
        tv.tag_configure("odd", background=C["odd"])
        tv.tag_configure("thin", foreground=C["muted"])
        self.rates_tv = tv
        self._rates_sig = None                                # (a new table: draw it once)
        self.list_register("rates", tv)
        self.build_compare(hp)                                 # at the bottom of Exchange Helper
        self.draw_rates()

    def rates_show_page(self):
        pick = self.rates_view.get()
        for k, f in self.rates_pages.items():
            if k == pick:
                f.pack(fill="both", expand=True)
            else:
                f.pack_forget()
        if pick == "Stockpile":
            self._gp_stock_rows()

    def draw_rates(self):
        w = self.rates_win
        if not (w and w.winfo_exists()):
            return
        self.rates_status.config(text=RATES.status_text()
                                 + ("" if RATES.table else "\nNo rates yet - pick a league in Settings."))
        try:
            x = float(self.conv_var.get().replace(",", "."))
            eq = RATES.equivalents(x)
            txt = "   ".join(f"≈ {_amt(a)} {cur}" for cur, a in eq) or "no rates yet"
            opt = RATES.list_options(x) if eq else ""        # i0502 #27: no listing prices without rates
            self.conv_out.config(text=txt + (("\n" + opt) if opt else ""))
        except ValueError:
            self.conv_out.config(text="type a number of divines")
        self.draw_exchange()
        tv = self.rates_tv
        rows = sorted(((c, v) for c, v in RATES.table.items() if v), key=lambda cv: -(RATES.vol.get(cv[0], 0)))
        names = ((WPRICES.parts.get("Currency") or {}).get("names") or {}) if WPRICES.parts else {}
        from .ovrates import cur_name, fmt_worth                # 2.114.0: names, plain numbers
        out = []
        for i, (cur, v) in enumerate(rows[:120]):
            vol = RATES.vol.get(cur, 0)
            out.append((f"r{i}", dict(values=(cur_name(cur, names), fmt_worth(v),
                                              (f"{1 / v:,.0f}" if 1 / v >= 10 else _pf.sig(1 / v, 2)), f"{vol:,.0f}"),
                                      tags=("thin",) if vol < 5 else (("odd",) if i % 2 else ()))))
        # UI rule 22: a typed number only re-words the converter above - the table and the list are drawn again
        # only when the rates themselves changed
        sig = tuple((i, tuple(kw["values"]), tuple(kw["tags"])) for i, kw in out)
        if sig != getattr(self, "_rates_sig", None):
            self._rates_sig = sig
            tv_sync(tv, out)
            rl = getattr(self, "rates_list", None)
            if rl is not None:
                rl.paint()

    def ex_currencies(self):
        """[(display name, currency id)] most traded first, Divine Orb on top."""
        from .ovrates import cur_name                            # (2.114.0: one list of names)
        names = ((WPRICES.parts.get("Currency") or {}).get("names") or {}) if WPRICES.parts else {}
        ids = sorted((c for c, v in RATES.table.items() if v), key=lambda c: -(RATES.vol.get(c, 0)))
        first = [c for c in ("exalted", "chaos") if RATES.table.get(c)]       # the usual ones always on top
        out = [("Divine Orb", "divine")]
        for c in first + [c for c in ids if c not in first][:40]:
            if c != "divine":
                out.append((cur_name(c, names), c))
        return out

    def ex_swap(self):
        a, b = self.ex_have.get(), self.ex_want.get()
        self.ex_have.set(b)
        self.ex_want.set(a)
        self.draw_exchange()

    def draw_exchange(self):
        if not hasattr(self, "ex_out"):
            return
        from .rates import exchange_offers
        from .rates_view import picture_paths, url_for
        cur = self.ex_currencies()
        names = [n for n, _c in cur]
        for cb in self.ex_boxes:
            cb["values"] = names
        ids = dict(cur)
        if self.ex_want.get() not in ids:                    # (first time: Exalted Orb, or the most traded one)
            ex = next((n for n, c in cur if c == "exalted"), cur[1][0] if len(cur) > 1 else None)
            if ex:
                self.ex_want.set(ex)
        have, want = ids.get(self.ex_have.get()), ids.get(self.ex_want.get())
        paths = picture_paths()
        for pic, cid in zip(getattr(self, "ex_pics", []), (have, want)):
            img = self.ex_icons.get(url_for(cid, paths)) if cid else None
            pic.config(image=img or self.ex_blank)
            pic.image = img
        self.ex_market.config(text="")
        self.ex_back.config(text="")
        if have is None or want is None or have == want:
            self._ex_cards_clear()
            self.ex_out.config(text="Pick two different currencies." if RATES.table else "No rates yet.")
            return
        res = exchange_offers(have, want, RATES)
        if not res:
            self._ex_cards_clear()
            self.ex_out.config(text="No rate for one of these currencies yet.")
            return
        self.ex_out.config(text="")
        r, offers = res
        try:
            amt = float(self.ex_amt.get().replace(",", "") or 0)
        except ValueError:
            amt = 0
        hn, wn = self.ex_have.get(), self.ex_want.get()

        def num(x):
            return _amt(x) if x >= 1 else sig(x)
        self.ex_market.config(text=f"1 {hn}  ≈  {num(r)} {wn}")
        self.ex_back.config(text=f"Market rate from poe.ninja.  1 {wn} ≈ {num(1 / r)} {hn}.")
        P1 = C["panel"]
        # UI rule 22: the three offer cards are made once; a typed amount or a new pair changes their words in place
        # (built again only when the number of offers changes).
        parts = []
        for label, a, b, note in offers:
            fair = label == "Fair"
            parts.append((fair, ("✓ " if fair else "") + label, note[0].upper() + note[1:] + ".", f"Post  {a} : {b}",
                          f"{a} {hn} for {b} {wn}", f"{_amt(amt)} {hn} gets ≈ {num(amt * b / a)} {wn}" if amt else ""))
        rows = getattr(self, "_ex_card_rows", None)
        if rows is None or len(rows) != len(parts) or len(self.ex_cards.winfo_children()) != len(parts):
            self._ex_cards_clear()
            rows = self._ex_card_rows = []
            for col in range(len(parts)):
                card = tk.Frame(self.ex_cards, bg=P1, padx=16, pady=12, highlightthickness=1)
                self.ex_cards_place(card, col)
                labs = [tk.Label(card, bg=P1, fg=C["text"], font=("Segoe UI", 10, "bold"), anchor="w"),
                        tk.Label(card, bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                                 wraplength=200),
                        tk.Label(card, bg=P1, fg=C["text"], font=(FONT_TITLE, 16), anchor="w"),
                        tk.Label(card, bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w", wraplength=200,
                                 justify="left"),
                        tk.Label(card, bg=P1, fg=C["good"], font=("Segoe UI", 9, "bold"), anchor="w", wraplength=200,
                                 justify="left")]
                for i, lab in enumerate(labs[:4]):
                    lab.pack(fill="x", pady=(8, 0) if i == 2 else 0)
                rows.append((card, labs))
        for (card, labs), (fair, *texts) in zip(rows, parts):
            set_cfg(card, highlightbackground=C["good"] if fair else C["line"])
            for lab, t in zip(labs, texts):
                set_cfg(lab, text=t)
            if texts[4]:
                if not labs[4].winfo_manager():
                    labs[4].pack(fill="x", pady=(8, 0))
            elif labs[4].winfo_manager():
                labs[4].pack_forget()

    def _ex_cards_clear(self):
        """The offer cards go (nothing to offer for this pair) - the only time they are destroyed."""
        for w in self.ex_cards.winfo_children():
            w.destroy()
        self._ex_card_rows = None

    def ex_cards_place(self, card, col):
        """D3: the three offers sit side by side; under 900 px (the Drawer) they stack in one column."""
        narrow = self.ex_page.winfo_width() < 900       # (drawer-look: by width - stacked they ran off the bottom)
        if narrow:
            card.grid(row=col, column=0, columnspan=3, sticky="nsew", pady=(0 if col == 0 else 8, 0))
        else:
            card.grid(row=0, column=col, columnspan=1, sticky="nsew", padx=(0 if col == 0 else 8, 0))

    def ex_cards_layout(self):
        try:
            for i, card in enumerate(self.ex_cards.winfo_children()):
                card.grid_configure(pady=0, padx=0)
                self.ex_cards_place(card, int(i))
        except tk.TclError:
            pass

    def open_limits(self, _e=None):
        if self.limit_win and self.limit_win.winfo_exists():
            self.limit_win.lift()
            return
        from .overlaywin import OverlayWindow                             # 2.0 beta 13: the app's own look
        w = OverlayWindow(self.root, "Trade site rate limits", "⏱",
                          (self.root.winfo_rootx() + 220, self.root.winfo_rooty() + 180, None, None),
                          opacity=255, body_bg=C["panel"], app_colours=True, lockable=False)
        w.attributes("-topmost", bool(SETTINGS.get("on_top", False)))     # stays above the main window (1.35)
        self.limit_win = w
        self.limit_body = tk.Frame(w.body, bg=C["panel"], padx=16, pady=16)
        self.limit_body.pack()
        self.draw_limits()

    def draw_limits(self):
        """2.123.1 (feedback: the window flickered - it was rebuilt every second): built once, then each second only
        the numbers and the meters change (rebuilt only when the site's rules change)."""
        w = self.limit_win
        if not (w and w.winfo_exists()):
            return
        from . import themes as _th                          # 2.60.0: the theme's meter
        usage = {cls: LIMITER.usage(cls) for cls in ("search", "fetch")}
        shape = tuple((cls, tuple((mx, per) for _h, mx, per in u)) for cls, u in usage.items())
        if getattr(self, "_limit_shape", None) != shape or not getattr(self, "_limit_rows", None) or \
                not self._limit_rows[0][0].winfo_exists():
            for c in self.limit_body.winfo_children():
                c.destroy()
            self._limit_shape, self._limit_rows = shape, []
            for cls, u in usage.items():
                tk.Label(self.limit_body, text=cls.title(), bg=C["panel"], fg=C["text"], font=("Segoe UI", 12, "bold"),
                         anchor="w").pack(fill="x", pady=(8, 2))
                for _h, _mx, _per in u:
                    row = tk.Frame(self.limit_body, bg=C["panel"])
                    row.pack(fill="x", pady=2)
                    lab = tk.Label(row, text="", bg=C["panel"], fg=C["muted"], width=24, anchor="w")
                    lab.pack(side="left")
                    m = _th.Meter(row, 0, width=160, height=14)
                    m.pack(side="left")
                    self._limit_rows.append((lab, m))
            self._limit_note = tk.Label(self.limit_body, text="", bg=C["panel"], fg=C["muted"], justify="left",
                                        anchor="w", wraplength=380)
            self._limit_note.pack(fill="x", pady=(12, 0))
        i = 0
        for cls, u in usage.items():
            for h, mx, per in u:
                lab, m = self._limit_rows[i]
                i += 1
                t = f"{h} / {mx}  in {per_text(per)}"
                if lab.cget("text") != t:
                    lab.config(text=t)
                ratio = min(1.0, h / mx)
                on = C["red"] if ratio >= 0.8 else C["good"] if ratio >= 0.5 else None
                if (m.value, m.on) != (ratio, on):
                    m.set(ratio, on)
        st = LIMITER.state()
        note = "Counts include requests from other tools on the same account or IP."
        if st["penalties"]:
            note += f"\nPenalties this session: {st['penalties']}"
        if st.get("careful"):
            note += f"\nGoing slower after a penalty: {st['careful']}"
        if self._limit_note.cget("text") != note:
            self._limit_note.config(text=note)
        self.root.after(1000, self.draw_limits)

    def on_toggles(self):
        SETTINGS["popups"] = self.pop_var.get()
        SETTINGS["sound"] = self.snd_var.get()
        SETTINGS["auto_copy"] = self.copy_var.get()
        save_json("settings.json", SETTINGS)

    # ---------------- clipboard + events
    def log_error(self, where):
        """Write an unexpected error to the app's log and say so in the status line - never let it stop the app.
        2.115.0: one log for everything (buglog - app_log.txt; was error_log.txt), cleaned the same way."""
        try:
            from . import buglog
            if buglog.record("error", where, exc=True):          # (the same error within 30 s: once)
                self.status_text = f"Something went wrong ({where}) - Report a bug sends the details"
                self.status_until = time.time() + 20
        except Exception:
            buglog.caught()

    # GGG policy (Nov 2026, the strictest reading): "Reading from the screen or clipboard may only be performed once per
    # manual key press." There is no clipboard watcher - no timer asks Windows anything about the clipboard. A copy key
    # YOU press in the game (your Ctrl+C / Ctrl+Alt+C, the price check key, the Top Up key - utilities_page) grants one
    # read (clipread.grant, on the key watcher's thread) and asks for it here; clipread.READ_DELAY later the text is
    # read once and goes where it belongs. A copy made in any other program is never read.
    def clip_granted(self, gid):
        """(any thread) A copy key press was granted one clipboard read: the window thread reads it, once."""
        self.ui_q.put(("clipread", gid))

    def ev_clipread(self, gid):
        wait = clipread.due(gid)
        if wait is None:
            return None
        self.root.after(int(wait * 1000) + 1, lambda: self.clip_read_once(gid))   # (one shot: READ_DELAY after the press)
        return wait

    CLIP_MISSED = gamedata.COPY_MISSED

    def clip_read_once(self, gid):
        """The press's one read (clipread.take) -> Top Up, Wealth, Price Checks or Bulk Pricing. No retry: a copy that
        isn't an item says so in one line. -> where it went (for the log line and the read mark), or None."""
        try:
            text = clipread.take(gid)
        except Exception:
            self.log_error("reading the clipboard")
            return None
        if text is None:
            return None                                      # (no read: nothing may be read for this press)
        tm = getattr(self, "pc_timing", None)
        if tm is not None and tm.gid == gid and not tm.done:  # 3.3.2: the price check key's one read
            tm.mark("read")
            left = max(0, tm.WAIT - (time.time() - tm.t0))
            self.root.after(int(left * 1000) + 1, lambda: tm.finish(force=True))
        where = None
        try:
            if text and self._clip_ignored(text):            # our own chat-command paste (and putting yours back)
                self.last_clip, where = text, "nothing: the app's own chat command"
            elif text and text.lstrip().startswith("Item Class:"):
                self.last_clip = text
                if self.mm_new_wants(text):                  # 3.0.6: Farming Strategies › New strat is open: a
                    self.mm_new_take_clip(text)              # tablet / waystone goes there, whichever copy key you
                    where = "New strat"                      # pressed (Ctrl+Alt+C, Ctrl+C, the price check key)
                elif forge := _itempaste.take(self, text, gid):   # r188 owner: Make an Item or Craft Cost Tracker in
                    where = forge                            # front takes a base it knows; else on as before
                elif self.wealth_takes(text):                # Count by hand: a copied stack, while counting
                    self.wealth_clip(text)
                    where = "Wealth"
                elif self.pc_wants(text):                    # 2.80.0: your price check key on an item -> Price Checks
                    self.last_heard = time.time()
                    self.pc_missed = None                    # (pc_take says why when it can't price it)
                    self.pc_take(text)
                    where = ("nothing - " + self.pc_missed) if self.pc_missed else "Price Checks"
                elif self.gate_ok(text):
                    self.last_heard = time.time()
                    where = self.accept_clip(text) or "Bulk Pricing"     # (3.0.6: where it really went)
                else:
                    where = "nothing: not your copy key"
        except Exception:
            self.log_error("reading the clipboard")
        if where is None:                                    # nothing, or not an item: say why, from the text alone
            why = gamedata.copy_problem(text) or self.CLIP_MISSED     # (empty, another language, not an item)
            self.status_text, self.status_until = why, time.time() + 8
            if why == gamedata.COPY_NOT_ENGLISH:             # 3.4.1 owner: said over the game too, not only here
                self.lang_card(gamedata.COPY_NOT_ENGLISH, "")
            clipread.say(gid, "nothing - " + why)
            return None
        clipread.say(gid, where)
        return where

    def ignore_clip(self, text, secs=3.0):
        """The app itself is about to put this on the clipboard: don't treat it as your copy (called from any thread)."""
        now = time.time()               # (2.117.0: built whole, then swapped in - another thread may be reading it)
        keep = {t: u for t, u in dict(getattr(self, "_clip_ignore", {})).items() if u > now}
        keep[text] = now + secs
        self._clip_ignore = keep

    def _clip_ignored(self, text):
        return getattr(self, "_clip_ignore", {}).get(text, 0) > time.time()

    def pc_mode_name(self):
        """3.3.2: the price check mode's name for log lines - never keys or window titles."""
        try:
            from .pcpop import pop_on
            return "Price check overlay" if pop_on() else "In the app only"
        except Exception:
            return "unknown"

    def hook_slow_note(self, dt):
        """(any thread) 3.3.2: the keyboard hook took dt seconds to answer one key."""
        buglog.record("debug", "keyboard hook answered slowly", f"{int(dt * 1000)} ms, price check mode: "
                                                                f"{self.pc_mode_name()}")

    def keys_refresh(self):
        """2.88.2: Windows drops a keyboard hook that was slow to answer (a busy moment), silently; putting a fresh
        one in every few minutes keeps Ctrl+Alt+C / Ctrl+D / the hotkeys heard."""
        try:
            self.keys.rehook()
        finally:
            self.root.after(5 * 60 * 1000, self.keys_refresh)

    def gate_ok(self, text):
        """True if this copy may become a row: it must come from YOUR Ctrl+Alt+C (not another tool's key)."""
        if text == self.own_clip or not self.keys.active:
            return True
        if self.keys.combo_recent():
            return True
        if self.keys.hook_stale() and self.ADVANCED.search(text):    # 2.88.2: the key watcher was dropped by Windows
            buglog.record("debug", "keyboard hook dropped by Windows", f"price check mode: {self.pc_mode_name()}")
            self.keys.rehook()                                         # (no key seen at all): an advanced copy is
            self.keys.combo_time = time.time()                         # yours - and a fresh watcher goes in
            return True
        if text.lstrip().startswith("Item Class:"):
            self.status_text = ("Ignored an item copy that wasn't made with your Ctrl+Alt+C. Another tool may have made it. "
                                "Wrong? Settings > Keybinds > \"Also add items copied another way\"")
            self.status_until = time.time() + 8
        return False

    def esc_hide_tags(self, only=None):
        """Esc in game: the Expedition and Favours tags go (Esc closes those windows); Space: the Expedition ones.
        Hides only - nothing is read."""
        for name in only or ("remnant_hide", "favours_hide"):
            try:
                if name == "remnant_hide" and getattr(self, "rm_win", None) is None:
                    continue
                if name == "favours_hide" and getattr(self, "fv_wins", None) is None:
                    continue
                getattr(self, name)()
                if name == "remnant_hide":
                    self.rm_auto_sig = None
            except Exception:
                buglog.caught()

    def copy_mark_check(self):
        """2.19.0: a fresh Ctrl+Alt+C (seen by the key watcher) -> a ring where the mouse is, for 10 seconds."""
        keys = getattr(self, "keys", None)
        esc = getattr(keys, "esc_last", 0) if keys else 0
        if esc and esc > getattr(self, "_esc_seen", 0):       # 3.0.6 (the Expedition helper stayed on screen too
            self._esc_seen = esc                              # long with no way to close it; it hides on Esc):
            self.esc_hide_tags()                              # Esc closes the game's window - its tags go
        sp = getattr(keys, "space_last", 0) if keys else 0
        if sp and sp > getattr(self, "_space_seen", 0):       # 3.0.6: Space closes the Expedition tags too (not the
            self._space_seen = sp                             # Favours ones - Space is often a skill key)
            self.esc_hide_tags(only=("remnant_hide",))
        dbl = getattr(keys, "esc_double", 0) if keys else 0
        if dbl and dbl > getattr(self, "_esc_double_seen", 0):  # 2.25.0: Esc tapped twice clears every mark
            self._esc_double_seen = dbl
            if getattr(self, "copy_marker", None) and self.copy_marker.marks:
                self.copy_marker.clear()
        t = getattr(keys, "combo_time", 0) if keys else 0
        if not t or t <= getattr(self, "_marked_combo", 0):
            return
        self._marked_combo = t
        from . import features as FEAT
        if not SETTINGS.get("copy_marker", True) or not FEAT.on("bulk"):
            return
        try:
            from .copymark import CopyMarker
            if getattr(self, "copy_marker", None) is None:
                self.copy_marker = CopyMarker(self.root)
            x, y = self.root.winfo_pointerxy()
            hold = bool(SETTINGS.get("copy_marker_hold"))
            try:
                secs = max(1, min(600, int(float(SETTINGS.get("copy_marker_secs") or 10))))
            except (TypeError, ValueError):
                secs = 10
            self.copy_marker.show(x, y, secs=None if hold else secs, colour=self.marker_colour())
        except Exception:
            self.log_error("showing the copy marker")

    ADVANCED = re.compile(r"\{\s*(?:Prefix|Suffix|Implicit|Unique|Desecrated|Enchant|(?:Corruption\s+)?Enhancement)[^}]*\}",
                          re.I)    # 3.0.6: a Megalomaniac's passives come as "{ Enhancement }"

    def accept_clip(self, text):
        """Only a real Ctrl+Alt+C copy of an item we haven't already got becomes a new row. -> where it went, in the
        app log's words (3.0.6: a copy that went somewhere else said "Bulk Pricing" all the same)."""
        if not SETTINGS.get("listen", True):
            return "nothing - Bulk Pricing isn't listening"
        if text.lstrip().startswith("Item Class:"):               # 2.45.0: the Strat Tracker's loot box / setup takes it
            if self.fd_capturing():                               # 2.51.0: Mod book › Manual feed, while it shows
                self.fd_take_clip(text)
                return "Mod Book's Manual feed"
            if self.fl_capturing():
                self.fl_take_clip(text)
                return "the Strat Tracker's loot box"
            if self.fl_ed_open() and self.fl_ed_take(text):
                return "the Strat Tracker's setup"
            try:                                                  # 2.129.3: a copy while the Favours window is
                self.favours_copy_learn(text)                     # open teaches that reward's look - and is priced,
            except Exception:                                     # as on Price Checks (3.0.6)
                buglog.caught()
        if not text.lstrip().startswith("Item Class:"):          # something else on the clipboard
            if text != self.own_clip:                            # (our own "copy name" isn't worth mentioning)
                self.status_text, self.status_until = "Heard a copy that isn't an item. Ignored.", time.time() + 6
            return "nothing - not an item"
        from . import features as FEAT
        if not FEAT.on("bulk") and text != self.own_clip:        # 2.131.0: Bulk Pricing is off (Features)
            return "nothing - Bulk Pricing is off"
        # 3.0.6 (owner: "everything that works for price checks should also work for bulk pricing"): the same intake
        # as Price Checks (pc_take) - currency at its poe.ninja rate, every other item the reader can read is
        # priced; no extra gates of its own (a plain-copy gate turned Megalomaniacs away)
        cur = self.copy_currency(text)
        if cur:
            self.status_text, self.status_until = f"Pricing {cur[0]}...", time.time() + 10
            self.stack_price(cur[0], cur[1], loud=True)
            return "an exchange rate (poe.ninja)"
        item = self.read_any(text)
        if not item:
            self.status_text = self.status_line_unpriced(text)
            self.status_until = time.time() + 8
            return "nothing - " + self.status_text
        from .core import bulksame
        asked = self.dup_pending[0][:2] if self.dup_pending else None
        same = [] if asked else self.same_records(text, item)
        way = bulksame.route(text, item, asked, bool(same), self.item_sig)
        if way == "answer":                                      # r212: the asked item copied again adds it
            self.dup_answer(True)
            return bulksame.ANSWERED_LOG
        if way == "ask":                                         # the whole copy again, item level included: ask
            self.dup_pending.append((text, item, same[-1], len(same)))
            if not self.dup_win:
                self.show_dup()
            self.dup_notice(item)
            return "Bulk Pricing - waiting on 'Same item again?'"
        self.add_clean(text)                                     # r212: never held back by a question about
        return "Bulk Pricing"                                    # another item

    @staticmethod
    def copy_currency(text):
        """Price Checks and Bulk Pricing alike: a copied currency / exchange item -> (name, qty, kind), or None.
        Wombgifts are searched on the trade site (feedback), so they're not currency here."""
        from .wealth import parse_currency_item
        cur = parse_currency_item(text)
        return None if not cur or cur[2] == "Wombgifts" else cur

    def status_line_unpriced(self, text):
        """Price Checks and Bulk Pricing alike: why a copy isn't priced, in one line (its text kept in
        unpriced_items.txt so the reason can be found)."""
        g = gamedata.read_item(text)
        if g:
            try:
                path = P("unpriced_items.txt")
                if not os.path.exists(path) or os.path.getsize(path) < 500_000:
                    with open(path, "a", encoding="utf-8") as f:
                        f.write(f"===== {time.strftime('%Y-%m-%d %H:%M:%S')} v{APP_VERSION}\n{text.strip()}\n")
            except Exception:
                buglog.caught()
        return gamedata.unpriced_line(g) if g else gamedata.copy_problem(text) or gamedata.COPY_NOT_ITEM

    def dup_notice(self, item):
        """3.0.6: 'Same item again?' waits in the app window, which you don't see in game: one line over the game too."""
        try:
            from . import alertcard
            from .alerts_page import game_rect
            from .core.bulksame import ASK_IN_GAME
            alertcard.show(self.root, "Same item again?", ASK_IN_GAME.format(name=item["name"]),
                           color=C["accent"], mark="?", secs=6, game=game_rect(), tag="Bulk Pricing")
        except Exception:
            buglog.caught()

    def trade_stat_lookup(self, line):
        """For gamedata: find a mod wording on the trade site's own stat list (downloaded daily by the engine).
        Only exact matches (or 'reduced' read as a negative 'increased') are learned: a guess would be remembered."""
        table = self.engine.table
        if not table:
            return None
        variants = [line, line.lstrip().lstrip("+"), "+" + line.lstrip()]       # the sign is written either way
        for v in variants:
            sid, grp, flipped, note = find_stat(v, set(), table)
            if sid and (not note or note.startswith("matched with reduced")):
                line = v
                break
        else:
            return None
        entry = table.get(norm(line)) or {grp: sid}
        trade = {g: list(DUPS.get(i, [i])) for g, i in entry.items()}
        return {"ref": SIDTEXT.get(sid) or norm(line), "trade": trade, "negate": flipped}

    def not_priceable_yet(self, text):
        """A copy the price checker can't price (currency, gems, waystones, a base it doesn't know ...): say so plainly,
        and put the item on the Item library page to show how it is read. (Gear is priced from 1.41.)"""
        g = gamedata.read_item(text)
        if not g:
            self.status_text, self.status_until = "Heard an item copy, but couldn't read it as an item", time.time() + 10
            return
        try:                                                 # 1.42: keep the text, so the reason can be found
            path = P("unpriced_items.txt")
            if not os.path.exists(path) or os.path.getsize(path) < 500_000:
                with open(path, "a", encoding="utf-8") as f:
                    f.write(f"===== {time.strftime('%Y-%m-%d %H:%M:%S')} v{APP_VERSION}\n{text.strip()}\n")
        except Exception:
            buglog.caught()
        if g.get("stack") is not None and parse_stack(text):      # 2.0 beta 7: one click puts it on Wealth
            name, qty, _c = parse_stack(text)
            msg = (f"{name} x{qty:,} is a stack: stacks are counted on Wealth (Scan stash, or More ▾ › Count by "
                   "hand), not price-checked.")
            self.status_text, self.status_until = msg, time.time() + 15
            from . import features as FEAT
            if FEAT.on("wealth"):
                self.info_card(msg, [("Open Wealth", lambda: self.shell.open("wealth"))])
            else:
                self.info_card(f"{name} x{qty:,} is a stack: currency isn't price-checked. (Counting it is part of "
                               "Wealth, a beta feature: Settings › General › Features.)")
            self.stack_price(name, qty)                       # 2.72.1: what it's worth, in the status line
            return
        from .wealth import parse_currency_item
        cur = parse_currency_item(text)
        if cur:                                               # 2.114.0: a single currency-like item (a Wombgift)
            self.status_text, self.status_until = f"Pricing {cur[0]}...", time.time() + 10
            self.stack_price(cur[0], cur[1], loud=True)
            return
        msg = gamedata.unpriced_line(g)                      # 2.18.0: no Under the hood link from Price checks
        self.status_text, self.status_until = msg, time.time() + 20
        if hasattr(self, "lib_in"):
            self.lib_in.delete("1.0", "end")
            self.lib_in.insert("1.0", text)
            self.lib_check()
        self.info_card(msg)

    def app_toast(self, text, title="", actions=(), secs=None, colour=None, kind=None):
        """2.18.0, 2.35.0: one of the app's toasts (soe2/toasts.py) - stacked in the app's bottom-right corner, with an
        icon per kind, paused while hovered, timed by text length, never taking the keyboard. kind: info / success /
        warning / error (guessed from the old color or the text when not given). Returns the toast's window."""
        if kind is None:
            low = (text or "").lower()
            if colour in (C["red"], "#ff6b5e") or low.startswith(("couldn't", "could not", "error", "failed")):
                kind = "error"
            elif colour in (C["green"], "#5fd38a") or low.startswith(("done", "saved", "copied", "✔")):
                kind = "success"
            else:
                kind = "info"
        t = self.toasts.show(text, title, kind, actions, secs if secs and secs > 20 else None)
        self._app_toast = t["win"]
        return t["win"]

    def info_card(self, text, actions=(), secs=25, ok=True):
        """A note above the list you can't miss (the status line is easy to miss). Replaces the previous one; goes
        away by itself after `secs`, or with OK."""
        old = getattr(self, "_info_card", None)
        if old is not None:
            try:
                old.destroy()
            except Exception:
                buglog.caught()
        outer = tk.Frame(self.checks_body, bg=C["steel"], padx=1, pady=1)
        outer.pack(before=self.checks_area, fill="x", padx=8, pady=(0, 8))
        card = tk.Frame(outer, bg=C["panel2"], padx=16, pady=8)
        card.pack(fill="x")
        btns = tk.Frame(card, bg=C["panel2"])
        btns.pack(side="right", padx=(12, 0))

        def close():
            try:
                outer.destroy()
            except Exception:
                buglog.caught()
            if getattr(self, "_info_card", None) is outer:
                self._info_card = None
        for label, fn in actions:
            ttk.Button(btns, text=label, command=lambda f=fn: (close(), f())).pack(side="left", padx=(0, 8))
        if ok:
            ttk.Button(btns, text="OK", command=close).pack(side="left")
        lbl = tk.Label(card, text=text, bg=C["panel2"], fg=C["text"], anchor="w", justify="left", font=("Segoe UI", 10))
        lbl.pack(side="left", fill="x", expand=True)
        lbl.bind("<Configure>", lambda e: lbl.config(wraplength=max(300, e.width - 10)))
        self._info_card = outer
        self.root.after(secs * 1000, lambda o=outer: getattr(self, "_info_card", None) is o and close())
        sh = getattr(self, "shell", None)
        if sh is not None and sh.active != "checks":         # 2.62.0: on another page - say it there too
            try:
                self.app_toast(text, actions=list(actions) + [("Show", lambda: sh.open("checks"))], secs=secs)
            except Exception:
                buglog.caught()

    @staticmethod
    def item_sig(item):
        """Exact name + base + every mod line with its exact numbers (order doesn't matter)."""
        mods = sorted((m["kind"], re.sub(r"\s+", " ", m["text"]).strip().lower()) for m in item["mods"])
        return (item["name"].strip().lower(), item["base"].strip().lower(), tuple(mods))

    def same_records(self, text, item):
        """Rows in the tab shown that are this copy again: the whole copy matches, item level included."""
        from .core.bulksame import same_item
        return [r for r in self.records.values() if r.get("src", "manual") == self.list_src()    # 3.0.7: each tab
                and same_item(text, item, r.get("raw"), r["item"], self.item_sig)]               # is a list

    def add_clean(self, text):
        new = self.add_item_text(text)
        if new:
            self.status_text, self.status_until = f"Added: {self.records[new]['item']['name']}", time.time() + 6
        else:
            self.status_text, self.status_until = "Heard an item copy, but couldn't read it as an item", time.time() + 10

    def show_dup(self):
        """'Same item again?' as a banner INSIDE the app window (above the list), not a card over the game: it stays until you
        answer. The taskbar button flashes and a sound plays so you notice it."""
        while self.dup_pending and self.dup_pending[0][2]["id"] not in self.records:   # the row was removed meanwhile
            self.add_clean(self.dup_pending.pop(0)[0])
        if not self.dup_pending:
            return
        text, item, rec, n = self.dup_pending[0]
        kind = item.get("class", "Tablet").lower()                         # "tablet" or "jewel"
        self.shell.open("checks")
        outer = tk.Frame(self.checks_body, bg=C["accent"], padx=2, pady=2)
        outer.pack(before=self.checks_area, fill="x", padx=8, pady=(0, 8))
        card = tk.Frame(outer, bg=C["panel"], padx=16, pady=8)
        card.pack(fill="x")
        top = tk.Frame(card, bg=C["panel"])
        top.pack(fill="x")
        tk.Label(top, text="Same item again?", bg=C["panel"], fg=C["accent"], font=(FONT_TITLE, 16, "bold")).pack(side="left")
        more = len(self.dup_pending) - 1
        if more > 0:
            tk.Label(top, text=f"   (+{more} more waiting)", bg=C["panel"], fg=C["muted"], font=("Segoe UI", 9)).pack(side="left")
        ttk.Button(top, text=f"Different {kind} - add it", command=lambda: self.dup_answer(True)).pack(side="right")
        ttk.Button(top, text="Same item - skip it", style="Primary.TButton", command=lambda: self.dup_answer(False)).pack(side="right", padx=(0, 8))
        lvl = f"  -  Item Level: {item['ilvl']}" if item.get("ilvl") else ""   # r211: the rolls and item level
        tk.Label(card, text=f"{item['name']}  -  {item['base']}{lvl}", bg=C["panel"], fg=C["rare"] if item["rarity"] == "Rare" else C["magic"],
                 font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x", pady=(4, 2))
        tk.Label(card, text="   ·   ".join(_strip_markup(m.get("shown") or m["text"]) for m in item["mods"]), bg=C["panel"], fg=C["text"], font=("Segoe UI", 9),
                 anchor="w", justify="left", wraplength=1100).pack(fill="x")
        here = "already in your list" + (f" ({n} times)" if n > 1 else "") + (f" - priced {fmt_div(rec['est'])}" if rec.get("est") is not None else "")
        tk.Label(card, text=f"An item with the exact same name and mods is {here}.", bg=C["panel"], fg=C["muted"], anchor="w",
                 font=("Segoe UI", 9)).pack(fill="x", pady=(8, 0))
        self.dup_win = outer
        self.root.title(f"? Same item again? - {APP_TITLE}")
        if sys.platform == "win32":                       # flash the taskbar button, without taking focus from the game
            try:
                import ctypes
                hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
                ctypes.windll.user32.FlashWindow(hwnd, True)
                if SETTINGS.get("sound"):
                    from . import sound
                    sound.play(self.root)
            except Exception:
                buglog.caught()

    def dup_answer(self, add):
        text, item, rec, n = self.dup_pending.pop(0)
        try:
            self.dup_win.destroy()
        except Exception:
            buglog.caught()
        self.dup_win = None
        self.root.title(APP_TITLE)
        if add:
            self.add_clean(text)
        else:
            rid = rec["id"]
            if rid in self.records and not self.visible(rec):
                SETTINGS["view"] = "All"
                self.view_var.set("All")
                self.rebuild_tree()
            if self.tree.exists(str(rid)):                   # jump to the existing row
                self.tree.selection_set(str(rid))
                self.tree.see(str(rid))
            self.status_text, self.status_until = f"Skipped - already in the list: {item['name']}", time.time() + 8
        self.show_dup()                                      # next question, if copies piled up meanwhile

    @staticmethod
    def read_any(text):
        """A copied item the price checker can price: tablets and jewels (their own checker), or any gear (1.41)."""
        return parse_item(text) or waystone.parse_waystone(text) or gear.parse_gear(text)

    def stack_price(self, name, qty, loud=False):
        """2.72.1: a copied stack -> its worth in the status line: poe.ninja's price (3.0.6: the only source). In the
        background; nothing is added to the list."""
        def work():
            from .wealth import WPRICES
            each, src = WPRICES.named(name), "poe.ninja"
            if each is None:
                each, src = None, None
            self.ui_q.put(("stack_priced", name, qty, each, src, loud))
        threading.Thread(target=work, daemon=True).start()

    def ev_stack_priced(self, name, qty, each, src, loud=False):
        if each is None:
            msg = f"{name}: not found on poe.ninja."
        elif qty == 1:
            msg = f"{name}: {fmt_div(each)} ({src})."
        else:
            msg = f"{name} x{qty:,}: {fmt_div(each * qty)} ({fmt_div(each)} each, {src})."
        if loud:                                         # 2.114.0: your price check key on it - a toast you'll see
            from .pcpop import pop_on
            if pop_on():                                 # 2.127.0: the card over the game shows its going rate
                self.pcpop_rates(name, qty, each, src)
            else:                                        # 2.127.0: and the toast its going rate in common currencies
                worth, buys = RATES.common(each, RATES.key(name.replace(" ", "-"))) if each else ([], [])
                self.app_toast(msg + "".join(f"\n{x}" for x in ("1 = " + " · ".join(worth) if worth else "",
                                                                 " · ".join(buys)) if x), "Price check")
        self.status_text, self.status_until = msg, time.time() + 20
        self._say(msg, 12)
        self.last_stack_price = (name, qty, each, src)

    def add_item_text(self, text, src=None):
        item = self.read_any(text)
        if not item:
            return None
        src = src or self.list_src()           # which list it belongs to: the tab shown ("manual" or "tab:<id>")
        rid = self.next_id
        self.next_id += 1
        try:                                           # 2.99.0: a unique's lines for Mod book › Unique rules
            from .gearbook import learn
            learn(item)
        except Exception:
            self.log_error("remembering a unique's lines")
        self.records[rid] = {"id": rid, "item": item, "state": "queued", "label": "", "total": 0,
                             "prices": [], "est": None, "qid": None, "time": time.time(), "resolved": False,
                             "mark": "new", "raw": text, "src": src}
        self.dirty = True
        self.batch_ids.add(rid)
        self.root.title(APP_TITLE)
        hidden_by_cat = not self.cat_ok(self.records[rid])
        if src != self.list_src():           # 2.73.2: it belongs to another list (Price Checks, Favorites, another
            self.queue_new(rid)                         # tab): priced, not shown here
            return rid
        if SETTINGS["view"] not in ("Not yet listed", "All") or hidden_by_cat:   # a new item would be hidden - show it
            if SETTINGS["view"] not in ("Not yet listed", "All"):
                SETTINGS["view"] = "Not yet listed"
                self.view_var.set(SETTINGS["view"])
            if hidden_by_cat:
                self.cat_var.set(self.ALL_CATS)
                self.rar_var.set("All")
                self.type_var.set("All")
            self.rebuild_tree()
        else:
            at_bottom = self.tree.yview()[1] >= 0.98          # only follow the new row if you were already at the bottom
            self.tree.insert("", "end", iid=str(rid), values=("",) * len(self.COLS))
            self.update_row(rid)
            self.bk_empty_paint()
            if at_bottom:
                self.tree.see(str(rid))
            self.bk_autopick()                                # (nothing picked yet: the first row is)
            self.cat_refresh()                                # counts in the Category box
            self.update_total_soon()                          # (Items: n · m still pricing)
        self.queue_new(rid)
        return rid

    # 2.117.0: the one way back to the window from a background thread - Tk isn't thread-safe, so a worker never
    # touches a widget (or calls root.after): it queues the call and poll_events runs it on the window's thread.
    def on_ui(self, fn, *args):
        """(any thread) Run fn(*args) on the window's thread, soon."""
        self.ui_q.put(("call", fn, args))

    def ev_call(self, fn, args):
        fn(*args)

    def look_jobs(self, ctx):
        """Issue #313, a windowed game: the helpers measure from the game's inside first. One that finds nothing looks
        at the same picture measured from the window's outer frame, as before. Fullscreen, borderless and an armed
        Scan stash: the helpers as they are."""
        jobs = LookPage.look_jobs(self, ctx)
        ss = getattr(self, "ss", None)
        if not jobs or (ss and ss.get("armed")):
            return jobs
        try:
            from . import screenread as SR
            from .look_page import found
            outer = SR.outer_ctx(ctx)
            if not outer:
                return jobs
            both = SR.outer_first(jobs, LookPage.look_jobs(self, outer), found)
            # (a job that reads nothing - Map Boss in a map, from the game's log - has nothing to measure: as it is)
            out = [j if getattr(j[1], "reads_nothing", False) else b for j, b in zip(jobs, both)]
            for j, b in zip(jobs, out):                  # 6 Dec r150: the wrapper keeps "one press, one answer"
                if b is not j and getattr(j[1], "outranks", None):
                    b[1].outranks = j[1].outranks
            return out
        except Exception:
            buglog.caught()
            return jobs

    def run_bg(self, work, done):
        """work() on a background thread, then done(result) on the window's thread. mm_sync (tests): both now.
        An error in work() goes to the app's log and done isn't called (as before)."""
        if getattr(self, "mm_sync", False):
            return done(work())

        def go():
            try:
                r = work()
            except Exception:
                self.log_error("a background job")
                return
            self.on_ui(done, r)
        threading.Thread(target=go, daemon=True).start()

    # 3.4.1 owner: a game or a Windows text reader that isn't in English is said over the game, once per start each
    OCR_EN_TITLE = "Screen reading needs Windows' English text reader."
    OCR_EN_STEPS = ("Settings › Time & language › Language & region › Add a language › English (United States) › "
                    "Install. Then restart the app.")

    def lang_card(self, title, sub):
        shown = self.__dict__.setdefault("_lang_cards", set())
        if title in shown:
            return None
        shown.add(title)
        try:
            from . import alertcard
            from .alerts_page import game_rect
            return alertcard.show(self.root, title, sub, color="#e0a040", mark="!", secs=20, game=game_rect(),
                                  tag="Language", rank=3)
        except Exception:
            buglog.caught()
            return None

    def lang_check(self):
        """(poll loop) A text reader was made without English: the steps to add it, once."""
        try:
            from . import remnant as RM
            if RM.NOT_ENGLISH[0]:
                self.lang_card(self.OCR_EN_TITLE, self.OCR_EN_STEPS)
        except Exception:
            buglog.caught()

    @staticmethod
    def _usage_note(ev):
        """Usage Statistics: a key press that ran a tool. The Drawer key counts; its Esc in the game doesn't."""
        try:
            from .core.usagestats import EVENT_TOOLS
            name = EVENT_TOOLS.get(ev[0])
            if name and not (ev[0] == "drawer" and tuple(ev[1:2]) != ("key",)):
                from .online import usagestats_send as USS
                USS.note("tools", name)
        except Exception:
            buglog.caught()

    def poll_events(self):
        """Issue #313: Quit from the tray (ev_tray) and the updater close the app from inside this loop. Once the
        window is gone (_closing) nothing more runs here: the status steps drew on destroyed widgets and each logged
        a TclError, and the loop isn't scheduled again."""
        try:
            while True:
                if getattr(self, "_closing", False):
                    return
                try:
                    ev = self.ui_q.get_nowait()
                except queue.Empty:
                    break
                App._usage_note(ev)                  # through App: a test loop passes a stand-in for self
                try:
                    getattr(self, "ev_" + ev[0])(*ev[1:])
                except Exception:
                    if getattr(self, "_closing", False):
                        return
                    self.log_error("handling " + ev[0])
            for step in (self.copy_mark_check, self.update_status, self.update_limit_ui,    # (the copy mark: no read)
                         self.lang_check, self.search_buttons.paint):              # (a failure here never stops the loop)
                try:
                    step()
                except Exception:
                    self.log_error(step.__name__)
            if self.dirty and time.time() - self.last_save > 4:
                self.save_session(background=True)           # 2.25.1: written off the window thread
        finally:
            if not getattr(self, "_closing", False):
                self.root.after(100, self.poll_events)

    def ev_status(self, s):
        self.status_text, self.status_until = s, time.time() + 8

    def ev_queue(self):
        pass

    def ev_leagues(self, leagues):
        if not leagues:
            self.status_text = "Couldn't load the league list - type your league name into the box."
            if getattr(self, "league_box", None) is not None:
                self.league_box.configure(state="normal")
            return
        self.league_list = list(leagues)
        for cb in list(getattr(self, "league_combos", [])):  # (Settings' and Setup's boxes)
            try:
                cb["values"] = leagues
            except tk.TclError:
                self.league_combos.remove(cb)
        newest = self.newest_league(leagues)
        listed = getattr(getattr(self, "engine", None), "leagues_listed", True)
        move = LG.default_move(SETTINGS, leagues, newest, listed, self.leagues_known())
        if move:                                           # first start, your league is over, or you never picked one:
            old = SETTINGS["league"]                       # the newest league (same handling as picking one)
            SETTINGS["league_picked"] = False
            self.league_changed(move)
            self.league_moved_note(old, move)
        elif listed and LG.ask_switch(SETTINGS["league"], leagues, newest, SETTINGS.get("league_newest")):
            self.info_card(NEW_LEAGUE.format(league=newest), [("Switch", lambda n=newest: self.league_switch(n)),
                                                              ("Not now", self.league_stay)], secs=600, ok=False)
        if listed and SETTINGS.get("league_newest") != newest:    # (asked once: "Not now" never asks again for it)
            SETTINGS["league_newest"] = newest
            save_json("settings.json", SETTINGS)
        self.league_var.set(SETTINGS["league"])

    @staticmethod
    def leagues_known():
        """Every league the app knows, oldest first: the shipped ones, then those learned from poe.ninja's list."""
        from .moneymakers import league_history
        return [row[0] for row in league_history()]

    def league_stay(self):
        """Not now on the new league card: the player keeps the league they are on."""
        SETTINGS["league_picked"] = True
        save_json("settings.json", SETTINGS)

    def league_switch(self, league):
        SETTINGS["league_picked"] = True                   # (their answer: the next new league asks again)
        self.league_changed(league)
        self.league_var.set(SETTINGS["league"])

    def league_combo(self, parent, width=24):
        """3.4.0 owner: the one league box - Setup's first page and Settings › General: every league the trade site
        lists (or the saved list, or BUILTIN_LEAGUES), the current one picked. Picking only switches the league:
        nothing closes, nothing opens, nothing is searched."""
        from .engine import BUILTIN_LEAGUES
        vals = list(getattr(self, "league_list", None) or [])
        if not vals:
            box = getattr(self, "league_box", None)
            try:
                vals = list(box["values"]) if box is not None else []
            except tk.TclError:
                vals = []
        if not vals:
            from .config import load_json as _lj
            vals = [l.get("id") for l in (_lj("trade_leagues.json", {}) or {}).get("result") or [] if l.get("id")]
        vals = vals or list(BUILTIN_LEAGUES)
        if not self.league_var.get():
            self.league_var.set(SETTINGS.get("league") or self.newest_league(vals))
        cb = dropdown(parent, self.league_var, vals, width=width, postcommand=lambda: self.league_list_refresh(cb))
        cb.bind("<<ComboboxSelected>>", self.on_league)
        self.league_combos = [c for c in getattr(self, "league_combos", []) if self._alive(c)] + [cb]
        return cb

    LEAGUE_REFRESH_S = 3600

    def league_list_refresh(self, cb=None):
        """3.4.1 owner: a league that appears after the app started. Opening the league box (a click) asks the trade
        site for its league list once, when the saved one is over an hour old; the box gets it when it comes. One
        request per click at most, never on a timer."""
        from .config import P as _P
        try:
            age = time.time() - os.path.getmtime(_P("trade_leagues.json"))
        except OSError:
            age = 1e9
        if age < self.LEAGUE_REFRESH_S or getattr(self, "_league_asking", False):
            return False
        self._league_asking = True

        def work():
            from .engine import fetch_leagues
            return fetch_leagues()

        def done(got):
            self._league_asking = False
            if got:
                self.ev_leagues(got)
        self.run_bg(work, done)
        return True

    @staticmethod
    def _alive(w):
        try:
            return bool(w.winfo_exists())
        except tk.TclError:
            return False

    @staticmethod
    def newest_league(leagues):
        """The current challenge league: the first one that isn't Standard / Hardcore / an SSF or HC version."""
        for l in leagues:
            low = l.lower()
            if low not in ("standard", "hardcore") and not low.startswith(("hc ", "hardcore ", "ssf ")) \
                    and "solo self-found" not in low and "(pl" not in low:
                return l
        return leagues[0]

    def close_splash(self):
        s = SPLASH[0]
        if s is not None and time.time() - s.started < 1.4:   # long enough to see, never a flicker
            self.root.after(int((1.4 - (time.time() - s.started)) * 1000) + 10, self.close_splash)
            return
        if s is not None:
            SPLASH[0] = None
            s.close()
        _show_ready(self.root)                               # 3.0.6: the window comes up as the start-up screen goes
        self.root.after(200, self.drawer_startup)            # drawer build: the Drawer shape starts shown

    def ev_ready(self):
        self.close_splash()
        if time.time() > self.status_until:
            self.status_text = ""

    def ev_error(self, kind, msg, rid):
        if kind in ("price", "resolve") and rid in self.records and self.records[rid].get("src") == "ledger":
            return self.fl_priced(rid, error=msg)
        if kind in ("price", "resolve") and rid in self.records:
            rec = self.records[rid]
            said = re.search(r"server said: '(.*)'", msg)
            if said:                                          # 1.42: show the trade site's own reason, not the URL
                code = None
                try:
                    err = json.loads(said.group(1)).get("error", {})
                    said_txt, code = err.get("message") or said.group(1), err.get("code")
                    msg = f"the trade site refused the search: {said_txt}"
                except Exception:
                    # A99, Worm, 20 Dec 2026: a web page came back, not JSON, such as the site's block or
                    # maintenance page. Never its code on the card: one plain line.
                    msg = TRADE_NO_ANSWER
                # 3.4.1 (GGG developer guidelines: "use the code rather than the message"): code 2 is an invalid
                # query - too many filters, most often (3.3.1); the message is only shown, never read
                if code == 2:
                    msg = "Too many filters for one search: untick a few mods."
                rec["err_code"] = code
            rec.update(state="error", label=msg[:160])
            if rid == getattr(self, "lib_rid", None):
                self.lib_price_show()
            self.update_row(rid)
            self.refresh_detail_if_selected(rid)
        else:
            said = re.search(r"server said: '(.*)'", msg)
            if said and not said.group(1).lstrip().startswith("{"):   # A99: never a page's code in the status bar
                msg = TRADE_NO_ANSWER
            self.status_text, self.status_until = f"Problem ({kind}): {msg[:140]}", time.time() + 20

    def pops_for(self, rec):
        """2.73.5: a price pop-up at the mouse only for an item you checked yourself (copied with the hotkey). A stash
        tab's items, the Strat Tracker's and the Item library's are priced out of sight - one at a time, so each
        looked like a single check and popped up wherever the mouse was."""
        return False                                # 2.79.0 (feedback): no pop-ups for Manual Add either - none at all

    def ev_resolved(self, rid):
        self.update_row(rid)
        self.refresh_detail_if_selected(rid)
        goods = self.good_mods(self.records[rid])
        if goods and SETTINGS["popups"] and self.pops_for(self.records[rid]):
            lines = [pretty(m["text"]) + (f"  -  listings with it ask about {fmt_div(med)}" if med is not None else "  -  learned as valuable")
                     for m, med in goods[:4]]
            self.toast.show(f"★ {len(goods)} valuable mod{'s' if len(goods) > 1 else ''}", lines, C["good"],
                            SETTINGS["toast_secs"])

    def ev_priced(self, rid):
        rec = self.records.get(rid)
        if not rec:
            return
        if rec.pop("open_after", False) and rec.get("qid") and not rec.get("changed"):
            self.open_qid(rec["qid"])                         # 2.105.1: Open on trade site waited for the search
        if rec.get("src") == "ledger":                        # 2.45.0: a Strat Tracker setup item, priced out of sight
            return self.fl_priced(rid)
        if rid == getattr(self, "lib_rid", None):            # priced from the Item library: show it there too
            self.lib_price_show()
        self.update_row(rid)
        self.refresh_detail_if_selected(rid)
        self.update_total_soon()                             # 2.25.1: once per burst of prices, not per price
        self.dirty = True
        if rec["state"] == "done":
            # 3.4.1 owner (the sound played twice): once per search - a later "priced" for the same search, a re-show
            # or the end of the queue never plays it again
            if rec.get("src") == "pc" and SETTINGS.get("pc_sound", True) and rec.get("sounded") != rec.get("gen", 0):
                rec["sounded"] = rec.get("gen", 0)
                from . import sound
                sound.play(self.root)
                buglog.debug("price check sound", f"played, search {rec.get('gen', 0)}")
            elif rec.get("src") == "pc":
                # 3.4.8 owner: no sound on a first check. Debug mode says which rule kept it quiet
                buglog.debug("price check sound", f"not played: switch {SETTINGS.get('pc_sound', True)}, "
                                                  f"search {rec.get('gen', 0)}, already {rec.get('sounded')}")
            self.done_times.append(time.time())
            self.append_history(rec)
            if VALUE_LOG.add(rec, SETTINGS.get("league")):             # 2.4.0: Top value keeps it after a Clear list
                self.value_log_save_soon()
            # in a bulk run the end-of-batch summary covers this; only pop up for one-off checks
            if SETTINGS["popups"] and self.pops_for(rec) and len(self.batch_ids) <= 1 and rec["est"] is not None \
                    and rec["est"] >= SETTINGS["good_div"] and "WIDE SPREAD" not in rec.get("label", ""):
                self.toast.show(f"💰 ~{fmt_div(rec['est'])}", [rec["item"]["name"], rec["label"]], C["green"],
                                SETTINGS["toast_secs"])

    # ---------------- tracking: listed / removed, names, views
    def visible(self, rec):
        want = self.VIEW_MARK.get(SETTINGS.get("view", "Not yet listed"))
        return (rec.get("src", "manual") == self.list_src()             # 2.42.0: this list only
                and (want is None or rec.get("mark", "new") == want) and self.cat_ok(rec) and self.text_ok(rec))

    def text_ok(self, rec):
        """2.63.0: the Search box (name, base, type, label or a mod's text) and "Only ★" (a valuable mod)."""
        sv = getattr(self, "star_var", None)
        if sv is not None and sv.get() and not (rec.get("resolved") and self.key_mods(rec)):
            return False
        q = getattr(self, "search_var", None)
        q = q.get().strip().lower() if q is not None else ""
        if not q:
            return True
        it = rec["item"]
        hay = " ".join(str(x) for x in (it.get("name"), it.get("base"), it.get("class"), rec.get("label"))).lower()
        if all(w in hay for w in q.split()):
            return True
        mods = str(rec.get("raw") or "").lower()
        return all(w in hay or w in mods for w in q.split())

    def on_filter_text(self, soon=False):
        if soon:
            if getattr(self, "_flt_job", None):
                self.root.after_cancel(self._flt_job)
            self._flt_job = self.root.after(200, self.on_filter_text)
            return
        self._flt_job = None
        self.rebuild_tree(in_place=True)
        self.cat_refresh()
        self.clear_btn_state()

    def in_list(self, rec):
        return rec.get("src", "manual") == self.list_src()

    # ---------------- list filters by category / rarity / type (2.0 beta 3)
    ALL_CATS = "All items"
    CAT_ORDER = ("Tablets", "Waystones", "Jewels", "Rings", "Amulets", "Belts", "Helmets", "Body Armours", "Gloves", "Boots",
                 "Shields", "Bucklers", "Foci", "Quivers", "Charms", "Flasks", "Relics")

    @staticmethod
    def rec_cat(rec):
        """-> (category, rarity, type) of a row: ('Tablets', 'Rare', 'Ritual'), ('Gloves', 'Rare', 'Sirenscale Gloves')."""
        it = rec["item"]
        cls, base = str(it.get("class") or ""), str(it.get("base") or "")
        if cls in ("Tablet", "Tablets") or base.endswith(" Tablet"):
            return "Tablets", it.get("rarity") or "", base.replace(" Tablet", "") or "?"
        if cls in ("Jewel", "Jewels"):
            return "Jewels", it.get("rarity") or "", base or "?"
        if cls in ("Waystone", "Waystones"):
            return "Waystones", it.get("rarity") or "", base or "?"
        return (cls or "Other"), it.get("rarity") or "", base or "?"

    def cat_ok(self, rec):
        cat = getattr(self, "cat_var", None)
        if cat is None or cat.get() == self.ALL_CATS:
            return True
        c, r, t = self.rec_cat(rec)
        if c != self._cat_name(cat.get()):
            return False
        if self.rar_var.get() not in ("All", r):
            return False
        return self.type_var.get() in ("All", t)

    @staticmethod
    def _cat_name(label):
        return re.sub(r"\s*\(\d+\)$", "", label)                # "Tablets (12)" -> "Tablets"

    def cat_refresh(self):
        """Fill the three boxes from what is in the list right now (only choices that would show something)."""
        if not hasattr(self, "cat_box"):
            return
        want = self.VIEW_MARK.get(SETTINGS.get("view", "Not yet listed"))
        recs = [r for r in self.records.values() if (want is None or r.get("mark", "new") == want) and self.in_list(r)]
        cats = {}
        for r in recs:
            c, ra, t = self.rec_cat(r)
            cats.setdefault(c, []).append((ra, t))
        order = [c for c in self.CAT_ORDER if c in cats] + sorted(c for c in cats if c not in self.CAT_ORDER)
        self.cat_box["values"] = [self.ALL_CATS] + [f"{c} ({len(cats[c])})" for c in order]
        cur = self._cat_name(self.cat_var.get())
        if cur != self.ALL_CATS and cur in cats:
            self.cat_var.set(f"{cur} ({len(cats[cur])})")
        rows = cats.get(cur, []) if cur != self.ALL_CATS else []
        rar_order = ["Unique", "Rare", "Magic", "Normal"]
        rars = [x for x in rar_order if any(ra == x for ra, _t in rows)]
        types = sorted({t for ra, t in rows if self.rar_var.get() in ("All", ra)})
        self.rar_box["values"] = ["All"] + rars
        self.type_box["values"] = ["All"] + types
        state = "readonly" if rows else "disabled"
        self.rar_box.configure(state=state)
        self.type_box.configure(state=state)
        shown = sum(1 for r in self.records.values() if self.visible(r))
        mine = sum(1 for r in self.records.values() if self.in_list(r))
        self.cat_count.config(text=f"Showing {shown} of {mine} items" if mine else "")
        self.list_note()

    def list_note(self):
        """2.63.0: the list's header strip - which list, how many shown, how it's sorted."""
        head = getattr(self, "list_head", None)
        if head is None:
            return
        t = self.pctab_current() if self.pctab_many() else None
        head.set_title(f"Items · {t['name']}" if t else "Items")       # (the tab shown, with more than one tab)
        n = self.cat_count.cget("text")
        srt = {"est": "value", "conf": "confidence", "listings": "listings", "priced": "when priced", "name": "name",
               "type": "type", "mark": "status", "vmods": "★ mods", "ilvl": "item level"}.get(getattr(self, "sort_col", None))
        head.note(n + (f" · sorted by {srt}" if srt and n else ""))

    def on_cat(self, changed="cat"):
        if changed == "cat":
            self.rar_var.set("All")
            self.type_var.set("All")
        elif changed == "rar":
            self.type_var.set("All")
        self.cat_refresh()
        self.rebuild_tree(in_place=True)
        self.clear_btn_state()

    def clear_btn_state(self):
        btn = getattr(self, "clear_btn", None)
        if btn is not None:
            on = ((self.cat_var.get(), self.rar_var.get(), self.type_var.get()) != (self.ALL_CATS, "All", "All")
                  or bool(self.search_var.get().strip()) or self.star_var.get())
            btn.config(state="normal" if on else "disabled")
        if hasattr(self, "bk_filters_paint"):
            self.bk_filters_paint()                             # (Filters · n ▾)

    def cat_reset(self):
        self.cat_var.set(self.ALL_CATS)
        if hasattr(self, "search_var"):
            self.star_var.set(False)
            self.search_var.set("")
            if getattr(self, "_flt_job", None):
                self.root.after_cancel(self._flt_job)
                self._flt_job = None
        self.on_cat()

    def rebuild_tree(self, in_place=False):
        """The list again. in_place (a filter, a typed search or a view changed - the items themselves did not): UI
        rule 22 - only the rows that come or go are added or removed; the others stay (so does the scroll position
        and the selection), and the item panel stays unless its row is gone."""
        sel = set(self.tree.selection())
        if in_place and getattr(self, "tree", None) is not None:
            return self._rebuild_tree_in_place(sel)
        self.tree.delete(*self.tree.get_children())
        shown = 0
        for rid in sorted(self.records, key=lambda r: self.stash_key(self.records[r])):   # 2.87.0: a tab in its order
            if self.visible(self.records[rid]):
                self.tree.insert("", "end", iid=str(rid), values=("",) * len(self.COLS))
                self.update_row(rid)
                shown += 1
        self._apply_sort()
        keep = [i for i in self.tree.get_children() if i in sel]
        if keep:
            self.tree.selection_set(keep)
        elif not self.bk_autopick():               # (owner: the first row is picked, if there is one)
            self.show_detail(None)
        self.bk_empty_paint()
        self.update_total()

    def _rebuild_tree_in_place(self, sel):
        want = [str(rid) for rid in sorted(self.records, key=lambda r: self.stash_key(self.records[r]))
                if self.visible(self.records[rid])]
        have = list(self.tree.get_children())
        gone = [i for i in have if i not in set(want)]
        if gone:
            self.tree.delete(*gone)
        known = set(have) - set(gone)
        for iid in want:
            if iid not in known:
                self.tree.insert("", "end", iid=iid, values=("",) * len(self.COLS))
            self.update_row(int(iid))
        if list(self.tree.get_children()) != want:
            for i, iid in enumerate(want):
                self.tree.move(iid, "", i)
        self._apply_sort()
        if not self.tree.selection() and not self.bk_autopick() and sel:
            self.show_detail(None)
        self.bk_empty_paint()
        self.update_total()

    def _on_checks(self):
        """Is the Price checks window the one in front? (C / O / Del / Ctrl+A act on its list.)"""
        sh = getattr(self, "shell", None)
        return sh is None or sh.active == "checks"

    def on_page(self, _e=None):
        """Open (or bring to the front) the window named in page_var."""
        try:
            self.shell.open(self.page_key.get(self.page_var.get(), "checks"))
        except Exception:
            self.log_error("switching page")

    def on_view(self, _e=None):
        SETTINGS["view"] = self.view_var.get()
        save_json("settings.json", SETTINGS)
        self.rebuild_tree(in_place=True)

    def copy_name(self, rec, announce=False):
        """Put the item's name on the clipboard (and remember it, so it isn't mistaken for a new item)."""
        name = rec["item"]["name"]
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(name)
            self.last_clip = self.own_clip = name
        except tk.TclError:
            return
        if announce:
            self.status_text, self.status_until = f"Copied \"{name}\" - Ctrl+V in your stash search", time.time() + 6

    def mark_selected(self, mark):
        sel = [int(i) for i in self.tree.selection()]
        if not sel:
            return
        recs = [self.records[r] for r in sel if r in self.records]
        if mark in ("listed", "removed", "sold") and recs and all(r.get("mark", "new") == mark for r in recs):
            mark = "new"                                  # already listed / removed: the button switches it back (1.35)
        typed_sold = ""
        if mark == "sold":                                # 2.21.0: what it really sold for
            typed_sold = (getattr(self, "sold_var", None).get().strip() if getattr(self, "sold_var", None) else "")
            if len(sel) != 1 or not parse_price(typed_sold):
                return self._say("Type what it sold for in the item's panel, like 3 div, 150 chaos or 40 ex, then press "
                                 "Mark as sold.", 10)
        self.undo = [(r["id"], r.get("mark", "new"), r.get("list_price")) for r in recs]
        self.undo_deleted = []
        self.undo_btn.config(state="normal")
        word = {"listed": "listed", "removed": "removed", "sold": f"sold for {typed_sold}", "new": "not listed"}[mark]
        self._say(f"Marked {len(recs)} item{'s' if len(recs) != 1 else ''} as {word}. Ctrl+Z or Undo puts it back.", 12)
        typed = ""
        if mark == "listed" and len(sel) == 1 and self.price_var is not None:
            typed = self.price_var.get().strip()
        kids = list(self.tree.get_children())
        first = min(kids.index(str(r)) for r in sel if str(r) in kids)
        for rid in sel:
            rec = self.records.get(rid)
            if not rec:
                continue
            if rec.get("mark") == "sold" and mark != "sold":     # unmarked: that sale isn't learned from any more
                MARKET.forget_sale(rec["item"])
            rec["mark"] = mark
            VALUE_LOG.mark(rec)
            if mark == "sold":                                    # 2.21.0: a real sale - the Mod book learns from it
                rec["sold_price"] = typed_sold
                MARKET.save_sale(rec["item"], parse_price(typed_sold), typed_sold)
            if mark == "listed":
                rec["list_price"] = typed or (fmt_div(rec["est"]) if rec.get("est") is not None and not rec.get("skip") else "")
                div = parse_price(rec["list_price"])              # remembered in market.db: a hint on similar items later
                if div:
                    MARKET.save_listed(rec["item"], rec.get("est") if not rec.get("skip") else None, div)
            if self.visible(rec):
                self.update_row(rid)
            elif self.tree.exists(str(rid)):
                self.tree.delete(str(rid))
        self.dirty = True
        self.value_log_save_soon()
        self.update_total()
        left = list(self.tree.get_children())
        if any(str(r) in left for r in sel):                  # still visible (Show: All) - just refresh the panel
            self.refresh_detail_if_selected(sel[0])
        elif left:                                            # move on to the next item in the list
            nxt = left[min(first, len(left) - 1)]
            self.tree.selection_set(nxt)
            self.tree.see(nxt)
        else:
            self.show_detail(None)
        self.update_mark_buttons()

    def undo_mark(self):
        """Put the items of the last Mark listed / removed back the way they were, and select them again
        (2.0 beta 19: or the items you just deleted)."""
        if getattr(self, "undo_deleted", None):
            back = []
            for rid, rec in self.undo_deleted:
                self.records[rid] = rec
                if rec.get("raw"):
                    self.seen_texts[hash(rec["raw"].strip())] = rid
                back.append(str(rid))
            self.undo_deleted = []
            self.undo_btn.config(state="disabled")
            self.dirty = True
            self.empty_lbl.place_forget()
            self.rebuild_tree()
            self.update_total()
            shown = [i for i in back if self.tree.exists(i)]
            if shown:
                self.tree.selection_set(shown)
                self.tree.see(shown[0])
            return self._say(f"Undone: {len(back)} item{'s' if len(back) != 1 else ''} back in the list.", 10)
        if not self.undo:
            return self._say("Nothing to undo.", 6)
        back = []
        for rid, mark, lp in self.undo:
            rec = self.records.get(rid)
            if not rec:
                continue
            rec["mark"] = mark
            VALUE_LOG.mark(rec)
            if lp is None:
                rec.pop("list_price", None)
            else:
                rec["list_price"] = lp
            back.append(str(rid))
        self.undo = []
        self.undo_btn.config(state="disabled")
        self.dirty = True
        self.rebuild_tree()
        shown = [i for i in back if self.tree.exists(i)]
        if shown:
            self.tree.selection_set(shown)
            self.tree.see(shown[0])
        self.update_mark_buttons()
        self._say(f"Undone: {len(back)} item{'s' if len(back) != 1 else ''} back as before"
                  + ("" if len(shown) == len(back) else " (some are hidden by the Show filter)") + ".", 10)

    def update_mark_buttons(self):
        """The toolbar buttons say what they will do: mark, or switch back."""
        recs = [self.records[int(i)] for i in self.tree.selection() if int(i) in self.records]
        for btn, mark, on, off in ((self.mark_btn, "listed", "✔ Mark listed", "↺ Unmark listed"),
                                   (self.remove_btn, "removed", "✖ Mark removed", "↺ Unmark removed"),
                                   (getattr(self, "item_mark_btn", None), "listed", "✔ Mark listed", "↺ Unmark listed")):
            if btn is None:
                continue
            btn.config(text=off if recs and all(r.get("mark", "new") == mark for r in recs) else on)
        for btn in (getattr(self, "mark_btn", None), getattr(self, "remove_btn", None),
                    getattr(self, "delete_btn", None)):        # P1 (2.103.0): they act on the picked rows - lit only then
            if btn is not None:
                btn.config(state="normal" if recs else "disabled")

    def toggle_mod(self, rec, mod, checked):
        for m in self.hybrid_lines(rec, mod):            # 3.3.0 owner: a hybrid's lines are one mod - tick both
            g = impact_key(norm(m["text"]))              # what the Mod rules tab says for every tablet
            self.set_item_impact(rec, m, ("normal" if g == "ignore" else g) if checked else "ignore")

    @staticmethod
    def hybrid_lines(rec, mod):
        """The lines of the mod this line belongs to: two for a hybrid ("Angel's": % increased Energy Shield and
        + maximum Mana under one header), else the line itself."""
        mid = mod.get("mid")
        if mid is None or mod.get("kind") not in ("Prefix", "Suffix"):
            return [mod]
        lines = [m for m in (rec.get("item") or {}).get("mods") or [] if m.get("mid") == mid]
        return lines if mod in lines else [mod]

    def card_changed(self, rec):
        """2.88.2 (feedback): on Price Checks / Favorites a change on the card waits for Search; the card
        says so. Bulk Pricing prices it again immediately, as before."""
        if rec.get("src") in ("pc", "fav"):
            rec["changed"] = True
            self.dirty = True
            if getattr(self, "_card_quiet", False):       # 2.103.3: the row is painted in place
                return self.fav_rec_changed(rec, redraw=False) if rec.get("src") == "fav" else None
            if rec.get("src") == "pc" and rec["id"] == getattr(self, "pc_rid", None):
                return self.pc_show(rec, card_only=True)    # 2.103.2: the listings stay (they flickered)
            if rec.get("src") == "fav":                     # 2.103.3: the listings stay (they flickered)
                return self.fav_rec_changed(rec, card_only=True)
            return self.refresh_detail_if_selected(rec["id"])
        # 2.108.0 (feedback: Bulk Pricing searched on every tick and redrew the card): Bulk Pricing waits for
        # Search again too, and a tick is painted in place - as on Price Checks
        rec["changed"] = True
        self.dirty = True
        if getattr(self, "_card_quiet", False):
            return None
        if getattr(self, "shown_rec", None) is rec:
            return self.show_detail(rec)
        return None

    def set_item_impact(self, rec, mod, imp):
        """Tick / untick / star a mod on this one item only (pack size is worth money on some tablets, not all).
        2.79.2 (feedback: nothing was clickable under stat filters): the override goes only when it matches what
        this mod would be anyway on this item - gear mods the price check left out (filler, low tier) can be ticked."""
        from .trade import ov_key
        k = ov_key(mod)
        ov = rec.setdefault("ov", {})
        mine = ov.pop(k, None)
        default = mod_impact(rec, mod)
        if mine is not None:
            ov[k] = mine
        if imp == default:
            ov.pop(k, None)
        else:
            ov[k] = imp
        self.dirty = True
        self.card_changed(rec)

    def flash_window(self):
        """Make the taskbar button flash and put the result in the title, so you notice even while in game."""
        n = sum(1 for r in self.records.values() if r["state"] == "done")
        self.root.title(f"✔ Pricing finished ({n} priced) - {APP_TITLE}")
        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
                ctypes.windll.user32.FlashWindow(hwnd, True)
            except Exception:
                buglog.caught()

    @property
    def search_buttons(self):
        """r194: every Search button's look while its search runs or waits (ui/searchbtn.py), made on first use."""
        sb = self.__dict__.get("_search_buttons")
        if sb is None:
            from .ui.searchbtn import SearchButtons
            sb = self.__dict__["_search_buttons"] = SearchButtons(self.search_busy, LIMITER.state)
        return sb

    def search_busy(self, rid):
        """This item's search is waiting or running: its Search buttons are gray and another press does nothing."""
        busy = getattr(getattr(self, "engine", None), "busy", None)
        return bool(busy(rid)) if busy is not None else False

    def search_press(self, rids):
        """A Search button, key or menu item: items whose search already waits or runs are left out, so a second
        press sends and queues nothing (online/searchgate.py). The rest go to reprice, which keeps every rate rule."""
        from .online import searchgate
        todo = [r for r in rids if searchgate.may_start(self.search_busy(r))]
        if todo:
            self.reprice(todo)
        return todo

    def reprice(self, rids):
        said = rate_blocked_text()
        if said:                                                 # rate limited: nothing is sent or queued - the
            self.status_text, self.status_until = said, time.time() + 8      # press comes again after the wait
            return
        if getattr(self.engine, "rate_stopped", False):          # a Search after a 429 is the press that goes on
            self.engine.rate_stopped = False
            self.toggle_pause(set_to=False)
        for rid in rids:
            rec = self.records.get(rid)
            if not rec:
                continue
            rec["state"] = "queued"
            pc = rec.get("src") in ("pc", "fav")                 # 2.80.0: Price Checks go first (2.84.0: Favorites)
            if pc:                                               # 2.87.0: a new Search replaces its older one
                rec["gen"] = rec.get("gen", 0) + 1
            rec.pop("changed", None)
            rec.pop("rating_changed", None)
            self.batch_ids.add(rid)
            self.update_row(rid)
            self.refresh_detail_if_selected(rid)
            self.engine.add(0 if pc else (2 if rec["resolved"] else 1), "price" if rec["resolved"] else "resolve", rid)
        if getattr(self, "notes", {}).get("rating"):              # (one fewer Rating changed)
            self.rating_note()

    # ---------------- 3.0.7: nothing searches by itself (GGG policy) - old prices get a note and a button
    def notes_banner(self, parent, before):
        """A one-line note with one button above a list (Prices are from <old league> / Rating changed on N items).
        Hidden while there is nothing to say."""
        P2 = C["panel2"]
        fr = tk.Frame(parent, bg=P2)
        btn = ttk.Button(fr, text="")                  # packed first: a narrow page shortens the words, never
        btn.pack(side="right", padx=(8, 12), pady=4)   # the button
        lbl = tk.Label(fr, text="", anchor="w", bg=P2, fg=C["text"], font=("Segoe UI", 9), padx=12, pady=4)
        lbl.pack(side="left", fill="x", expand=True)
        self.note_frames = getattr(self, "note_frames", []) + [(fr, lbl, btn, before)]
        self.notes_paint()
        return fr

    def notes_set(self, kind, text=None, button=None, fn=None):
        """Say it (or, with no text, take it back). The newest note shows."""
        notes = self.__dict__.setdefault("notes", {})
        notes.pop(kind, None)
        if text:
            notes[kind] = (text, button, fn)
        self.notes_paint()

    def notes_paint(self):
        notes = getattr(self, "notes", {})
        text, button, fn = notes[list(notes)[-1]] if notes else ("", "", None)
        for fr, lbl, btn, before in getattr(self, "note_frames", []):
            try:
                if not text:
                    if fr.winfo_ismapped():
                        fr.pack_forget()
                    continue
                if lbl.cget("text") != text:
                    lbl.config(text=text)
                if str(btn.cget("text")) != button:
                    btn.config(text=button)
                btn.config(command=fn)
                if not fr.winfo_ismapped():
                    fr.pack(fill="x", padx=8, pady=(0, 4), before=before)
            except tk.TclError:
                pass

    def rating_changed(self, rids):
        """A mod's rating or a rule changed: the items that have it are marked Rating changed, and Re-price N items
        (one press) searches them. Nothing is searched here."""
        for rid in rids:
            rec = self.records.get(rid)
            if rec is not None:
                rec["rating_changed"] = True
                self.update_row(rid)
                self.refresh_detail_if_selected(rid)
        self.rating_note()
        self.dirty = True

    def rating_note(self):
        ids = [rid for rid, r in self.records.items() if r.get("rating_changed")]
        if not ids:
            return self.notes_set("rating")
        n = len(ids)                                     # 3.4.1 owner: no button for several items - one search
        self.notes_set("rating", f"Rating changed on {n} item{'s' if n != 1 else ''}")      # is one press

    def on_listing_rules(self, _e=None):
        SETTINGS["status"], SETTINGS["age"] = self.status_var.get(), self.age_var.get()
        save_json("settings.json", SETTINGS)
        self.pc_rules_text()
        self.status_text = "Search rules changed. New items use them; Search again refreshes one."
        self.status_until = time.time() + 25

    # ---------------- saving the list between sessions
    _session_lock = threading.Lock()

    def save_session(self, background=False):
        """Price checks list -> session.json. 2.25.1: with background=True the file is written on another thread -
        a long list took seconds to write, and the app froze every few seconds while prices came in."""
        try:
            recs = []
            for rec in list(self.records.values()):
                r = dict(rec)
                it = dict(rec["item"])
                it["mods"] = [{**m, "flags": sorted(m["flags"])} for m in rec["item"]["mods"]]
                r["item"] = it
                if rec.get("src") in ("pc", "fav"):        # 2.87.0: Recent keeps its listings over a restart
                    from .trade import RAW_LISTINGS, scrub_raw
                    ids = [i for st in rec.get("stages") or [] for i in st.get("ids") or []]
                    r["_raw"] = [scrub_raw(RAW_LISTINGS[i]) for i in dict.fromkeys(ids) if i in RAW_LISTINGS][:20]
                recs.append(r)
            data = {"next_id": self.next_id, "records": recs}
        except Exception:
            return                          # the engine was editing an item at that moment - try again shortly
        self.dirty, self.last_save = False, time.time()

        def write():
            with self._session_lock:          # one write at a time, newest last
                try:
                    save_json("session.json", data)
                except Exception:
                    self.dirty = True
        if background:
            if getattr(self, "_session_thread", None) is not None and self._session_thread.is_alive():
                self.dirty = True             # still writing the last one: try again in a few seconds
                return
            self._session_thread = threading.Thread(target=write, daemon=True)
            self._session_thread.start()
        else:
            t = getattr(self, "_session_thread", None)
            if t is not None and t.is_alive():
                t.join(10)
            write()

    def load_session(self):
        data = load_json("session.json", {})
        for r in data.get("records", []):
            try:
                for m in r["item"]["mods"]:
                    m["flags"] = set(m.get("flags", []))
                r["prices"] = [tuple(p) for p in r.get("prices", [])]
                r.setdefault("mark", "new")
                if not r["item"].get("ilvl") and r.get("raw"):  # 2.73.5: saved before 2.73.2 read it - from the copy
                    m = re.search(r"^Item Level:\s*(\d+)", r["raw"], re.M)
                    r["item"]["ilvl"] = int(m.group(1)) if m else None
                if r.get("src") == "ledger":                  # (a Strat Tracker item that was still being priced)
                    continue
                raw = r.pop("_raw", None)
                if raw:                                       # 2.87.0: a Price Checks item's listings, as they were
                    from .trade import keep_raw
                    for e in raw:
                        keep_raw(e)
                self.records[int(r["id"])] = r
                if r.get("state") in ("queued", "pricing"):      # was still waiting when the app closed:
                    r["state"] = "idle"                          # Not priced - nothing is searched at the start
                    r.pop("held", None)                          # (Re-price searches it)
            except Exception:
                continue
        self.next_id = max([int(data.get("next_id", 1))] + [rid + 1 for rid in self.records])
        if any(r.get("rating_changed") for r in self.records.values()):
            self.rating_note()
        self.seen_texts = {hash(r["raw"].strip()): rid for rid, r in self.records.items() if r.get("raw")}
        self.rebuild_tree()
        try:                                                  # 2.87.0 (feedback: Recent was empty after a restart):
            recs = self.pc_recs()                             # the page was built before the list was read
            self.pc_refresh_hist()
            if recs and not self.records.get(getattr(self, "pc_rid", None)):
                self.pc_show(recs[0])
        except Exception:
            self.log_error("Price Checks' Recent")

    # ---------------- mod rules tab
    def build_rules_page(self, tab, cat):
        ns = types.SimpleNamespace(cat=cat, keys={}, filt=tk.StringVar())
        self.rt[cat] = ns
        ns.filt.trace_add("write", lambda *a: self.refresh_rules(cat))
        # 2.114.0 (P8, feedback: make Tier the only rating): one rating, S-F - S / A = High (always searched),
        # B / C / D = Normal, F = Ignore - as on Gear rules. (Impact and its High / Normal / Ignore buttons are gone.)
        rbar = tk.Frame(tab, bg=C["panel"], padx=8, pady=8)
        rbar.pack(fill="x")
        tk.Label(rbar, text="Filter", bg=C["panel"], fg=C["muted"]).pack(side="left", padx=(0, 8))
        fieldmark.nolinks(ttk.Entry(rbar, textvariable=ns.filt, width=18)).pack(side="left")
        ttk.Button(rbar, text="Rate mods one at a time ›",               # 2.96.0 (2.120.0: opens Rate Mods)
                   command=lambda c=cat: self.rm_open(c)).pack(side="left", padx=(16, 0))
        more = ttk.Button(rbar, text="More ▾", style="Quiet.TButton")
        more.configure(command=lambda b=more, c=cat: self.mb_more(b, c))
        more.pack(side="right")
        tbar = tk.Frame(tab, bg=C["panel"], padx=8)
        tbar.pack(fill="x")
        tk.Label(tbar, text="Rate selected:", bg=C["panel"], fg=C["muted"]).pack(side="left", padx=(0, 8))
        ns.rate_btns = []                               # i0543: grayed until a row is picked
        for t in SHOWN_TIERS:
            tb_ = ttk.Button(tbar, text=t, width=3, command=lambda t=t: self.tiers_selected(t), state="disabled")
            tb_.pack(side="left", padx=(0, 4))
            ns.rate_btns.append(tb_)
            if t == TIER_F:
                Tooltip(tb_, F_TIP)
        tb_ = ttk.Button(tbar, text="Clear", command=lambda: self.tiers_selected(None), style="Quiet.TButton",
                         state="disabled")
        tb_.pack(side="left", padx=(4, 0))
        ns.rate_btns.append(tb_)
        help_ = tk.Label(tab, text="S and A are always searched, F never. With no exact match, D mods drop first, then C.", bg=C["panel"], fg=C["muted"], font=("Segoe UI", 9),
                 anchor="w", justify="left", wraplength=900, padx=12)
        help_.pack(fill="x", pady=(8, 0))
        help_.bind("<Configure>", lambda e, l=help_: l.config(wraplength=max(300, e.width - 24)))
        if cat in SCOPED_CATS:                           # 2.6.0: what these rules are for
            tk.Label(tab, text={"waystone": "Waystones are priced on their numbers, like pack size and rarity, not their "
                                            "mods. Rate the mods you want or don't want, and Regex uses it: ★ on the "
                                            "mod, and ★ Select valuable.",
                                "relic": "Rate the relic mods you're after. Regex marks them ★ and ★ Select valuable "
                                         "picks them; Market Insights lists them."}[cat],
                     bg=C["panel"], fg=C["muted"], anchor="w", justify="left", wraplength=760, padx=12,
                     font=("Segoe UI", 9)).pack(fill="x")
        bar = SectionBar(tab, {"tablet": "Tablet mods", "jewel": "Jewel mods", "waystone": "Waystone mods",
                               "relic": "Relic mods"}.get(cat, "Mods"))     # 2.69.0
        bar.pack(fill="x", padx=8, pady=(8, 0))
        ns.info = BarNote(bar)                          # 2.114.0: the counts sit in the section's strip

        rvp = Viewport(tab)
        rvp.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        rtab = rvp.body
        ns.tv = ttk.Treeview(rtab, columns=("tier", "type", "mod", "on", "learned"), show="headings",
                             selectmode="extended")
        for cid, title, w, anchor in (("tier", "Rating", 80, "w"), ("type", "Type", 70, "w"),
                                      ("mod", "Mod", 420, "w"), ("on", "Found on", 150 if cat == "tablet" else 260, "w"),
                                      ("learned", "Learned", 210, "w")):
            ns.tv.heading(cid, text=title)
            ns.tv.column(cid, width=w, anchor=anchor, stretch=(cid == "mod"))
        sortable(ns.tv, {"tier": "rank", "type": "word", "mod": "word", "on": "word", "learned": "word"})
        rsb = ttk.Scrollbar(rtab, orient="vertical", command=ns.tv.yview)
        ns.tv.configure(yscrollcommand=rsb.set)
        rsb.pack(side="right", fill="y")
        ns.tv.pack(fill="both", expand=True)
        ns.tv.tag_configure("high", foreground=C["good"])
        ns.tv.tag_configure("ignore", foreground=C["muted"])
        ns.tv.bind("<Double-1>", lambda e, c=cat: self.cycle_rule(e, c))
        ns.tv.bind("<<TreeviewSelect>>", lambda e, n=ns: rate_btns_state(n), add="+")
        if cat in SCOPED_CATS:
            ns.tv.heading("on", text="Tiers" if cat == "waystone" else "Relic sizes")
            ns.tv["displaycolumns"] = ("tier", "type", "mod", "on")           # nothing is learned for these
        self.list_register("modbook", ns.tv)                                      # 2.4.0: Ctrl+A, Shift / Ctrl+click

    def run_migrations(self):
        """The app's one-time changes not done on this PC yet (soe2/migrations.py, stage "app") - rules, Mod book."""
        from . import migrations
        migrations.run(SETTINGS, "app", lambda: save_json("settings.json", SETTINGS))

    MB_TABS = (("tablet", "Tablet rules"), ("jewel", "Jewel rules"), ("waystone", "Waystone rules"),
               ("relic", "Relic rules"), ("gear", "Gear rules"), ("unique", "Unique rules"))

    def rules_cat(self):
        """Which rules page is showing: 'tablet', 'jewel', 'waystone', 'relic', 'gear' or 'unique'."""
        try:
            i = self.mb_nb.index(self.mb_nb.select())
            return self.MB_TABS[i][0] if 0 <= i < len(self.MB_TABS) else "tablet"
        except Exception:
            return "tablet"

    def refresh_rules(self, cat=None):
        for c in ((cat,) if cat else [c for c, _t in self.MB_TABS]):
            if c in self.rt:
                if c in ("gear", "unique"):
                    self._refresh_picker_rules(c)
                else:
                    self._refresh_rules(c)

    def _refresh_scoped_rules(self, cat):
        """2.6.0: the Waystone / Relic rules page - every mod from the game data (regexdata.json, RePoE), one row per
        mod (a two-line mod is one row, and its rule covers both lines)."""
        from . import regex as R
        ns = self.rt[cat]
        q = ns.filt.get().lower().strip()
        keep = {tuple(ns.keys.get(i) or ()) for i in ns.tv.selection()}
        ns.tv.delete(*ns.tv.get_children())
        ns.keys = {}
        order = {"high": 0, "normal": 1, "ignore": 2}
        every = {t for m in R.mods(cat) for t in m.get("tags") or []} - {"Any"}
        rows = []
        for m in R.mods(cat):
            lines = m.get("lines") or [m["line"]]
            keys = [rule_key(cat, norm(l)) for l in lines]
            text = " / ".join(l[:1].upper() + l[1:] for l in lines)
            if q and q not in text.lower():
                continue
            imp = max((impact_key(k) for k in keys), key=lambda i: -order[i])
            tags = set(m.get("tags") or [])
            on = ("All" if not tags or "Any" in tags or tags >= every else
                  ", ".join(sorted(tags, key=lambda t: (len(t), t))))
            rows.append((order[imp], text.lower(), keys, text, imp, (m.get("side") or "").title(), on))
        for n, (_o, _t, keys, text, imp, side, on) in enumerate(sorted(rows)):
            iid = f"r{n}"
            ns.keys[iid] = keys
            ns.tv.insert("", "end", iid=iid, values=(self.mb_rating(keys), side, text, on, ""),
                         tags=(imp,) if imp != "normal" else ())
            if tuple(keys) in keep:
                ns.tv.selection_add(iid)
        counts = {i: sum(1 for r in rows if r[4] == i) for i in IMPACTS}
        ns.info.config(text=self.mb_counts(counts) + ("" if rows or q else "  ·  regexdata.json not found"))

    def _refresh_rules(self, cat):
        if cat in SCOPED_CATS:
            return self._refresh_scoped_rules(cat)
        ns = self.rt[cat]
        src, kind_src = (TABS, TAB_KINDS) if cat == "tablet" else (JEWELS, JEWEL_KINDS)
        q = ns.filt.get().lower().strip()
        known = {k: [v[0], set(v[1])] for k, v in src.items()}

        def short(base):
            return base.replace(" Tablet", "")

        def add(text, base):
            if not text:
                return
            k = norm(text)
            if mod_cat(k, base) != cat:
                return
            known.setdefault(k, [pretty(text), set()])[1].add(short(base))
        kinds = {k: set(v) for k, v in kind_src.items()}
        for rec in list(self.records.values()):
            for m in rec["item"]["mods"]:
                add(m["text"], rec["item"]["base"])
                if m.get("kind") in ("Prefix", "Suffix") and mod_cat(norm(m["text"]), rec["item"]["base"]) == cat:
                    kinds.setdefault(norm(m["text"]), set()).add(m["kind"])
        for e in list(MODBOOK.values()):
            add(e.get("text", ""), e.get("base", ""))
        every = {t for _, ts in src.values() for t in ts}
        keep = {ns.keys.get(i) for i in ns.tv.selection()}
        ns.tv.delete(*ns.tv.get_children())
        ns.keys = {}
        order = {"high": 0, "normal": 1, "ignore": 2}
        rows = [(order[impact_key(k)], text.lower(), k, text, types) for k, (text, types) in known.items()
                if not q or q in text.lower()]
        for n, (_, _, k, text, types) in enumerate(sorted(rows)):
            imp = impact_key(k)
            on = ("All tablets" if cat == "tablet" else "All jewels") if every and types >= every else ", ".join(sorted(types))
            iid = f"r{n}"
            ns.keys[iid] = k
            kd = kinds.get(k, set())
            li = learned_info(k)
            if li and li["tier"] == "high":
                learned = (f"High (community: {li['lift']:.1f}x, {li['n']} listings)" if li.get("from") == "community" else
                           ("High (carried over from " + li["from"] + ")") if li.get("from") else
                           f"High ({li['lift']:.1f}x, {li['n']} listings)")
                if RULES.get(k) == "ignore":
                    learned = "⚠ " + learned + " - you ignore it"
            elif k in COMMUNITY_ACTIVE:
                from .mods import BOARD_RATED
                learned = (f"Community ★ ({BOARD_RATED[k][0]} of {BOARD_RATED[k][1]} players)" if k in BOARD_RATED
                           else f"Shared by {len(COMMUNITY[k]['from'])}")
            elif k in COMMUNITY_DISAGREE:
                learned = "Shared - your data disagrees"
            else:
                learned = ""
            ns.tv.insert("", "end", iid=iid, values=(self.mb_rating([k]), "/".join(sorted(kd)) if len(kd) == 1 else ("Both" if kd else ""), text, on, learned or "-"),
                                 tags=(imp,) if imp != "normal" else ())
            if k in keep:
                ns.tv.selection_add(iid)
        counts = {i: sum(1 for k in known if impact_key(k) == i) for i in IMPACTS}
        ns.info.config(text=self.mb_counts(counts) + ("" if src else f"  ·  modlists.json not found - put it in {DATA_DIR} or next to the app and restart"))

    @staticmethod
    def mb_counts(counts):
        """2.114.0: the strip's note, by rating: S and A searched, B to D kept, F ignored. d63 owner words."""
        return f"{counts['high']} searched · {counts['normal']} kept · {counts['ignore']} ignored"

    @staticmethod
    def mb_rating(keys):
        """2.114.0: a row's one rating: S-D, F (ignored), with "· auto" when it's the app's own (you haven't rated it).
        A waystone / relic row can hold several lines: the best of them."""
        best = None
        for k in keys:
            t = tier_key(k) or TIER_F
            if best is None or SHOWN_TIERS.index(t) < SHOWN_TIERS.index(best[0]):
                best = (t, k)
        if best is None:
            return ""
        t, k = best
        return t if (k in RULES or k in TIERS) else f"{t}, set by the app"

    def mb_more(self, btn, cat):
        """2.114.0: Export / Import (and Remove imported) - used now and then, so under More."""
        from .listkit import _menu
        m = _menu(btn)                                   # (the app's menu look, as on right-click menus)
        m.add_command(label="Export rules…", command=self.export_rules)
        m.add_command(label="Import rules…", command=self.import_rules)
        if cat not in SCOPED_CATS and any(mod_cat(k) == cat for k in COMMUNITY):     # (votes imported before 2.20.0)
            m.add_separator()
            m.add_command(label="Remove imported", command=self.clear_imported_rules)
        try:
            m.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height())
        finally:
            m.grab_release()

    # ---------------- sharing rules with other people
    def _say(self, text, secs=30):
        self.status_text = text
        self.status_until = time.time() + secs

    def rules_of_cat(self, cat):
        """{rule key: impact} of YOUR rules for this page's kind of mod."""
        if cat in SCOPED_CATS:
            return {k: v for k, v in RULES.items() if scoped(k) == cat}
        return {k: v for k, v in RULES.items() if not scoped(k) and mod_cat(k) == cat}

    def export_rules(self):
        """2.20.0: write your rules for this page (High / Normal / Ignore and tiers) to a file - to keep, move to another
        PC or give to a friend. Import rules reads it back. (Before 2.20.0 only High mods went out, as 'votes'.)"""
        if not SETTINGS.get("share_id"):
            SETTINGS["share_id"] = "%08x" % random.getrandbits(32)
            save_json("settings.json", SETTINGS)
        cat = self.rules_cat()
        rules = self.rules_of_cat(cat)
        tiers = {k: t for k, t in TIERS.items() if (scoped(k) == cat if cat in SCOPED_CATS else
                                                   not scoped(k) and mod_cat(k) == cat)}
        if not rules and not tiers:
            self.app_toast(f"You haven't set any {cat} mod rules yet.", "Export rules")
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile=f"my_{cat}_mod_rules.json",
                                            filetypes=[("Mod rules", "*.json")])
        if not path:
            return
        high = [{"text": (TABS.get(k) or JEWELS.get(k) or [pretty(k.split(":", 1)[-1])])[0], "source": "my rule"}
                for k, v in rules.items() if v == "high"]
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"app": "StashOfExile2", "format": 2, "id": SETTINGS["share_id"],
                           "exported": time.strftime("%Y-%m-%d"), "league": SETTINGS.get("league", ""),
                           "category": cat, "rules": rules, "tiers": tiers,
                           "high": high}, f, indent=1, ensure_ascii=False)        # "high": what older versions read
        except Exception as e:
            self.app_toast(f"Could not save the file: {e}", "Export rules", kind="error")
            return
        n = {i: sum(1 for v in rules.values() if v == i) for i in IMPACTS}
        self._say(f"Exported {len(rules)} {cat} rules ({n['high']} high, {n['normal']} normal, {n['ignore']} ignored)"
                  + (f" and {len(tiers)} tiers" if tiers else "") + f" to {os.path.basename(path)}.", 15)

    @staticmethod
    def read_rules_file(path):
        """-> (category or None, {rule key: impact}, {rule key: tier}). Raises ValueError for a file that isn't one."""
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict) or d.get("app") != "StashOfExile2":
            raise ValueError("not a StashOfExile2 rules file")
        cat = d.get("category") if d.get("category") in ("tablet", "jewel", "waystone", "relic") else None
        rules, tiers = {}, {}
        if isinstance(d.get("rules"), dict):                             # 2.20.0 files: everything, by rule key
            for k, v in d["rules"].items():
                if isinstance(k, str) and v in IMPACTS:
                    rules[k] = v
            for k, t in (d.get("tiers") or {}).items():
                if isinstance(k, str) and t in TIER_ORDER:
                    tiers[k] = t
        elif isinstance(d.get("high"), list):                            # older files: a list of High mods
            if len(d["high"]) > SHARE_MAX_HIGH * 4:
                raise ValueError(f"claims {len(d['high'])} high mods, looks wrong")
            for e in d["high"]:
                t = e.get("text") if isinstance(e, dict) else e if isinstance(e, str) else None
                if isinstance(t, str) and t.strip():
                    rules[rule_key(cat, norm(t)) if cat in SCOPED_CATS else norm(t)] = "high"
        else:
            raise ValueError("has no rules in it")
        fixed = {}
        for k, v in rules.items():                                      # older wording -> today's
            head = scoped(k)
            body = k.split(":", 1)[1] if head else k
            fixed[f"{head}:{current_key(body)}" if head else current_key(body)] = v
        return cat, fixed, tiers

    def import_rules(self):
        """2.20.0: read rule files (your own export, or a friend's) INTO your Mod book. Rules you already have that say
        something else are kept unless you choose to take the file's. (Before 2.20.0 an import only added 'votes' that
        could be outvoted by your own data, and your own export was refused - so it looked like nothing happened.)"""
        paths = filedialog.askopenfilenames(filetypes=[("Mod rules", "*.json")])
        if not paths:
            return
        incoming, tiers_in, bad = {}, {}, []
        for path in paths:
            try:
                _cat, rules, tiers = self.read_rules_file(path)
            except Exception as e:
                bad.append(f"{os.path.basename(path)}: {e}")
                continue
            incoming.update(rules)
            tiers_in.update(tiers)
        unknown = [k for k in incoming if not (scoped(k) or k in TABS or k in JEWELS or k in TEXT2SID)]
        for k in unknown:
            incoming.pop(k)
        new = {k: v for k, v in incoming.items() if k not in RULES}
        same = [k for k, v in incoming.items() if RULES.get(k) == v]
        differ = {k: v for k, v in incoming.items() if k in RULES and RULES[k] != v}
        take = False
        if differ:
            ans = messagebox.askyesnocancel(
                "Import rules", f"{len(new)} new rule(s) will be added.\n\n{len(differ)} rule(s) in the file differ from "
                                f"yours. Use the file's for those?\n\nYes uses the file's. No keeps yours.")
            if ans is None:
                return
            take = bool(ans)
        for k, v in list(new.items()) + (list(differ.items()) if take else []):
            RULES[k] = v
        t_new = 0
        for k, t in tiers_in.items():
            if (k not in TIERS or take) and TIERS.get(k) != t:
                TIERS[k] = t
                t_new += 1
        save_json("mod_rules.json", RULES)
        save_json("mod_tiers.json", TIERS)
        changed = set(new) | (set(differ) if take else set()) | set(tiers_in)
        self._after_rules_change(changed)
        self.refresh_rules()
        msg = (f"Imported {len(new) + (len(differ) if take else 0)} rule(s) into your Mod Book"
               + (f" and {t_new} tier(s)" if t_new else "") + ".")
        if same:
            msg += f" {len(same)} you already had."
        if differ and not take:
            msg += f" {len(differ)} kept as yours."
        if unknown:
            msg += f" {len(unknown)} unknown mod(s) skipped."
        if bad:
            self.app_toast("Some files were refused:\n" + "\n".join(bad), "Import rules", kind="warning")
        self._say(msg, 30)

    def clear_imported_rules(self):
        cat = self.rules_cat()
        mine = [k for k in COMMUNITY if mod_cat(k) == cat]
        if not mine:
            self.app_toast(f"Nothing imported for {cat} mods.", "Remove imported")
            return
        if not messagebox.askyesno("Remove imported", f"Remove the {len(mine)} imported {cat} mods? Your own rules are not touched."):
            return
        was = set(COMMUNITY_ACTIVE)
        for k in mine:
            del COMMUNITY[k]
        save_json("community_rules.json", COMMUNITY)
        rebuild_community(MARKET)
        self._after_rules_change(was)
        self._say("Imported rules removed.")

    def _after_rules_change(self, keys):
        affected = [rid for rid, rec in self.records.items()
                    if rec.get("mark", "new") == "new" and any(norm(m["text"]) in keys for m in rec["item"]["mods"])]
        if affected:
            self.rating_changed(affected)
        self.refresh_all()
        self.refresh_rules()

    def rules_selected(self, impact):
        ns = self.rt[self.rules_cat()]
        keys = []
        for i in ns.tv.selection():                       # (a waystone / relic row can hold several lines)
            k = ns.keys.get(i)
            keys += k if isinstance(k, list) else [k] if k else []
        self.set_rules(keys, impact)

    def tiers_selected(self, tier):
        """Rate the selected mods S..D, F (= ignore) or None (clear yours: back to the app's own rating), then
        re-price the not-yet-listed items that have them. 2.114.0: the Mod book's only rating (as on Gear rules)."""
        from . import ratemods as RM
        ns = self.rt[self.rules_cat()]
        keys = set()
        for i in ns.tv.selection():
            k = ns.keys.get(i)
            keys |= set(k if isinstance(k, list) else [k] if k else [])
        if not keys:
            return self._say("Select mods first, then pick a rating. Ctrl+A selects all; Shift+click or Ctrl+click selects several.", 8)
        RM.apply(sorted(keys), "ignore" if tier == TIER_F else tier)
        from .ratemods import key_for
        affected = [rid for rid, rec in self.records.items() if rec.get("mark", "new") == "new"
                    and any(norm(m["text"]) in keys or key_for(rec, m) in keys for m in rec["item"]["mods"])]
        if affected:
            self.rating_changed(affected)
        self.refresh_all()
        self.refresh_rules()
        self._say(f"{'Cleared' if tier is None else 'Rated ' + tier} {len(keys)} mod{'s' if len(keys) != 1 else ''}"
                  + (f"; {len(affected)} item(s) marked Rating changed." if affected else "."), 8)

    def cycle_rule(self, event, cat="tablet"):
        ns = self.rt[cat]
        iid = ns.tv.identify_row(event.y)
        if iid in ns.keys:
            k = ns.keys[iid]
            keys = k if isinstance(k, list) else [k]
            from . import ratemods as RM                  # 2.114.0: double-click steps the rating S, A ... F, S
            now = tier_key(keys[0]) or TIER_F
            nxt = SHOWN_TIERS[(SHOWN_TIERS.index(now) + 1) % len(SHOWN_TIERS)]
            RM.apply(keys, "ignore" if nxt == TIER_F else nxt)
            self.gb_reprice(keys)
            self.refresh_all()
            self.refresh_rules()

    def set_rules(self, keys, impact):
        """Change what these mods count for, then re-price the not-yet-listed items that have them."""
        keys = set(keys)
        if not keys:
            return
        for k in keys:
            if impact == auto_impact(k):
                RULES.pop(k, None)
            else:
                RULES[k] = impact
        save_json("mod_rules.json", RULES)
        from .ratemods import key_for
        affected = [rid for rid, rec in self.records.items()
                    if rec.get("mark", "new") == "new" and any(norm(m["text"]) in keys or key_for(rec, m) in keys
                                                               for m in rec["item"]["mods"])]
        if affected:
            self.rating_changed(affected)
        self.refresh_all()
        self.refresh_rules()
        if affected:
            self.status_text, self.status_until = f"{len(affected)} item{'s' if len(affected) != 1 else ''} marked Rating changed - press Re-price", time.time() + 8

    # ---------------- derived data
    def good_mods(self, rec):
        """Mods the data says are valuable: learned as High, or listings carrying them ask at least your 'valuable mod' amount."""
        out = []
        for m in rec["item"]["mods"]:
            if mod_impact(rec, m) == "ignore" or not m.get("sid"):
                continue
            li = learned_info(norm(m["text"]))
            med = MARKET.mod_median(rec["item"]["base"], m["sid"])
            if (li and li["tier"] == "high") or (med is not None and med >= SETTINGS["good_div"]):
                out.append((m, med))
        return out

    def key_mods(self, rec):
        """Mods to highlight: marked High (by you, by default, or learned from the data). Never ignored ones."""
        return [m for m in rec["item"]["mods"] if mod_impact(rec, m) == "high"]

    def update_row(self, rid):
        rec = self.records[rid]
        if not self.tree.exists(str(rid)):           # hidden by the Show filter
            return
        it = rec["item"]
        keys = len(self.key_mods(rec)) if rec["resolved"] else 0
        st = rec["state"]
        stamp = ""
        if st == "done":
            if rec.get("single_only"):                        # Bulk Pricing doesn't search rare or unique gear
                est = "—"
            elif rec.get("skip"):
                est = "low value"
            elif rec.get("nomatch"):
                est = "NO MATCH"
            elif rec.get("manual"):
                est = "CHECK BY HAND"
            elif self.price_manually(rec):
                est = "Price manually"                        # 2.16.0: a low-confidence number isn't shown as a price
            else:
                est = fmt_div(rec["est"]) if rec["est"] is not None else (fmt_price(rec["prices"][0]) if rec["prices"] else "none listed")
                if rec.get("partial") and rec["prices"]:
                    est = "≥ " + est
                elif rec.get("thin") and rec["prices"]:
                    est = "~ " + est
            listings = str(rec["total"])
            match = rec["label"]
            stamp = fmt_stamp(rec.get("priced_at"))
        elif st == "error":
            est, listings, match = "—", "", rec["label"]
        elif st == "idle":                                    # 3.0.7: back from a restart, not searched
            est, listings, match = "—", "", "Not priced"
        elif rec.get("held"):                                 # 2.73.2: paused by hand
            est, listings, match = "⏸", "", "paused - right-click › Resume pricing"
        else:
            est, listings, match = "…", "", "waiting" if st == "queued" else "searching…"
        mark = rec.get("mark", "new")
        tags = []
        if mark == "listed":
            tags.append("listed")
        elif mark == "removed":
            tags.append("removed")
        elif mark == "sold":
            tags.append("sold")
        elif st in ("queued", "pricing"):
            tags.append("pending")
        elif st == "error":
            tags.append("error")
        else:                                                  # owner pick (mockup A): the Item in its rarity color
            r = str(it.get("rarity") or "").lower()
            tags.append("rar_" + (r if r in ("rare", "magic", "unique") else "normal"))
        tags.append("even" if rid % 2 == 0 else "odd")
        # Price Checks' words for how sure (a mark and a word); gear shows its own (2.72.0)
        conf = conf_words(rec.get("conf")) if st == "done" and not rec.get("nomatch") else ""
        stars = "★" * keys if keys else ""                     # 2.24.0: its own column (2.19.0 put it before the name)
        ilvl = it.get("ilvl") or ""                            # 2.73.2
        status = self.MARK_TEXT[mark] or self.price_status(rec)     # P1 (2.103.0): the Status column says where it is
        name = ("▸ " if str(rid) in getattr(self, "_bk_sel_ids", ()) else "") + it["name"]    # (the picked row)
        vals = (self.stash_spot(rec), name, it["base"], status, est, conf, listings, stamp, match, stars, ilvl)
        iid = str(rid)
        if tuple(str(x) for x in self.tree.item(iid, "values")) != tuple(str(x) for x in vals) or \
                tuple(self.tree.item(iid, "tags")) != tuple(tags):  # UI rule 22: only a row that changed
            self.tree.item(iid, values=vals, tags=tags)

    def price_status(self, rec):
        """P1 (2.103.0): an item not marked listed / sold / removed - where its pricing is, in words."""
        st = rec["state"]
        if rec.get("rating_changed") and st not in ("queued", "pricing"):
            return "↻ Rating changed"
        if st == "idle":
            return "– Not priced"
        if st == "done":
            if rec.get("nomatch"):
                return "– No listings"
            if rec.get("manual") or self.price_manually(rec):
                return "! Review"
            return "– Skipped" if rec.get("skip") else "✓ Priced"
        if st == "error":
            return "✗ Error"
        if rec.get("held"):
            return "⏸ Paused"
        return "⏳ Pricing" if st == "pricing" else "⏳ Waiting"

    def on_price_unit(self):
        from .pricefmt import PRICE_UNITS
        SETTINGS["price_unit"] = next((k for k, t in PRICE_UNITS if t == self.unit_var.get()), "auto")
        save_json("settings.json", SETTINGS)
        if getattr(self, "tree", None) is not None:
            self.refresh_all()
            self.update_total()
        for fn in ("refresh_insights", "wealth_fill_items", "tracker_draw"):   # other windows that show prices
            f = getattr(self, fn, None)
            if f:
                try:
                    f()
                except Exception:
                    buglog.caught()
        u = SETTINGS["price_unit"]
        if u not in ("auto", "divine") and not RATES.value(u):
            self._say("No exchange rate for that currency yet. Prices stay in divines until Exchange Rates loads them "
                      "until it has one.", 8)

    def price_manually(self, rec):
        """2.16.0: Low confidence, or a gear item's rough guess: shown as "Price manually" and left out of the total
        (the rough number and why are still in the item's panel)."""
        from .pricefmt import needs_manual_price
        return rec.get("state") == "done" and needs_manual_price(rec)

    def refresh_all(self):
        for rid in list(self.records):
            if self.tree.exists(str(rid)):
                self.update_row(rid)
        sel = self.tree.selection()
        if len(sel) == 1:
            self.show_detail(self.records.get(int(sel[0])))

    def refresh_detail_if_selected(self, rid):
        rec = self.records.get(rid)
        if rec is not None and rec.get("src") == "pc":          # 2.80.0: an item on Price Checks
            if rid == getattr(self, "pc_rid", None):
                self.pc_show(rec)
            return
        if rec is not None and rec.get("src") == "fav":         # 2.84.0: an item favorite
            return self.fav_rec_changed(rec)
        sel = self.tree.selection()
        if len(sel) == 1 and sel[0] == str(rid):
            self.show_detail(self.records[rid])

    def update_total_soon(self, ms=250):
        """2.25.1: the total and the category counts go through every item (2,000+ in a long league): when prices
        arrive one after another, add them up once they pause instead of after each one."""
        if getattr(self, "_total_job", None) is None:
            self._total_job = self.root.after(ms, self._update_total_job)

    def _update_total_job(self):
        self._total_job = None
        self.update_total()

    def batch_done(self):
        recs = [self.records[r] for r in self.batch_ids if r in self.records]
        self.batch_ids = set()
        if not recs:
            return
        ok = [r for r in recs if r["state"] == "done"]
        failed = len(recs) - len(ok)
        total = sum(r["est"] for r in ok if r["est"] is not None)
        worth = [r for r in ok if r["est"] is not None and r["est"] >= SETTINGS["good_div"]]
        best = max(worth, key=lambda r: r["est"], default=None)
        self.status_text = f"✔ Finished pricing {len(recs)} item{'s' if len(recs) != 1 else ''}"
        self.status_until = time.time() + 60
        lines = [f"{len(ok)} priced" + (f", {failed} couldn't be priced" if failed else ""),
                 f"Total ≈ {fmt_div(total)}",
                 f"{len(worth)} worth {SETTINGS['good_div']:g}+ div" + (f"  (best: {best['item']['name']}, {fmt_div(best['est'])})" if best else "")]
        self.flash_window()
        if SETTINGS["popups"] and any(self.pops_for(r) for r in recs):
            self.toast.show("✔ All items checked", lines, C["green"], 15)
        if SETTINGS["sound"] and not all(r.get("src") == "pc" for r in recs):   # (a price check had its own sound)
            try:
                self.play_done_sound()
            except Exception:
                buglog.caught()

    def pace_secs_per_item(self):
        """2.26.2: a first guess at how long one item takes, before any has finished: the pace's search allowance
        (searches per 5 minutes) and about two searches an item."""
        from .net import PACE
        cap = PACE.get("cap300") or 8
        return 300 / cap * 2

    def update_status(self):
        if self.status_text and time.time() > self.status_until:
            self.status_text = ""
        n_items = sum(1 for r in self.records.values() if r["state"] in ("queued", "pricing"))
        pb = getattr(self, "pause_btn", None)                  # i0502 #11: Stop is gray with nothing to stop
        if pb is not None and pb.instate(["disabled"]) == bool(n_items):
            pb.state(["!disabled"] if n_items else ["disabled"])
        parts = []
        if self.status_text:
            parts.append(self.status_text)
        if self.last_heard and not self.status_text and not n_items:
            parts.append("listening - last copy heard " + time.strftime("%H:%M:%S", time.localtime(self.last_heard)))
        if n_items:
            self.was_busy = True
        elif self.was_busy:
            self.was_busy = False
            self.batch_done()
        if not n_items:
            self.done_times.clear()
        eta = ""
        if n_items:
            per = None
            if len(self.done_times) >= 3:
                per = (self.done_times[-1] - self.done_times[0]) / (len(self.done_times) - 1)
                old = SETTINGS.get("price_secs_avg")                # 2.26.2: remembered for next time
                SETTINGS["price_secs_avg"] = round(per if not old else 0.8 * old + 0.2 * per, 1)
            else:                                                   # 2.26.2: no "pricing 215" without a time - an
                per = SETTINGS.get("price_secs_avg") or self.pace_secs_per_item()   # estimate from the start
            if per:
                eta = f" - about {mmss(n_items * per + LIMITER.state()['blocked'])} left"
            parts.append(f"pricing {n_items} item{'s' if n_items != 1 else ''}{eta}")
        # 2.26.0: how long is left - on Bulk Pricing's Items count (its hover), not a chip of its own
        tip = f" (about {eta.split('about ', 1)[1]} at the trade site's pace)" if eta else ""
        if tip != getattr(self, "_bk_eta", ""):
            self._bk_eta = tip
            if hasattr(self, "bk_items_tip"):                       # (only the hover's words)
                self.bk_items_tip.text = getattr(self, "_bk_items_base", "") + tip
        if n_items != getattr(self, "_bk_busy", 0):                 # (Items: n · m still pricing)
            self._bk_busy = n_items
            if hasattr(self, "bk_items_val"):
                self.update_total_soon()
        known = MARKET.mods_known()
        book = f"Mod Book: {known} mods learned" if known else ""       # i0502 #8: not at 0
        if book:
            parts.append(book)
        from . import buglog
        if buglog.debug_on():                           # 2.116.0: Problems › Debug mode (was Developer options)
            st = buglog.STATS
            book = f"{book}   ·   debug: {st['requests']} requests ({st['slow_requests']} slow), see the app's log".lstrip(" ·")
            parts.append(f"debug: {st['requests']} requests ({st['slow_requests']} slow)")
        idle = "   ·   ".join(p for p in ("Ready", book) if p)
        self.status.config(text="   ·   ".join(parts) if (n_items or self.status_text) else idle)

    # ---------------- sorting / selection / actions
    def sort_by(self, col):
        self.sort_rev = (not self.sort_rev) if self.sort_col == col else (col in ("est", "conf", "listings", "priced",
                                                                                   "vmods", "ilvl"))
        self.sort_col = col
        self._apply_sort()
        self.sort_headings()
        self.list_note()

    def sort_headings(self):
        """▲ / ▼ on the column the list is sorted by (2.0 beta 22), so you can see it and click # to go back to the
        order you added the items in."""
        for cid, title, _w, _a in self.COLS:
            arrow = (" ▼" if self.sort_rev else " ▲") if cid == self.sort_col else ""
            self.tree.heading(cid, text=title + arrow)

    # ---------------- 2.87.0: an item that kept its place in a stash tab (an older list's "pos": stash x / y) is
    # listed down each column, columns left to right. The # column shows the place (C3 R5 = column 3, row 5).
    def stash_key(self, rec):
        pos = rec.get("pos")
        if not pos:
            return (1, 0, 0, rec["id"])
        x, y = pos
        return (0, x, y, rec["id"])

    def stash_spot(self, rec):
        pos = rec.get("pos")
        return f"C{pos[0] + 1} R{pos[1] + 1}" if pos else rec["id"]

    def sort_added(self):
        self.sort_col, self.sort_rev = "added", False
        self._apply_sort()
        self.sort_headings()
        self.list_note()

    def _apply_sort(self):
        col = self.sort_col
        if not col:
            return

        def key(rid):
            rec = self.records[int(rid)]
            if col == "added":                                 # 2.0 beta 22: the order you copied them in
                return self.stash_key(rec)                      # (2.87.0: an older list's place in a tab)
            if col == "est":
                return rec["est"] if rec["est"] is not None else -1
            if col == "conf":
                return {"High": 3, "Medium": 2, "Low": 1}.get(rec.get("conf"), 0)
            if col == "listings":
                return rec["total"]
            if col == "priced":
                return rec.get("priced_at") or 0
            if col == "name":
                return rec["item"]["name"].lower()
            if col == "type":
                return rec["item"]["base"].lower()
            if col == "mark":
                return rec.get("mark", "new")
            if col == "vmods":
                return len(self.key_mods(rec)) if rec.get("resolved") else 0
            if col == "ilvl":
                return rec["item"].get("ilvl") or 0
            return rec["label"].lower()
        ids = sorted(self.tree.get_children(), key=key, reverse=self.sort_rev)
        for i, iid in enumerate(ids):
            self.tree.move(iid, "", i)

    def _on_select_soon(self, _e=None):
        """2.3.0: the selection changes once per row when many rows are deleted (or selected) at the same time, and each change
        rebuilt the item panel - deleting 150 items took seconds. Now the panel is rebuilt once, when it settles."""
        if getattr(self, "_sel_job", None) is None:
            self._sel_job = self.root.after_idle(self._on_select_now)

    def _on_select_now(self):
        self._sel_job = None
        try:
            self.on_select()
        except tk.TclError:
            pass

    def on_select(self, _e=None):
        sel = self.tree.selection()
        rec = self.records.get(int(sel[0])) if len(sel) == 1 else None
        self.show_detail(rec)
        if hasattr(self, "item_trade_btn"):                # 2.63.0: the item panel's own buttons
            self.item_trade_btn.config(state="normal" if rec and rec.get("qid") else "disabled")
            self.item_mark_btn.config(state="normal" if sel else "disabled")
        self.update_mark_buttons()
        # (auto copy is bk_click_copy: your click. A selection the app makes itself never writes your clipboard.)

    def checks_menu_actions(self, sel):
        """2.36.0: the Price checks rows' own right-click actions (Delete / Copy come from the standard list menu)."""
        rids = [int(i) for i in sel if str(i).isdigit() and int(i) in self.records]
        one = self.records[rids[0]] if len(rids) == 1 else None
        n = f" ({len(rids)})" if len(rids) > 1 else ""
        waiting = [r for r in rids if self.records[r].get("state") not in ("done", "idle")]
        held = [r for r in waiting if self.records[r].get("held")]
        return [(f"⏫ Price next{n}", lambda: self.pricing_move(waiting, 0), bool(waiting)),
                (f"⏬ Price last{n}", lambda: self.pricing_move(waiting, 90), bool(waiting)),
                None,
                ("Re-price", lambda: self.search_press(rids[:1]),                # 3.4.1: one item per press;
                 len(rids) == 1 and not self.search_busy(rids[0])),      # r194: gray while it searches
                ("Copy name", lambda: self.copy_name(one, True), one is not None, "C"),
                ("Trade Site", self.open_trade, bool(one and one.get("qid")), "O")]   # (2.105.0: no Mark ...)

    # ---------------- 2.73.2: pause / reorder the items waiting to be priced
    def pricing_hold(self, rids, on=True):
        """Pause (on) or resume these items' pricing. A paused item keeps its place; Stop clears every waiting item."""
        for rid in rids:
            rec = self.records.get(rid)
            if rec is None or rec.get("state") == "done":
                continue
            if on:
                rec["held"] = True
                self.engine.hold(rid)
            else:
                rec.pop("held", None)
                self.engine.unhold(rid)
            if self.tree.exists(str(rid)):
                self.update_row(rid)
        self._say(("Paused" if on else "Resumed") + f" pricing for {len(rids)} item{'s' if len(rids) != 1 else ''}.", 5)
        return len(rids)

    def pricing_move(self, rids, prio):
        """Price these next (prio 0) or last (90)."""
        n = 0
        for rid in (reversed(rids) if prio == 0 else rids):
            if rid in self.records and self.records[rid].get("state") != "done" and self.engine.bump(rid, prio):
                n += 1
        self._say(f"{n} item{'s' if n != 1 else ''} will be priced {'next' if prio == 0 else 'last'}.", 5)
        return n

    def open_trade(self):
        sel = self.tree.selection()
        if len(sel) != 1:
            return
        self.open_rec_trade(self.records[int(sel[0])])

    def open_rec_trade(self, rec):
        """2.105.1 (feedback: it opened without the changes on the card): filters changed since the last search -
        search them first, then the trade site opens on that search."""
        if not rec:
            return
        if rec.get("changed") or (not rec.get("qid") and rec.get("state") in ("queued", "pricing")):
            rec["open_after"] = True
            if rec.get("changed"):
                self.reprice([rec["id"]])
            self.status_text, self.status_until = "Searching your changes first - the trade site opens when it's done.", \
                time.time() + 8
            return
        if rec.get("qid"):
            self.open_qid(rec["qid"])

    def open_qid(self, qid):
        if qid:
            webbrowser.open(f"https://www.pathofexile.com/trade2/search/poe2/{SETTINGS['league']}/{qid}")

    def remove_selected(self):
        """2.0 beta 19: delete the selected items from the list (not the whole list). Ctrl+Z / Undo brings them back."""
        sel = [int(i) for i in self.tree.selection()]
        gone = [(rid, self.records[rid]) for rid in sel if rid in self.records]
        if not gone:
            return self._say("Select the items to delete first. Shift+click or Ctrl+click selects several.", 8)
        kids = list(self.tree.get_children())
        first = min((kids.index(str(r)) for r in sel if str(r) in kids), default=0)
        for rid, rec in gone:
            self.records.pop(rid, None)
            self.batch_ids.discard(rid)
            if rec.get("raw"):
                self.seen_texts.pop(hash(rec["raw"].strip()), None)     # copying it again adds it again
            if self.tree.exists(str(rid)):
                self.tree.delete(str(rid))
        self.undo, self.undo_deleted = [], gone
        self.undo_btn.config(state="normal")
        self.dirty = True
        self.update_total()
        left = list(self.tree.get_children())
        if left:
            nxt = left[min(first, len(left) - 1)]
            self.tree.selection_set(nxt)
            self.tree.see(nxt)
        else:
            self.show_detail(None)
            self.bk_empty_paint()
        n = len(gone)
        self._say(f"Deleted {n} item{'s' if n != 1 else ''} from the list. Ctrl+Z or Undo brings "
                  f"{'them' if n != 1 else 'it'} back.", 12)

    def clear(self):
        """Clear the list you're looking at (the tab shown - the other tabs stay)."""
        mine = [rid for rid, r in self.records.items() if self.in_list(r)]
        t = self.pctab_current() if self.pctab_many() else None
        what = f"{t['name']}'s list" if t else "your list"
        if mine and not messagebox.askyesno("Clear All", f"Remove all items from {what}?"):
            return
        for rid in mine:
            del self.records[rid]
        if hasattr(self, "cat_var"):
            self.cat_var.set(self.ALL_CATS)
        self.dup_pending.clear()
        if self.dup_win:
            try:
                self.dup_win.destroy()
            except Exception:
                buglog.caught()
            self.dup_win = None
        self.seen_texts.clear()                      # forget which items we've seen, so re-copying one adds it again
        self.batch_ids.clear()
        self.was_busy = False
        self.done_times.clear()
        self.dirty = True
        self.tree.delete(*self.tree.get_children())
        self.update_total()
        self.show_detail(None)
        self.bk_empty_paint()
        self.pctab_bar()

    def export(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="stash_prices.csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["name", "base", "rarity", "est_div", "listings", "match", "cheapest_listings", "valuable_mods", "mods", "tracked", "listed_price", "priced_at"])
            for iid in self.tree.get_children():
                r = self.records[int(iid)]
                w.writerow([r["item"]["name"], r["item"]["base"], r["item"]["rarity"],
                            "" if r["est"] is None else round(r["est"], 3), r["total"], r["label"],
                            " | ".join(fmt_price(p) for p in r["prices"][:5]),
                            " | ".join(pretty(m["text"]) for m, _ in self.good_mods(r)),
                            " / ".join(m["text"] for m in r["item"]["mods"]),
                            r.get("mark", "new"), r.get("list_price", ""),
                            time.strftime("%Y-%m-%d %H:%M", time.localtime(r["priced_at"])) if r.get("priced_at") else ""])

    def value_log_save_soon(self):
        if getattr(self, "_vl_job", None) is None:
            def go():
                self._vl_job = None
                threading.Thread(target=VALUE_LOG.save, daemon=True).start()   # 2.25.1: off the window thread
            self._vl_job = self.root.after(1500, go)

    def append_history(self, rec):
        new = not os.path.exists(P("history.csv"))
        try:
            with open(P("history.csv"), "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["time", "name", "base", "est_div", "listings", "match", "mods"])
                w.writerow([datetime.now().isoformat(timespec="seconds"), rec["item"]["name"], rec["item"]["base"],
                            "" if rec["est"] is None else round(rec["est"], 3), rec["total"], rec["label"],
                            " / ".join(m["text"] for m in rec["item"]["mods"])])
        except Exception:
            buglog.caught()

    # ---------------- detail panel
    def _canvas_resized(self, e):
        self.dcanvas.itemconfig(self._dwin, width=e.width)
        tall = getattr(self, "bk_scale_off", None) is not None and self.bk_scale_off()   # (taller / shorter: its
        if abs(e.width - self._dwidth) > 20 or tall:     # scale) panel was dragged wider/narrower: re-wrap the text
            self._dwidth = e.width
            if tall:
                self._bk_sig = None                      # (the same item, drawn again for its new room)
            if self._dafter:
                self.root.after_cancel(self._dafter)
            self._dafter = self.root.after(250, self._redraw_detail)

    def _redraw_detail(self):
        self._dafter = None
        try:                                             # (the Drawer is dragged: drawn once, when it's let go)
            held = self._drawer_mouse_down()
        except Exception:
            held = False
        if held:
            self._dafter = self.root.after(150, self._redraw_detail)
            return
        if self.shown_rec is not None and self.shown_rec["id"] in self.records:
            self.show_detail(self.shown_rec)

    # ---------------- 2.123.0 (UX pass 3): columns (Columns ▾ is bulk_page.cols_menu)
    NARROW_COLS = ("name", "mark", "est", "conf")      # a narrow window (the Drawer): the columns that fit

    def cols_apply(self):
        off = set(self.bulk_cols_off())
        cols = tuple(c for c in self.SHOW_COLS if c in self.BASE_COLS or c not in off)
        if getattr(self, "_bk_narrow", False):           # (the others come back in a wide window)
            cols = tuple(c for c in cols if c in self.NARROW_COLS) or cols
        if tuple(self.tree["displaycolumns"]) != cols:
            self.tree["displaycolumns"] = cols
            fit = getattr(self.tree, "fit_now", None)        # (columns shown or hidden: fill the width again)
            if fit:
                fit()

    def cols_set(self, cid, on):
        cur = [c for c in self.bulk_cols_off() if c != cid] + ([] if on else [cid])
        SETTINGS["bulk_cols_off"] = cur
        save_json("settings.json", SETTINGS)
        self.cols_apply()

    COLS_OFF = ("priced", "match")          # owner pick (mockup A): shown when turned on in Columns ▾

    def bulk_cols_off(self):
        """The columns turned off (Columns ▾). Priced at and How it was priced start off (owner pick, mockup A)."""
        if not SETTINGS.get("bulk_cols_v2"):            # (once: the new look starts without them; Columns ▾ adds)
            SETTINGS["bulk_cols_v2"] = True
            SETTINGS["bulk_cols_off"] = sorted(set(SETTINGS.get("bulk_cols_off") or []) | set(self.COLS_OFF))
        return list(SETTINGS.get("bulk_cols_off") or [])

    @staticmethod
    def _bulk_search_text(rec):
        from .pricecheck_page import search_word
        return "Search again  •  filters changed" if rec.get("changed") else search_word(rec, "Search again")

    def _detail_note(self, rec):
        """One short line under the buttons when the price needs a word: no match, by hand, an error, a used tablet."""
        st = rec["state"]
        if st == "error":
            return f"Couldn't price this: {rec.get('label', '')}", C["red"]
        if st != "done":
            return None
        if rec.get("nomatch"):
            return ("No matching listing - untick a mod or widen a filter, then Search again.", C["text"])
        if rec.get("manual"):
            return ("Check by hand: " + (rec.get("manual_why") or "the listings are priced too differently") + ".",
                    C["good"])
        if rec.get("uses_note"):
            return "✂ " + rec["uses_note"], C["good"]
        from .pricecheck_page import widened_line
        wl = widened_line(rec)                       # owner (base widening): how a white / blue base's search widened
        if wl:
            return wl, C["text"]
        return None

    # ---------------- the card
    def _detail_card(self, d, rec, it, wrap):
        """The item as a card: name band, price, then every filter - each with its check box and
        Min / Max where it has a number. A click / Enter prices it again. One order on every card (owner): Base and
        Properties, Requirements (folded), Augments, Item Flags, Mods, Pseudo filters, Trade filters. Price Checks and
        Bulk Pricing (owner pick, mockup C) have its look: the name, what it is, its flags as chips, Mods · n of m
        searched, Item Flags · n set; Favorites keeps its names."""
        self._card_order = {}
        try:
            return self._detail_card_draw(d, rec, it, wrap)
        finally:
            self._card_order = {}

    def _detail_card_draw(self, d, rec, it, wrap):
        from . import themes as _th
        from .searchopts_page import item_facts
        P2 = C["panel2"]
        rar = (it.get("rarity") or "").lower()
        t = _th.ST.theme
        col = {"rare": C["rare"], "magic": C["magic"], "unique": t.c("unique", "#af6025")}.get(rar, C["text"])
        w = max(240, wrap + 12)

        def card_text(m):
            tx = m.get("shown") or m.get("text") or ""
            return re.sub(r"\s+", " ", re.sub(r"\[([^\]|]*\|)?([^\]]*)\]", r"\2", tx)).strip()
        own = [m for m in it.get("mods") or [] if m.get("kind") != "Total" and m.get("group") not in ("total", "pseudo")]
        totals = [m for m in it.get("mods") or [] if m.get("kind") == "Total" and m.get("group") != "pseudo"]
        pseudo = [m for m in it.get("mods") or [] if m not in own and m not in totals]
        facts = item_facts(rec)
        st, big, sub = rec["state"], "", ""
        if st == "done" and not rec.get("nomatch") and not rec.get("manual"):
            if rec.get("est") is not None:
                big = ("≥ " if rec.get("partial") else "~ " if rec.get("thin") else "") + fmt_div(rec["est"])
            elif rec.get("prices"):
                big = fmt_price(rec["prices"][0])
            cf = rec.get("conf")
            sub = "  ·  ".join(x for x in ((f"{cf} confidence" if cf and cf != "-" else ""),
                                           (f"{rec['total']} listings" if rec.get("total") is not None else "")) if x)
        elif st == "done":
            big = "No match" if rec.get("nomatch") else "Check by hand"
        elif st == "error":
            big = "Couldn't price"
        else:
            big = "Pricing…" if st == "pricing" else "Waiting in line…"
        cv = tk.Canvas(d, width=w, height=200, bg=P2, highlightthickness=0, bd=0)
        cv._card_star = card_has_star(rec)                   # (no ★ column on Price Checks: the boxes sit at the edge)
        cv._look = "drawer" if getattr(self, "_card_no_price", False) else ""     # (Price Checks: its own look)
        cv._k = float(getattr(self, "_card_k", 1.0) or 1.0)       # (its scale: soe2/cardscale.py)
        dl = _cl(cv)
        cv.pack(fill="x")
        fmod = _f(cv, 10)
        s_ = lambda n: _s(cv, n)                                  # noqa: E731
        self.card_rows, self.card_vals, self.card_opts, self.card_tris = {}, {}, {}, {}
        self.card_onlys = {}
        self.card_thumbs = {}
        self.card_paint = {}
        with _th.raw():
            bg = _card_bg(cv)
            cv.create_rectangle(0, 0, w - 1, 199, fill=bg, outline=bg if dl else
                                t.c(t.part("card", "border", default="border_light")), tags=("cardframe",))
            if dl:                                             # Price Checks: the name, what it is in one line,
                y = self._card_head_drawer(cv, rec, it, rar, col, w)    # then its flags as chips
            else:
                name_c = _th.card_header(cv, 4, 4, w - 5, 54, col, bg)
                cv.create_text(w // 2, 20, text=it["name"], fill=name_c, font=(_th.head_font(), 12, "bold"),
                               width=w - 24, justify="center")
                if it.get("base") and it["base"] != it["name"]:
                    cv.create_text(w // 2, 40, text=it["base"], fill=_th.mix(name_c, C["text"], .45),
                                   font=("Segoe UI", 10))
                y = 62
                from .pricecheck_page import flag_text, own_flags
                flags = own_flags(rec)
                if flags:                                      # Round 18: the item's flags under its name (a mark +
                    cv.create_text(w // 2, y, text=flag_text(flags), anchor="n",                     # a word)
                                   font=("Segoe UI", 9, "bold"), fill=C["red"] if "corrupted" in flags else C["text"],
                                   width=w - 24, tags=("cardflags",))
                    y += 20
            if getattr(self, "_card_no_price", False):          # 2.123.0 (p4): Price Checks' price card says it
                y += 0 if dl else 18
            else:
                good = st == "done" and big not in ("No match", "Check by hand")
                cv.create_text(16, y + 14, text=big, anchor="w", font=("Segoe UI", 16, "bold"),
                               fill=C["good"] if good else (C["red"] if st in ("done", "error") else C["muted"]),
                               tags=("cardprice",))
                if sub:
                    cv.create_text(w - 16, y + 14, text=sub, anchor="e", font=("Segoe UI", 9), fill=C["muted"])
                y += 32
            sep = t.c(t.part("card", "sep", default="border"))
            mod_c, imp_c = MOD_COL["explicit"], MOD_COL["implicit"]
            fold = SETTINGS.setdefault("pc_fold", {})          # 2.97.2: each section folds; remembered
            if "req" not in fold and SETTINGS.get("card_req"):
                fold["req"] = False                            # (Requirements was opened before 2.97.2)
            self.card_sections = {}
            # fold all / unfold all (Price Checks: a plain muted link, top right)
            keys_all = ("props", "req", "misc", "aug", "stats", "pseudo", "trade")
            all_open = any(not fold.get(k, k == "req") for k in keys_all)    # (any open: "Fold all")
            fold_lbl = self.pc_fold_label(d) if hasattr(self, "pc_fold_label") else None
            if fold_lbl is not None:                           # 3.3.0: Price Checks has it in the Item strip
                fold_lbl.config(text="Fold all ▴" if all_open else "Unfold all ▾")
                fold_lbl.bind("<Button-1>", lambda e: self.card_fold_all(rec))
                self.pc_item_head.redraw()                     # (its width changed: placed again at the right)
            else:
                cv.create_text(w - 4 if dl else w - 16, 2 if dl else y - 2, text="Fold all ▴" if all_open else
                               "Unfold all ▾", anchor="ne" if dl else "e", font=_f(cv, 9),
                               fill=C["muted"] if dl else C["accent"], tags=("cardfoldall",))
                self._card_click(cv, "cardfoldall", lambda: self.card_fold_all(rec))

            def section(title, key, count=None, boxes=False, summary=""):
                """▾ TITLE (n) ─── MIN MAX: a click folds / unfolds it, in place (card_fold_here). Its body is always
                drawn; a folded one is hidden once drawn (run_section). -> True: draw the body."""
                nonlocal y
                shut = bool(fold.get(key, key == "req"))
                y += s_(12) if dl else 4
                head = title + ((f" · {count} searched" if dl else f"  ({count})") if count else "")
                lab_open, lab_shut = "▾ " + head, "▸ " + head + ("   " + summary if summary else "")
                tag = f"cardsec_{key}"
                tid = cv.create_text(12 if not dl else 0, y, text=lab_shut if shut else lab_open, anchor="nw",
                                     font=_f(cv, 9, "bold"), fill=C["text"] if not shut else C["muted"],
                                     tags=(tag, "cardsec"), **({"width": w - (2 * s_(CARD_BOX) + s_(48) if boxes
                                                                             else 8)} if dl else {}))
                bb = cv.bbox(tid)
                x_end = w - 12
                if boxes:                                         # (MIN MAX: shown with the body)
                    cb = s_(CARD_BOX)
                    x_end = _vbox_x(cv, w, 0) - s_(4)
                    for i_, word_ in enumerate(("MIN", "MAX")):
                        cv.create_text(_vbox_x(cv, w, i_) + cb // 2, y, text=word_, anchor="n", font=_f(cv, 9, "bold"),
                                       fill=C["muted"], tags=(f"cardsechx_{key}",),
                                       state="hidden" if shut else "normal")
                if bb and bb[2] + 8 < x_end and not dl:          # (Price Checks: no rule - the heads are enough)
                    cv.create_line(bb[2] + 8, y + 8, x_end, y + 8, fill=sep)
                self._card_click(cv, tag, lambda k=key: self.card_fold(rec, k, cv._secs[k]["open"]))
                self.card_sections[key] = not shut
                y_head = y
                y = max(y + s_(20), (bb[3] + s_(4)) if bb else 0) if dl else y + 20
                cv._secs[key] = {"open": not shut, "tid": tid, "head": head, "summary": summary, "y": y,
                                 "head_h": y - y_head, "after": max(cv.find_all() or (0,))}
                return True

            cv._secs = {}

            def run_section(key, fn):
                """Draw one section; tag its body; a folded body is hidden and the next section starts at its head."""
                nonlocal y
                fn()
                sec = cv._secs.get(key)
                if sec is None:
                    return
                last = max(cv.find_all() or (0,))
                for i_ in range(sec["after"] + 1, last + 1):
                    cv.addtag_withtag(f"cardbody_{key}", i_)
                sec.update(last=last, h=y - sec["y"])
                if not sec["open"]:
                    cv.itemconfigure(f"cardbody_{key}", state="hidden")
                    y = sec["y"]

            # ---- properties (Price Checks: Base and Properties - base, item level, quality, sockets, defences)
            def props_section():
                nonlocal y
                if not section(CARD_SECTIONS["props"] if dl else "PROPERTIES", "props", boxes=True):
                    return
                s = it.get("search") or {}
                from .trade import RARITY_OF_ITEM
                rar_ok = it.get("rarity") in RARITY_OF_ITEM   # price check owner: Item rarity, the trade site's choices
                if it.get("gear") and not it.get("waystone") and s.get("rarity") != "unique":
                    y0 = y
                    y = self._card_base_row(cv, rec, it, y, w)
                    if rar_ok:                              # on the base type's row, at the right: the card keeps its
                        y = max(y, self._card_rarity_row(cv, rec, it, y0, w, inline=True))   # height (a tall box:
                        # the rows under it move down)
                elif rar_ok:
                    y = self._card_rarity_row(cv, rec, it, y, w)

                def ilvl_row():
                    nonlocal y
                    if it.get("ilvl"):
                        y = self._card_opt_row(cv, rec, "ilvl", f"Item level: {it['ilvl']}", it["ilvl"], y, w)

                def sockets_row():
                    nonlocal y
                    if it.get("sockets"):
                        from .pcpop import socket_words
                        y = self._card_opt_row(cv, rec, "sockets", f"Sockets: {it['sockets']}" + socket_words(it),
                                               it["sockets"], y, w)

                def way_rows():
                    nonlocal y
                    if it.get("waystone") and it.get("tier"):     # 2.103.2 (feedback): the tier can be widened
                        y = self._card_opt_row(cv, rec, "tier", "Waystone tier:", it["tier"], y, w)
                    if it.get("waystone") and it.get("area_level"):   # searched by its tier; owner decision C: the
                        y = self._card_opt_row(cv, rec, "area_level", f"Area level: {it['area_level']}",   # area
                                               it["area_level"], y, w)                                # level if ticked
                        TagTip(cv, "cardopt_area_level", "Ticked: only waystones of this area level, set by Min and Max. "
                                                         "Unticked: searched by its tier only.")
                if dl:
                    way_rows()
                    ilvl_row()
                if it.get("quality"):
                    y = self._card_opt_row(cv, rec, "quality", f"Quality: +{it['quality']}%", it["quality"], y, w)
                if dl:
                    sockets_row()
                for m in totals:
                    y = self._card_mod_row(cv, rec, m, y, w, fmod, C["good"], card_text(m))
                if not dl:
                    way_rows()
                    ilvl_row()
                    sockets_row()

            # ---- requirements (folded at first)
            def req_section():
                nonlocal y
                req = facts.get("req") or {}
                if req and section(CARD_SECTIONS["req"], "req",
                                   summary="  ·  ".join(f"{REQ_NAMES[k]} {v}" for k, v in req.items())):
                    for k, v in req.items():
                        y = self._card_opt_row(cv, rec, "req_" + k, f"{REQ_NAMES[k]}: {v}", v, y, w,
                                               color=REQ_COLORS.get(k))

            # ---- miscellaneous (Price Checks: Item Flags): Any / Yes / No - the item's own flags first, at Yes
            def misc_section():
                nonlocal y
                from .searchopts_page import default_opts as _dopts
                _cur = {**_dopts(it), **(rec.get("opts") or {})}
                grid = self._card_misc_keys(it)
                nset = sum(1 for key, _l in grid if _cur.get(key) not in (None, "any", "", "Any"))
                if not grid:
                    return
                if dl:
                    if not section(CARD_SECTIONS["misc"] + (f" · {nset} set" if nset else ""), "misc"):
                        return
                elif not section("MISCELLANEOUS", "misc", count=nset):
                    return
                import tkinter.font as _tkf
                f9 = _tkf.Font(font=_f(cv, 9))
                lw = max(f9.measure(label) for _k_, label in grid) + s_(10)
                # owner pick (Flags mockup B, every card): plain rows in two columns (one when narrow) - the label on
                # the left, the value as a small pill on the right, a faint line under each row; no box per flag
                x0, room, gap = (0, w, 20) if dl else (16, w - 32, 20)
                cols = 2 if room >= 2 * (lw + s_(56)) + gap else 1
                k0 = _k(cv)
                if cols == 1 and k0 > 1:                 # 3.3.0 owner (a short card, drawn bigger to fill the
                    lw1 = lw / k0                        # window, put the flags in one long list): the flags keep
                    k2 = (room - gap) / (2 * (lw1 + 56 + 10))   # two columns at a smaller scale of their own
                    if k2 >= 0.9:
                        cv._k, cols = min(k0, k2), 2
                        lw = max(_tkf.Font(font=_f(cv, 9)).measure(label) for _k_, label in grid) + s_(10)
                col_w = (room - gap * (cols - 1)) // cols
                try:
                    for i, (key, label) in enumerate(grid):
                        self._card_tri(cv, rec, key, label, x0 + (i % cols) * (col_w + gap),
                                       y + (i // cols) * s_(30), facts, lw, cell=col_w)
                    y += s_(30) * ((len(grid) + cols - 1) // cols) + s_(4)
                finally:
                    cv._k = k0

            def ticked(ms):
                return sum(1 for m in ms if mod_impact(rec, m) != "ignore")
            # ---- each mod: its color says where it comes from (2.97.2)
            aug = [m for m in own if m.get("kind") == "Rune"]
            own = [m for m in own if m not in aug]
            first = [m for m in own if m.get("kind") in ("Implicit", "Enchant")]
            # 3.3.0 owner: a mod added with + Add mod sits on its own side, not at the end
            side_rank = {"Prefix": 0, "Suffix": 1}
            stats_seq = first + sorted((m for m in own if m not in first), key=lambda m: side_rank.get(m.get("kind"), 2))

            def aug_section():
                nonlocal y
                if aug and section(CARD_SECTIONS["aug"], "aug", count=ticked(aug),
                                   boxes=any(self._card_has_vals(rec, m) for m in aug)):   # 2.97.1: runes on their own
                    for m in aug:
                        y = self._card_mod_row(cv, rec, m, y, w, fmod, MOD_COL["rune"], card_text(m))

            def pseudo_section():
                nonlocal y
                if pseudo and section(CARD_SECTIONS["pseudo"], "pseudo", count=ticked(pseudo), boxes=True):
                    for m in pseudo:
                        y = self._card_mod_row(cv, rec, m, y, w, fmod, MOD_COL["pseudo"], card_text(m))

            def mods_head():
                """MODS · 6 of 7 searched (the count follows the ticks, in place: _card_row_paint)."""
                n = sum(1 for m in own if mod_impact(rec, m) != "ignore" and (m.get("sid") or not rec.get("resolved")))
                return f"{CARD_SECTIONS['stats']} · {n} of {len(own)} searched"

            def stats_section():
                nonlocal y
                if not own:
                    return
                if dl:
                    cv._stats_head = mods_head
                    is_open = section(mods_head(), "stats", boxes=any(self._card_has_vals(rec, m) for m in own))
                else:
                    is_open = section("STAT FILTERS", "stats", count=ticked(own),
                                      boxes=any(self._card_has_vals(rec, m) for m in own))
                if is_open:
                    self._card_add_mod_link(cv, rec)          # in the section's head: the card stays as tall
                    seen = set()
                    for m in stats_seq:
                        side = {"Prefix": "PREFIXES", "Suffix": "SUFFIXES"}.get(m.get("kind"))
                        if side and side not in seen and dl:  # 3.3.0 owner: a clear line between the two
                            seen.add(side)
                            y = self._card_divider(cv, side, y, w)
                        y = self._card_mod_row(cv, rec, m, y, w, fmod, imp_c if m in first else mod_c, card_text(m))

            # ---- trade filters
            def trade_section():
                nonlocal y
                if not section(CARD_SECTIONS["trade"], "trade"):
                    return
                from .searchopts_page import default_opts
                cur = {**default_opts(it), **(rec.get("opts") or {})}
                from .trade import LISTED_CHOICES
                # 3.3.0 owner: Listed (the site's own choices) shares Seller's row - the card keeps its height
                x0, full = (0 if dl else 16), w - s_(126)
                for row_ in ((("status", "Seller", STATUS_CHOICES), ("listed", "Listed", LISTED_CHOICES)),
                             (("currency", "Priced in", CURRENCY_CHOICES),)):
                    cw = full if len(row_) == 1 else (full - s_(64)) // 2
                    for i, (key, label, choices) in enumerate(row_):
                        lx = x0 if i == 0 else s_(110) + cw + s_(8)
                        cv.create_text(lx, y + s_(13), text=label, anchor="w", font=_f(cv, 9), fill=C["muted"])
                        names = [n for n, _v in choices]
                        want_ = cur.get(key)
                        if key == "listed" and not want_:            # (r74: the setting's window, in the site's words)
                            from .trade import listed_default
                            want_ = listed_default()
                        var = tk.StringVar(value=next((n for n, v in choices if v == want_), names[0]))
                        cb = dropdown(cv, var, names, width=20, **({"font": _f(cv, 9)} if _k(cv) != 1 else {}))
                        cb.bind("<<ComboboxSelected>>", lambda e, k=key, v=var, c=choices: (
                            self.search_opt_set(rec, k, dict(c)[v.get()], redraw=False), self._card_mark(rec)))
                        cx_ = s_(110) if i == 0 else lx + s_(56)
                        cv.create_window(cx_, y, window=cb, anchor="nw", width=cw if i == 0 else w - s_(16) - cx_,
                                         height=s_(26))
                        self.card_opts[key] = var
                    y += s_(30)
                # owner decision C: the trade site's other numbers this item has (off until ticked)
                from .trade import site_has
                nums = dict(facts.get("props") or {})
                srch = it.get("search") or {}
                if (srch.get("gem") or {}).get("level"):
                    y = self._card_opt_row(cv, rec, "gem_level", f"Gem level: {srch['gem']['level']}",
                                           srch["gem"]["level"], y, w)
                    TagTip(cv, "cardopt_gem_level", "Ticked: gems of this level or more, set by Min and Max. "
                                                    "Unticked: any level.")
                # 3.3.0 owner: a weapon's DPS, crit and attacks per second sit in Base and Properties - not twice
                in_base = {str(m.get("sid") or "")[6:] for m in it.get("mods") or [] if m.get("kind") == "Total"
                           and str(m.get("sid") or "").startswith("equip:")}
                for key, label, group, fid in EXTRA_NUMS:
                    v = nums.get(key)
                    if v is None or not site_has(group, fid) or (key == "stack" and (v or 0) <= 1) or key in in_base:
                        continue
                    shown = f"{v:.2f}" if key in ("aps", "reload") else f"{v:g}%" if key in ("crit", "block") else f"{v}"
                    y = self._card_opt_row(cv, rec, key, f"{label}: {shown}", v, y, w, lower=key == "reload")
                    TagTip(cv, f"cardopt_{key}", f"Ticked: only listings with this {label.lower()} - "
                           + ("at most yours: Max" if key == "reload" else "yours or more: Min")
                           + ", as the trade site counts it. Unticked: any.")
            # Round 18: a waystone's own numbers (Item Rarity, Pack Size ...) first, as the card over the game has them
            # owner (every item card - Price Checks, Bulk Pricing, Favorites): Base and Properties, Requirements,
            # Augments, Item Flags, Mods, Pseudo filters, Trade filters. (Round 18 drew a waystone's / tablet's pseudo
            # numbers first - the owner's one order replaces it.)
            top_pseudo = bool(it.get("waystone") or it.get("class") == "Tablet")
            # (the rows keep the numbers - the order of the ticked mods - they had before: the search's own picks,
            # e.g. Broaden Search's "the last on the card on a tie", don't depend on where they're drawn)
            old_seq = totals + aug + (pseudo + stats_seq if top_pseudo else stats_seq + pseudo)
            self._card_order = {id(m): i for i, m in enumerate(old_seq)}
            for key_, fn_ in (("props", props_section), ("req", req_section), ("aug", aug_section),
                              ("misc", misc_section), ("stats", stats_section), ("pseudo", pseudo_section),
                              ("trade", trade_section)):
                run_section(key_, fn_)
            cv._rec = rec
            h2 = y + s_(8)
            cv.configure(height=h2)
            cv.coords("cardframe", 0, 0, w - 1, h2 - 1)
        self.detail_card = cv
        return cv

    def card_fold(self, rec, key, shut):
        """2.97.2: fold / unfold one section of the card (remembered for every item). Price check owner: only that
        section's body shows or hides, in place - nothing is drawn again and nothing is searched or read."""
        SETTINGS.setdefault("pc_fold", {})[key] = bool(shut)
        save_json("settings.json", SETTINGS)
        if not self.card_fold_here(rec, {key: shut}):
            self._card_refold(rec)

    def card_fold_here(self, rec, wants):
        """Show or hide these sections' bodies on the card on screen ({key: shut}): every item below moves by the
        body's height, the card's height follows, and Tk draws it all once. -> False when that card isn't on screen."""
        cv = getattr(self, "detail_card", None)
        try:
            if cv is None or getattr(cv, "_rec", None) is not rec or not cv.winfo_exists():
                return False
        except tk.TclError:
            return False
        secs = getattr(cv, "_secs", {})
        for key, shut in wants.items():
            sec = secs.get(key)
            if sec is None or sec["open"] == (not shut):
                continue
            d = -sec["h"] if shut else sec["h"]
            # 3.4.0 test (a stray pill after a flag change): what moves is found by where it is - everything under
            # this section's head that isn't its body. An item drawn after the card (a pill, a tick) moves only
            # when it sits below; by id it moved with every fold, wherever it was.
            cut = (cv.coords(sec["tid"]) or [0, 0])[1] + sec.get("head_h", 0) - 1
            mine = set(cv.find_withtag(f"cardbody_{key}")) | set(cv.find_withtag(f"cardsechx_{key}")) | {sec["tid"]}
            for k_, s_ in secs.items():                  # (a folded section above keeps its hidden body where it was
                if s_["after"] < sec["after"]:           # drawn - it may reach below this head: it stays put)
                    mine |= set(cv.find_withtag(f"cardbody_{k_}")) | set(cv.find_withtag(f"cardsechx_{k_}"))
            for i in cv.find_all():
                c = cv.coords(i)
                if i not in mine and len(c) >= 2 and min(c[1::2]) >= cut:
                    cv.move(i, 0, d)
            cv.itemconfigure(f"cardbody_{key}", state="hidden" if shut else "normal")
            cv.itemconfigure(f"cardsechx_{key}", state="hidden" if shut else "normal")
            head = cv._stats_head() if key == "stats" and getattr(cv, "_stats_head", None) else sec["head"]
            cv.itemconfigure(sec["tid"], text=("▸ " + head + ("   " + sec["summary"] if sec["summary"] else "")) if shut
                             else "▾ " + head, fill=C["muted"] if shut else C["text"])
            sec["open"] = not shut
            self.card_sections[key] = not shut
            h2 = int(float(cv.cget("height"))) + d
            cv.configure(height=h2)
            w_ = int(float(cv.cget("width")))
            cv.coords("cardframe", 0, 0, w_ - 1, h2 - 1)
        all_open = any(s["open"] for s in secs.values())
        lbl = self.pc_fold_label(cv.master) if hasattr(self, "pc_fold_label") else None
        if lbl is not None:
            lbl.config(text="Fold all ▴" if all_open else "Unfold all ▾")
            if hasattr(self, "pc_item_head"):
                self.pc_item_head.redraw()
        else:
            cv.itemconfigure("cardfoldall", text="Fold all ▴" if all_open else "Unfold all ▾")
        cv.update_idletasks()
        return True

    def _card_refold(self, rec):
        """3.3.0 owner: a fold draws the card again only - the listings didn't change, so they don't flicker."""
        if rec is not None and rec.get("src") == "pc":
            return self.pc_show(rec, card_only=True)
        self.show_detail(rec)

    def card_fold_all(self, rec, shut=None):
        """Fold all / Unfold all: shut=None asks the card on screen (any section open: fold them all)."""
        keys = ("props", "req", "misc", "aug", "stats", "pseudo", "trade")
        if shut is None:
            secs = getattr(getattr(self, "detail_card", None), "_secs", {}) or {}
            shut = any(s["open"] for s in secs.values()) if secs else True
        f = SETTINGS.setdefault("pc_fold", {})
        for k in keys:
            f[k] = bool(shut)
        save_json("settings.json", SETTINGS)
        if not self.card_fold_here(rec, {k: bool(shut) for k in keys}):
            self._card_refold(rec)

    def _card_box(self, cv, x, y, on, tag, enabled=True):
        box = _s(cv, 14)
        cv.create_rectangle(x, y, x + box, y + box, outline=_box_line(cv, enabled),
                            fill=_tick_fill(cv, on and enabled), tags=("cardbox", tag, tag + "_box"))
        if on and enabled:
            cv.create_line(*_tick(cv, x, y), fill=_tick_ink(cv), width=2, tags=(tag, tag + "_chk"))

    def _card_box_paint(self, cv, x, y, on, tag):
        """2.104.1: tick / untick a box drawn by _card_box, in place (where the box is now: a fold may have moved it)."""
        try:
            c = cv.coords(tag + "_box")
            if c:
                x, y = c[0], c[1]
            cv.itemconfigure(tag + "_box", fill=_tick_fill(cv, on))
            cv.delete(tag + "_chk")
            if on:
                cv.create_line(*_tick(cv, x, y), fill=_tick_ink(cv), width=2, tags=(tag, tag + "_chk"))
        except tk.TclError:
            pass

    def _card_mark(self, rec):
        """2.104.1 (feedback: every box on the card still flickered - only the mods were painted in place): a filter
        on the card changed. On Price Checks / Favorites nothing is built again - the caller paints its own row.
        -> True when quiet (paint the row), False when the card was built again (or Bulk Pricing prices it)."""
        v = self._card_view(rec)                      # (2.108.0: Bulk Pricing too)
        if v is None:
            self.card_changed(rec)
            return False
        self._card_quiet = True
        try:
            self.card_changed(rec)
        finally:
            self._card_quiet = False
        self._card_search_paint(rec, v)
        return True

    def _card_search_paint(self, rec, v):
        btn = getattr(self, "pc_search_btn", None) if rec.get("src") == "pc" else getattr(v, "search_btn", None)
        if btn is not None:
            try:
                if self.search_busy(rec["id"]):                  # r194: Searching… stays while it searches
                    from .online.searchgate import SEARCHING
                    return btn.config(text=SEARCHING)
                if rec.get("src") not in ("pc", "fav"):
                    return btn.config(text=self._bulk_search_text(rec))
                if rec.get("src") == "pc":                       # (Price Checks: ↔ Broaden Search when offered)
                    return self.pc_search_paint(btn, rec, "Search")
                btn.config(text="Search  •  filters changed" if rec.get("changed") else "Search")
            except tk.TclError:
                pass

    def _card_head_drawer(self, cv, rec, it, rar, col, w):
        """Price Checks' card head (owner pick, mockup C): the name in its rarity color; under it what it is in one
        muted line ("Rare Sirenscale Gloves · item level 82 · quality 30%"); then its flags as chips, each a mark and
        a word (◆ Fractured, ✚ Desecrated, ✎ Crafted). -> the y under it."""
        from . import themes as _th
        from .pricecheck_page import FLAG_MARKS, own_flags
        name = it.get("name") or it.get("base") or "Item"
        from .cardscale import font_size
        tid = cv.create_text(0, 0, text=name, anchor="nw", fill=col, font=(_th.head_font(), font_size(13, _k(cv)), "bold"),
                             width=max(120, w - _s(cv, 96)))            # (room for Fold all, top right)
        bb = cv.bbox(tid) or (0, 0, 0, 20)
        y = bb[3] + _s(cv, 4)
        what = " ".join(x for x in (rar.title() if rar else "", it.get("base") if it.get("base") and
                                    it.get("base") != name else it.get("class") or "") if x)
        bits = [what, f"item level {it['ilvl']}" if it.get("ilvl") else "",
                f"quality {it['quality']}%" if it.get("quality") else ""]
        sid = cv.create_text(0, y, text=" \u00b7 ".join(b for b in bits if b), anchor="nw", fill=C["muted"],
                             font=_f(cv, 9), width=max(80, w - 8), tags=("cardwhat",))
        y = (cv.bbox(sid) or (0, y, 0, y + 14))[3] + _s(cv, 8)
        flags = own_flags(rec)
        kc = {"fractured": MOD_COL["fractured"], "desecrated": MOD_COL["desecrated"], "crafted": MOD_COL["enchant"],
              "corrupted": C["red"], "twice_corrupted": C["red"]}
        x, row_h = 0, 0
        for key, mark, word in FLAG_MARKS:
            if key not in flags:
                continue
            fc = kc.get(key, C["text"])                  # (the mark and the edge in the flag's color, the word in
            p8, p3 = _s(cv, 8), _s(cv, 3)
            chip = cv.create_text(x + p8, y + p3, text=word, anchor="nw", fill=fc,   # 3.3.0 owner: the word in the flag's color,
                                  font=_f(cv, 9), tags=("cardflags",))
            cb = cv.bbox(chip) or (x + p8, y, x + 70, y + 16)
            if cb[2] + p8 > w and x > 0:                 # (no room on this line: the next one)
                y += row_h + _s(cv, 4)
                x = 0
                cv.coords(chip, x + p8, y + p3)
                cb = cv.bbox(chip) or cb
            _th.round_rect(cv, x, cb[1] - p3, cb[2] + p8, cb[3] + p3, _s(cv, 9), fill=_card_bg(cv), outline=fc,
                           tags=("cardflags",))
            cv.tag_raise(chip)                           # a colored box - no icon
            row_h = max(row_h, cb[3] + p3 - (cb[1] - p3))
            x = cb[2] + _s(cv, 16)
        if row_h:
            y += row_h + _s(cv, 4)
        return y

    def _card_click(self, cv, tag, fn):
        cv.tag_bind(tag, "<Button-1>", lambda e: fn())
        cv.tag_bind(tag, "<Enter>", lambda e: cv.configure(cursor="hand2"))
        cv.tag_bind(tag, "<Leave>", lambda e: cv.configure(cursor=""))

    def _card_rarity_row(self, cv, rec, it, y, w, inline=False):
        """Item rarity: the trade site's own choices (Any ... Any Non-Unique), at the item's own rarity until changed.
        A pick only marks the card changed, like Seller: Search again sends it."""
        from .searchopts_page import default_opts
        from .trade import RARITY_CHOICES
        cur = {**default_opts(it), **(rec.get("opts") or {})}.get("rarity")
        names = [n for n, _v in RARITY_CHOICES]
        var = tk.StringVar(value=next((n for n, v in RARITY_CHOICES if v == cur), names[0]))
        cb = dropdown(cv, var, names, width=20, **({"font": _f(cv, 9)} if _k(cv) != 1 else {}))
        bw, bh = combo_fit(cb, names)
        bh = max(bh, _s(cv, 26))                     # (the Trade filters' boxes: the same height)
        if not inline:
            bw = min(bw, w - _s(cv, 114))
        bx = (w - _s(cv, 4) - bw) if inline else _s(cv, 110)
        mid = y + _s(cv, 9) if inline else y - _s(cv, 2) + bh // 2
        lab = cv.create_text(bx - _s(cv, 8) if inline else (_s(cv, 4) if _cl(cv) else 16), mid,
                             text="Item rarity", anchor="e" if inline else "w", font=_f(cv, 9), fill=C["muted"],
                             tags=("cardrarity",))
        if inline:                                   # (a long base name: the rarity gets its own row under it)
            base_bb = cv.bbox("cardbase_text")
            lab_bb = cv.bbox(lab)
            if base_bb and lab_bb and base_bb[2] + _s(cv, 8) > lab_bb[0]:
                cv.delete(lab)
                cb.destroy()
                return self._card_rarity_row(cv, rec, it, y + _s(cv, 24), w)
        cb.bind("<<ComboboxSelected>>", lambda e: self.card_rarity_pick(rec, dict(RARITY_CHOICES)[var.get()]))
        top = y + _s(cv, 9) - bh // 2 if inline else y - _s(cv, 2)   # (inline: centered on the base type's line)
        cv.create_window(bx, top, window=cb, anchor="nw", width=bw, height=bh)
        self.card_opts["rarity"] = var
        return top + bh if inline else max(y + _s(cv, 24), top + bh + _s(cv, 2))

    def card_rarity_pick(self, rec, rarity):
        """Item rarity picked: a Normal or Magic gear base is searched as a base - Base type and Item level ticked,
        as a white / blue base's own search does, and below the item's own rarity no mod (trade.as_base). Another
        pick puts back what that set. The card is drawn again so its rows show it; nothing is searched until Search.
        Base type and Item level are kept in the item's opts as they are, never left to the defaults: the defaults
        follow the item's search plan, which a later read can change (a favorite, Search again)."""
        from .trade import as_base
        it = rec["item"]
        was = as_base(rec)
        self.search_opt_set(rec, "rarity", rarity, redraw=False)
        if it.get("gear") and not it.get("waystone") and it.get("base"):
            from .gear import ILVL_TOP
            lv = it.get("ilvl")
            want = {"base": "same", "ilvl": {"min": min(lv, ILVL_TOP)} if lv else None}
            o = dict(rec.get("opts") or {})
            for key, val in want.items():
                if val is None:
                    continue
                if rarity in ("normal", "magic"):
                    if key == "base" or not o.get(key):
                        o[key] = val
                elif o.get(key) == val:
                    o.pop(key)
            if o:
                rec["opts"] = o
            else:
                rec.pop("opts", None)
            now = as_base(rec)
            if now and not was:                       # (ticks made on the rare: put aside, back on another pick)
                ov = rec.get("ov") or {}
                rec["ov_rare"] = {k: v for k, v in ov.items() if v != "ignore"}
                rec["ov"] = {k: v for k, v in ov.items() if v == "ignore"}
            elif was and not now:
                rec["ov"] = {**rec.pop("ov_rare", {}), **(rec.get("ov") or {})}
        self.card_changed(rec)

    def _card_base_row(self, cv, rec, it, y, w):
        """Base type: ticked = this base only; unticked = any base of its kind."""
        from .searchopts_page import default_opts
        cur = {**default_opts(it), **(rec.get("opts") or {})}
        on = cur.get("base") == "same"
        tag = "cardbase"
        s_ = lambda n: _s(cv, n)                                  # noqa: E731
        cv.create_rectangle(4, y - s_(2), w - 4, y + s_(18), outline="", fill=_card_bg(cv), tags=(tag,))
        self._card_box(cv, s_(10), y + s_(2), on, tag)
        txt = cv.create_text(s_(32), y, text=f"Base type: {it['base']}" if on else f"Any {it.get('class') or 'base'}",
                             anchor="nw", font=_f(cv, 10), fill=C["text"] if on else C["muted"],
                             tags=(tag, "cardbase_text"))
        st = {"on": on}

        def click():
            st["on"] = not st["on"]
            self.search_opt_set(rec, "base", "same" if st["on"] else "class", redraw=False)
            self.card_opts["base"] = st["on"]
            if self._card_mark(rec):                  # 2.104.1: painted in place
                self._card_box_paint(cv, s_(10), y + s_(2), st["on"], tag)
                try:
                    cv.itemconfigure(txt, text=f"Base type: {it['base']}" if st["on"] else
                                     f"Any {it.get('class') or 'base'}", fill=C["text"] if st["on"] else C["muted"])
                except tk.TclError:
                    pass
        self._card_tick_box(cv, rec, tag, lambda: st["on"], lambda on_: click() if st["on"] != on_ else None)
        self.card_opts["base"] = on
        return y + s_(22)

    @staticmethod
    def _card_misc_keys(it, flag_rows=None):
        """Miscellaneous' Any / Yes / No - every flag the trade site offers, in one place. The item's own flags come
        first and start at Yes (owner decision A: the same flag only); Corrupted and Crafted are there for every item
        (Corrupted: the route's own default; Crafted: Any). Words only - no icons here (owner): the Yes / No / Any
        value is the cue."""
        from .trade import MISC_OPTS, site_has
        del flag_rows                                            # (Round 18: no flag toggles in Properties)
        names = {k: n for k, n, _f in MISC_OPTS}
        names["corrupted"] = "corrupted"
        rows = [(k, label) for k, label in MISC_ROWS if site_has("misc_filters", names[k])]
        has = set(it.get("flags") or ()) | ({"corrupted"} if it.get("corrupted") else set())
        return [r for r in rows if r[0] in has] + \
            [r for r in rows if r[0] not in has]                 # (its own: the word and its Yes - no icons, never color alone)

    def _card_divider(self, cv, word, y, w):
        """PREFIXES / SUFFIXES: a small word and a line across the card. -> the y under it."""
        from . import themes as _th
        s_ = lambda v: _s(cv, v)
        t = cv.create_text(s_(4), y + s_(6), text=word, anchor="w", font=_f(cv, 8, "bold"), fill=C["muted"],
                           tags=("carddiv",))
        bb = cv.bbox(t) or (0, y, s_(60), y + s_(12))
        cv.create_line(bb[2] + s_(8), y + s_(6), w - s_(4), y + s_(6), fill=_th.mix(_card_bg(cv), C["text"], .18),
                       tags=("carddiv",))
        return y + s_(14)

    def _card_opt_row(self, cv, rec, key, label, have, y, w, lower=False, color=None):
        """[✓] Quality: +22%   [min] [max] - one of the item's own filters (rec["opts"][key]); ticked = searched.
        lower: less is better (Reload time) - ticking it puts your number in Max."""
        from .searchopts_page import default_opts
        cur = {**default_opts(rec["item"]), **(rec.get("opts") or {})}.get(key)
        if isinstance(cur, dict):
            lo, hi = cur.get("min"), cur.get("max")
        else:
            lo, hi = cur, None
        on = cur not in (None, "", 0, {})
        tag = f"cardopt_{key}"
        s_ = lambda n: _s(cv, n)                                  # noqa: E731
        cv.create_rectangle(4, y - s_(2), _vbox_x(cv, w, 0) - 4, y + s_(18), outline="", fill=_card_bg(cv),
                            tags=(tag,))
        self._card_box(cv, s_(10), y + s_(2), on, tag)
        from . import themes as _th
        lit = color or C["text"]                     # 3.3.0 owner: Str / Dex / Int in the game's colors
        txt = cv.create_text(s_(32), y, text=label, anchor="nw", font=_f(cv, 10),
                             fill=lit if on else _th.mix(_card_bg(cv), lit, .6), tags=(tag,))
        st = {"on": on}
        boxes = {}
        for i, (k, v) in enumerate((("min", lo if on else None if lower else have),
                                    ("max", hi if on else have if lower else None))):
            e = self._card_entry(cv, "" if v is None else f"{v:g}" if isinstance(v, float) else str(v))
            cv.create_window(_vbox_x(cv, w, i), y - 1, window=e, anchor="nw", width=s_(CARD_BOX), height=s_(20))
            boxes[k] = e

        def take(turn_on=True):
            vals = {}
            for k, e in boxes.items():
                tx = e.get().strip().replace(",", ".")
                try:
                    vals[k] = (float(tx) if key in FLOAT_OPTS else int(float(tx))) if tx else None
                except ValueError:
                    e.config(highlightbackground=C["red"])
                    return None
            if not turn_on or (vals["min"] is None and vals["max"] is None):
                vals = None
            self._card_opt_store(rec, key, vals)
            st["on"] = vals is not None
            self.card_opts[key] = (boxes, st["on"])
            if key == "ilvl":
                self.card_ilvl = (boxes["min"], st["on"])
            if self._card_mark(rec):                  # 2.104.1: painted in place
                self._card_box_paint(cv, s_(10), y + s_(2), st["on"], tag)
                try:
                    cv.itemconfigure(txt, fill=lit if st["on"] else _th.mix(_card_bg(cv), lit, .6))
                except tk.TclError:
                    pass
            return vals
        def keep(_e=None):                      # 2.103.4 (feedback: a typed tier went back to 15 on Search): a
            vals = {}                           # number is kept as you type, like the mods' Min / Max - not only
            for k, e in boxes.items():          # on Enter
                tx = e.get().strip().replace(",", ".")
                try:
                    vals[k] = (float(tx) if key in FLOAT_OPTS else int(float(tx))) if tx else None
                    e.config(highlightbackground=C["line"])
                except ValueError:
                    e.config(highlightbackground=C["red"])
                    return
            self._card_opt_store(rec, key, vals if vals["min"] is not None or vals["max"] is not None else None)
            rec["changed"] = True
        self._card_tick_box(cv, rec, tag, lambda: st["on"], lambda on: take(on))
        for e in boxes.values():
            e.bind("<KeyRelease>", keep, add="+")
            e.bind("<Return>", lambda _e: (take(True), "break")[-1])
        self.card_opts[key] = (boxes, on)
        if key == "ilvl":
            self.card_ilvl = (boxes["min"], on)
        return y + s_(22)

    def _card_opt_store(self, rec, key, vals):
        """None = not searched (kept as None when the item's own search would use it - white bases)."""
        self.search_opt_set(rec, key, {k: v for k, v in vals.items() if v is not None} if vals else None,
                            redraw=False)

    def card_ilvl_set(self, rec, on, text=None):
        """Item level on (with its number as the minimum) or off; prices the item again."""
        try:
            n = int(float(str(text).strip())) if on else None
        except (TypeError, ValueError):
            n = rec["item"].get("ilvl")
        self._card_opt_store(rec, "ilvl", {"min": max(1, min(100, n))} if n else None)
        self.card_changed(rec)
        return n

    def _card_tri(self, cv, rec, key, label, x, y, facts, lw=92, cell=None):
        """Corrupted: Any / Yes / No - a click anywhere on its row steps through them (this item's search only).
        Owner pick (Flags mockup B, every item card): a plain row cell px wide - the label on the left (the text's
        color when set, muted at Any), the value as a small pill on the right: a set one (Yes / No) lit - an
        accent-tinted pill, accent words; Any muted, no pill. The word always says it. A faint line under the row."""
        from . import themes as _th
        from .searchopts_page import default_opts
        cur = {**default_opts(rec["item"]), **(rec.get("opts") or {})}.get(key) or "any"
        tag = f"cardtri_{key}"
        cell = cell or (lw + 80)
        bg = _card_bg(cv)
        h = _s(cv, 26)
        cv.create_rectangle(x, y, x + cell, y + h, fill=bg, outline="", tags=(tag, "cardtri_hit"))   # (the row clicks)
        cv.create_line(x, y + h, x + cell, y + h, fill=_th.mix(bg, C["text"], .06), tags=(tag, "cardtri_line"))
        lab = cv.create_text(x + 4, y + h // 2, text=label, anchor="w", font=_f(cv, 9), tags=(tag,),
                             width=max(40, cell - _s(cv, 60)))     # (the value's room: "Any ▾" and its pill)
        val = cv.create_text(x + cell - _s(cv, 12), y + h // 2, text="", anchor="e", font=_f(cv, 9, "bold"),
                             tags=(tag,))
        pill_tag = f"{tag}_pill"

        hit = cv.find_withtag(tag)[0]
        k_row = _k(cv)                                   # (the flags may be drawn at a smaller scale of their own)

        def paint(v):
            """In place: the words, their colors and the pill (only this row's items), where the row is now (a fold
            may have moved it), in its section's body (a fold hides it with the row)."""
            on = v != "any"
            cv.itemconfigure(lab, fill=C["text"] if on else C["muted"])
            cv.itemconfigure(val, text=f"{v.title()} ▾", fill=C["accent"] if on else C["muted"])
            cv.delete(pill_tag)
            bb = cv.bbox(val)
            y_ = (cv.coords(hit) or [0, y])[1]
            if on and bb:
                p = lambda n: int(round(n * k_row))       # noqa: E731
                body = tuple(t_ for t_ in cv.gettags(hit) if t_.startswith("cardbody_"))
                pill = _th.round_rect(cv, bb[0] - p(8), y_ + p(4), bb[2] + p(8), y_ + h - p(4), p(9),
                                      fill=_th.mix(bg, C["accent"], .18), outline="", tags=(tag, pill_tag) + body)
                cv.tag_lower(pill, val)
        paint(cur)
        st = {"cur": cur}

        def click():
            st["cur"] = nxt = {"any": "yes", "yes": "no", "no": "any"}[st["cur"]]
            self.search_opt_set(rec, key, nxt, redraw=False)
            self.card_tris[key] = nxt
            if self._card_mark(rec):                  # 2.104.1: painted in place
                try:
                    paint(nxt)
                    self._card_misc_count(cv, rec)
                except tk.TclError:
                    pass
        self._card_click(cv, tag, click)
        TagTip(cv, tag, misc_tip(key, label))
        self.card_tris[key] = cur

    def _card_misc_count(self, cv, rec):
        """MISCELLANEOUS  (n) (Price Checks: ITEM FLAGS · n set) - the count follows the picks, in place."""
        from .searchopts_page import default_opts
        cur = {**default_opts(rec["item"]), **(rec.get("opts") or {})}
        grid = self._card_misc_keys(rec["item"])
        n = sum(1 for key, _l in grid if cur.get(key) not in (None, "any", "", "Any"))
        head = CARD_SECTIONS["misc"] + (f" · {n} set" if n else "") if _cl(cv) else \
            "MISCELLANEOUS" + (f"  ({n})" if n else "")       # (Price Checks: ITEM FLAGS · 2 set)
        sec = (getattr(cv, "_secs", None) or {}).get("misc")
        if sec is not None:                           # (a fold later writes the head again: the count it has now)
            sec["head"] = head
        cv.itemconfigure("cardsec_misc", text="▾ " + head)

    # ---------------- ▸ Advanced (2.79.0): everything that isn't a filter
    def _detail_advanced(self, d, rec, it, wrap):
        P1 = C["panel"]

        def block(title):
            f = tk.Frame(d, bg=P1, padx=12, pady=8, highlightthickness=1, highlightbackground=C["line"])
            f.pack(fill="x", pady=(8, 0))
            tk.Label(f, text=title, bg=P1, fg=C["steel"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
            return f
        # (2.105.0: no LISTING STATUS - "Listed at" / "Sold for" are gone)
        if rec.get("est") is not None and not rec.get("nomatch") and not rec.get("manual") and not rec.get("skip"):
            eq, opt = RATES.equivalents(rec["est"]), RATES.list_options(rec["est"])
            if eq or opt:
                b = block("IF YOU LIST IT")
                if eq:
                    tk.Label(b, text="≈ " + "  ·  ".join(f"{_amt(a)} {cur}" for cur, a in eq), bg=P1, fg=C["text"],
                             font=("Segoe UI", 9), anchor="w", wraplength=wrap - 30, justify="left").pack(fill="x")
                if opt:
                    tk.Label(b, text="Round to:  " + opt, bg=P1, fg=C["good"], font=("Segoe UI", 9, "bold"),
                             anchor="w", wraplength=wrap - 30, justify="left").pack(fill="x")
        b = block("HOW IT'S PRICED")
        if it.get("gear"):
            tk.Label(b, text=(waystone.summary(it) if it.get("waystone") else gear.summary(it)) +
                     "".join("  ·  " + n for n in it.get("notes") or []), bg=P1, fg=C["muted"], font=("Segoe UI", 9),
                     anchor="w", wraplength=wrap - 30, justify="left").pack(fill="x", pady=(0, 4))
        if rec.get("priced_at"):
            tk.Label(b, text="Priced " + fmt_stamp(rec["priced_at"]), bg=P1, fg=C["muted"], font=("Segoe UI", 9),
                     anchor="w").pack(fill="x")
        hb = tk.Frame(b, bg=P1)
        hb.pack(fill="x")
        self._detail_how(hb, rec, wrap - 30)
        rolls = [m for m in it.get("mods") or [] if m.get("roll") is not None or m.get("tier")]
        if rolls:
            b = block("EACH MOD'S ROLL AND TIER")
            for m in rolls:
                bits = [x for x in ((f"{(m.get('kind') or ' ')[0]}{m['tier']}" if m.get("tier") else ""),
                                    (f"roll {round(m['roll'] * 100)}%" if m.get("roll") is not None else ""),
                                    ", ".join(sorted(m.get("flags") or []))) if x]
                tk.Label(b, text=f"{pretty(m['text'])}  ·  " + "  ·  ".join(bits), bg=P1, fg=C["muted"],
                         font=("Segoe UI", 9), anchor="w", wraplength=wrap - 30, justify="left").pack(fill="x")
        b = block("RAW TEXT")
        self._detail_raw(b, rec, wrap - 30)
        ttk.Button(b, text="Copy name  [C]", command=lambda: self.copy_name(rec, True)).pack(anchor="w", pady=(8, 0))

    def _card_mod_row(self, cv, rec, m, y, w, font, colr, text):
        """2.74.4: one mod on the item card: [✓] tier  text. -> the next row's y."""
        order = getattr(self, "_card_order", None) or {}         # (Price Checks: the number it had before its look)
        idx = order.get(id(m), 1000 + len(self.card_rows)) if order else len(self.card_rows)
        tag = f"cardrow{idx}"
        on = mod_impact(rec, m) != "ignore"
        can = bool(m.get("sid")) or not rec.get("resolved")
        s_ = lambda n: _s(cv, n)                                  # noqa: E731
        box, bx, tx = s_(14), s_(10), s_(32)
        dl = _cl(cv)
        word = KIND_WORD.get(m.get("kind") or "")           # 3.0.6 (owner): an implicit always says so, any width
        # (3.3.0 owner: no "Fractured · " / "Desecrated · " - its color and its "... only" box say it already)
        if word and not text.startswith(word):
            text = f"{word} \u00b7 {text}"
        hit = cv.create_rectangle(4, y - s_(2), w - 4, y + s_(18), outline="", fill=_card_bg(cv), tags=(tag,))   # the row's click area
        from .listingcard import tier_tag                   # 3.3.0 owner: C, S1F, S1D
        fl_ = m.get("flags") or ()
        sid_ = str(m.get("sid") or "")
        kind_ = "crafted" if m.get("group") == "crafted" or "crafted" in fl_ or sid_.startswith("crafted.") else \
            next((x for x in ("fractured", "desecrated") if x in fl_ or sid_.startswith(x + ".")), "explicit")
        tier = tier_tag(f"{(m.get('kind') or ' ')[0]}{m['tier']}" if m.get("tier") else "", kind_)
        if tier:
            from .listingcard import tier_parts
            main_, mark_, mcol_ = tier_parts(tier)
            tid_ = cv.create_text(tx, y + 1, text=main_, anchor="nw", font=_f(cv, 8), fill=C["muted"],
                                  tags=(tag, f"cardtier{idx}"))
            if mark_:                                        # (r74 owner: •F / •D in their colors)
                bb_ = cv.bbox(tid_) or (tx, y, tx + 14, y)
                cv.create_text(bb_[2], y + 1, text=mark_, anchor="nw", font=_f(cv, 8), fill=mcol_,
                               tags=(tag, f"cardtier{idx}"))
            if dl:                                           # (one hover: what P1 / S3 means)
                TagTip(cv, f"cardtier{idx}", f"{m.get('kind') or 'Mod'}, tier {m['tier']} (1 is the best roll)")
            tx += s_(22)
        cb2 = 2 * s_(CARD_BOX)
        right = (cb2 + s_(16) if self._card_has_vals(rec, m) else 0) + s_(20)     # 2.78.3: Min / Max; 2.79.0: ★
        from .ratemods import key_for
        rkey = key_for(rec, m) if can else None
        if rkey:
            right = cb2 + s_(16 + 20 + 30)                   # 2.97.0: Rate ▾; 2.103.1: it sits by the Min / Max column,
                                                             # so a row without boxes keeps that room too (no overlap)
        fl0 = m.get("flags") or ()
        src0 = next((x for x in ("fractured", "desecrated") if x in fl0 or str(m.get("sid") or "").startswith(x + ".")),
                    None)
        if src0:                                             # 2.97.2: fractured tan, desecrated green
            colr = MOD_COL[src0]
        elif kind_ == "crafted":                             # r77 owner: crafted in the Enchant line's blue
            colr = MOD_COL["crafted"]
        from . import themes as _th2                         # unticked: its own color, dimmed (not gray)
        shown_c = colr if on and can else (_dim_mod(colr, cv) if can else C["muted"])
        room = w - tx - 12 - right
        if dl and m.get("kind") != "Total":                  # 3.3.0 owner: centered, as the game's item view
            tid = cv.create_text(tx + room // 2, y, text=text, anchor="n", font=font, width=room, justify="center",
                                 fill=shown_c, tags=("cardmod", tag, f"cardtxt{idx}"))
        else:
            tid = cv.create_text(tx, y, text=text, anchor="nw", font=font, width=room, justify="left",
                                 fill=shown_c, tags=("cardmod", tag, f"cardtxt{idx}"))
        bb = cv.bbox(tid)
        y1 = (bb[3] if bb else y + 16) + s_(4)
        from .pricecheck_page import broaden_offer
        from .trade import ov_key
        nxt = broaden_offer(rec) or {}
        if dl and nxt.get("drop") and on and can and nxt.get("drop") == ov_key(m):
            # 3.3.0 owner: Broaden Search's next step drops this mod - shown before you press (untick another to choose)
            from . import themes as _thn
            gold = "#f2d36b"
            cv.create_rectangle(s_(4), y - s_(3), w - s_(4), y1 - s_(1), outline=_thn.mix(_card_bg(cv), gold, .7),
                                dash=(3, 3), tags=(tag, "cardnext"))
            chip = cv.create_text(tx + room, y1 - s_(1), text="next to go", anchor="ne", font=_f(cv, 8),
                                  fill=gold, tags=(tag, "cardnext"))
            y1 = max(y1, (cv.bbox(chip) or (0, 0, 0, y1))[3] + s_(2))
        if not can:                                          # not on the trade site: nothing to tick
            nt = cv.create_text(tx, y1 - s_(2), text="not on the trade site", anchor="nw", font=_f(cv, 8),
                                fill=C["red"], tags=(tag,))
            y1 = max(y1 + s_(14), (cv.bbox(nt) or (0, 0, 0, 0))[3] + 2)
        elif m.get("unknown"):                               # a jewel mod 1.0 removed, outside Standard
            from .core.legacy_mods import UNKNOWN
            nt = cv.create_text(tx, y1 - s_(2), text=UNKNOWN, anchor="nw", font=_f(cv, 8), fill=C["muted"],
                                tags=(tag,))
            y1 = max(y1 + s_(14), (cv.bbox(nt) or (0, 0, 0, 0))[3] + 2)
        by = y + s_(2)
        rect = cv.create_rectangle(bx, by, bx + box, by + box, outline=_box_line(cv, can),
                                   fill=_tick_fill(cv, on and can), tags=("cardbox", tag))
        if on and can:
            cv.create_line(*_tick(cv, bx, by), fill=_tick_ink(cv), width=2, tags=(tag, f"cardchk{idx}"))
        self.card_paint[idx] = {"cv": cv, "rec": rec, "colr": colr, "can": can, "bx": bx, "by": by, "tag": tag}
        fl = m.get("flags") or ()
        src = next((x for x in ("fractured", "desecrated") if x in fl or str(m.get("sid") or "").startswith(x + ".")),
                   None)
        if src and can:                                      # 2.79.0: a fractured mod says so; 2.93.0: and a box to
            only = bool((rec.get("only") or {}).get(norm(m["text"])))    # search it as fractured / desecrated only
            otag = f"cardonly{idx}"
            fc = MOD_COL[src]                                # 2.97.1 / 2.97.2: the mod's own color
            ob = s_(8)                                       # ...and a small box right under it, tied with └
            cv.create_text(tx + s_(14), y1 - s_(3), text="└", anchor="nw", font=_f(cv, 8), fill=fc, tags=(otag,))
            bx0 = tx + s_(26)                                # (3.3.0 owner: a little to the right, under the text)
            cv.create_rectangle(bx0, y1, bx0 + ob, y1 + ob, outline=fc, fill=fc if only else _card_bg(cv),
                                tags=(otag, otag + "_r"))
            if only:
                cv.create_line(*self._only_tick(cv, bx0, y1), fill="#120a04", width=2, tags=(otag, otag + "_c"))
            self.card_paint[idx].update(obx=bx0, oby=y1, ofc=fc)
            word = f"{src.title() if dl else src} only"
            ox = cv.create_text(bx0 + ob + s_(4), y1 - s_(2), text=word, anchor="nw", font=_f(cv, 8), fill=fc,
                                tags=(otag,))
            self._card_tick_box(cv, rec, otag, lambda mm=m: bool((rec.get("only") or {}).get(norm(mm["text"]))),
                                lambda on, mm=m: self.card_only_click(rec, mm)
                                if bool((rec.get("only") or {}).get(norm(mm["text"]))) != on else None)
            self.card_onlys[idx] = (m, only, src)
            y1 = max(y1, (cv.bbox(ox) or (0, 0, 0, y1))[3] + 2)
        # (2.97.1: no "RUNE / SOCKETED" line - runes have their own AUGMENTS section)
        if dl:                                               # (a line under each mod, as the mockup's rows)
            y1 += s_(6)
            cv.create_line(0, y1 - s_(4), w, y1 - s_(4), fill=C["line"], tags=("cardsep",))
        cv.coords(hit, 4, y - s_(2), w - 4 - right, y1 - s_(2))
        if rkey and self.pc_ask_mod(rec) is m:               # 2.131.2: Ask me about mods I haven't rated
            try:
                y1 = self._card_ask_strip(cv, rec, m, rkey, tx, y1, w)
            except Exception:
                buglog.caught()
        if self._card_has_vals(rec, m):
            self._card_val_boxes(cv, rec, m, y - 1, w, on and can)
        if can and card_has_star(rec):                       # 2.79.0: ★ = must match (a click: on / off)
            imp = mod_impact(rec, m)
            star = cv.create_text(w - s_(14), y + 1, text="★" if imp == "high" else "☆", anchor="ne",
                                  font=_f(cv, 10), fill=C["good"] if imp == "high" else C["muted"],
                                  tags=(f"cardstar{idx}",))
            cv.tag_bind(star, "<Button-1>", lambda e, mm=m: self.card_set(      # 2.103.3: painted in place
                rec, mm, "normal" if mod_impact(rec, mm) == "high" else "high"))
            if dl:
                TagTip(cv, f"cardstar{idx}", "★ Must match: only listings with this mod. A click turns it on or off.")
        if m.get("added"):                                   # 3.3.0 owner: a mod you added has ✕ where its box is
            cv.itemconfigure(rect, outline="", fill=_card_bg(cv))
            cv.delete(f"cardchk{idx}")
            rm = f"cardrm{idx}"
            cv.create_text(bx + box / 2, by + box / 2, text="✕", anchor="center", font=_f(cv, 10, "bold"),
                           fill=C["text"], tags=(rm,))
            if dl:
                TagTip(cv, rm, "Remove")
            cv.tag_bind(rm, "<Button-1>", lambda e, mm=m: self.card_remove_added(rec, mm))
            cv.tag_bind(rm, "<Enter>", lambda e: cv.config(cursor="hand2"))
            cv.tag_bind(rm, "<Leave>", lambda e: cv.config(cursor=""))
        elif can:
            self._card_tick_box(cv, rec, tag, lambda mm=m: mod_impact(rec, mm) != "ignore",
                                lambda on, mm=m: self.card_toggle(rec, mm, on))
        if rkey:
            self._card_thumbs(cv, rec, m, rkey, idx, w, y)
        self.card_rows[idx] = (m, on, rect)
        return y1

    # ---------------- 2.131.2 (feedback: a tablet priced 124d sold near 225d - its unrated Expedition mod was left out;
    # asking to rate mods needs an opt-in): Ask me about mods I haven't rated
    def pc_ask_mod(self, rec):
        """The one mod a price check asks about: on Price Checks, switch on, a mod you never rated that isn't a
        must-match (★) - so a looser search may leave it out. None when there's nothing to ask."""
        if not SETTINGS.get("ask_unrated") or rec.get("src") != "pc" or rec.get("ask_skip"):
            return None
        from .ratemods import key_for, current
        for m in (rec.get("item") or {}).get("mods") or []:
            if not (m.get("sid") or not rec.get("resolved")):
                continue
            k = key_for(rec, m)
            if k and current([k]) is None and mod_impact(rec, m) != "high":
                return m
        return None

    def _card_ask_strip(self, cv, rec, m, key, x, y, w):
        """Under the mod: Not rated yet - how much does it matter? S A B C D F (Rate Mods' grades) / Not now.
        -> the next y. 2.131.3 (feedback: the rate up and down went against the Rate Mods page's tier system)."""
        P = C["panel2"]
        fr = tk.Frame(cv, bg=P, highlightthickness=1, highlightbackground=C["accent"], padx=8, pady=4)
        left_out = mod_impact(rec, m) == "ignore"
        top = tk.Frame(fr, bg=P)
        top.pack(fill="x")
        nb = tk.Label(top, text="Not now", bg=P, fg=C["muted"], font=_f(cv, 9, "underline"), cursor="hand2")
        nb.pack(side="right", anchor="n", padx=(8, 0))
        nb.bind("<Button-1>", lambda _e: self.pc_ask_answer(rec, m, key, None))
        Tooltip(nb, "Not on this item. Turn the asks off in Settings › Price checking.")
        tk.Label(top, text="? Not rated yet, " + ("so it's left out of the search: " if left_out else "so a looser "
                 "search can leave it out: ") + "how much does it matter for the price?", bg=P, fg=C["accent"],
                 font=_f(cv, 9),
                 anchor="w", justify="left", wraplength=max(120, w - x - 100)).pack(side="left", fill="x", expand=True)
        row = tk.Frame(fr, bg=P)
        row.pack(fill="x", pady=(4, 0))
        tips = {"S": "S - the price hangs on it", "A": "A - high", "B": "B - adds a little", "C": "C", "D": "D",
                "F": "F - ignore: buyers don't pay for it"}
        for i_, g_ in enumerate(("S", "A", "B", "C", "D", "F")):
            b_ = tk.Button(row, text=g_, bg=C["panel"], fg=C["text"], activebackground=C["odd"],
                           activeforeground=C["text"], relief="flat", bd=0, highlightthickness=1,
                           highlightbackground=C["line"], font=_f(cv, 9, "bold"), width=2, pady=2,
                           cursor="hand2",
                           command=lambda g=("ignore" if g_ == "F" else g_): self.pc_ask_answer(rec, m, key, g))
            b_.pack(side="left", padx=(0 if i_ == 0 else 4, 0))
            Tooltip(b_, tips[g_] + " - for every item like it. Same grades as Mod Lab.")
        fr.update_idletasks()
        h = fr.winfo_reqheight()
        cv.create_window(x, y, window=fr, anchor="nw", width=max(160, w - x - 12))
        self.card_ask = (rec.get("id"), fr)
        return y + h + 6

    def pc_ask_answer(self, rec, m, key, grade):
        """S..D or "ignore" (F) - Rate Mods' grade, the same rating as Rate ▾, kept for every item like it; then the
        item is priced again. None (Not now): no more asks on this item."""
        if grade is None:
            rec["ask_skip"] = True
            # 2.138.3 (feedback: Not now on price checks did not go away when clicked):
            # Price Checks' card isn't the shown_rec one - it's redrawn there (the listings stay)
            if rec.get("src") == "pc" and rec.get("id") == getattr(self, "pc_rid", None):
                self.pc_show(rec, card_only=True)
            elif rec.get("src") == "fav":
                self.fav_rec_changed(rec, card_only=True)
            elif getattr(self, "shown_rec", None) is rec:
                self.show_detail(rec)
            return None
        self.card_thumb(rec, m, key, grade)
        self.status_text, self.status_until = ("Rated F, doesn't matter. Pricing again…" if grade == "ignore" else
                                               f"Rated {grade} - pricing again…"), time.time() + 6
        self.reprice([rec["id"]])
        return grade

    # ---------------- 2.78.3 (feedback: no way to check item level or enter mod values / ranges):
    # on the card itself - the item level with its own check box, Min / Max beside each mod
    # ---------------- 3.3.0 owner: + Add mod - search the mods the item's class can roll, add one to the search
    def _card_add_mod_link(self, cv, rec):
        from . import addmod
        bb = cv.bbox("cardsec_stats")
        if not bb or not addmod.candidates(rec):
            return
        tag = "cardaddmod"
        lines = [i for i in cv.find_overlapping(bb[2] + 2, bb[1] + 6, bb[2] + 300, bb[1] + 10)
                 if cv.type(i) == "line"]
        for i in lines:                                      # the head's rule starts after the link
            c = cv.coords(i)
            cv.coords(i, c[0] + _s(cv, 84), c[1], c[2], c[3])
        cv.create_text(bb[2] + _s(cv, 12), bb[1], text="+ Add mod", anchor="nw", font=_f(cv, 9, "bold"),
                       fill=C["accent"], tags=(tag,))
        cv.tag_bind(tag, "<Button-1>", lambda e: self.card_add_mod_open(cv, rec, e.x_root, e.y_root))
        cv.tag_bind(tag, "<Enter>", lambda e: cv.config(cursor="hand2"))
        cv.tag_bind(tag, "<Leave>", lambda e: cv.config(cursor=""))

    def play_done_sound(self):
        """Bulk Pricing finished: the app's sound (soe2/sound.py)."""
        from . import sound
        sound.play(self.root)

    def card_remove_added(self, rec, m):
        """Take a mod you added with + Add mod off the item again, then price it again."""
        mods = (rec.get("item") or {}).get("mods") or []
        if m in mods:
            mods.remove(m)
        self.dirty = True
        self.show_detail(rec) if rec.get("src") != "pc" else self.pc_show(rec)
        self.reprice([rec["id"]])

    def card_add_mod_open(self, cv, rec, rx, ry):
        """The search box under + Add mod: type, pick a kind, click a mod or press Enter. Esc closes it."""
        from . import addmod
        from .sidebar import ink_on
        old = getattr(self, "_addmod_win", None)
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                pass
        rows = addmod.candidates(rec)
        win = tk.Toplevel(self.root)
        win.withdraw()                                       # placed first: shown at 0,0 it stayed there on Windows
        self._addmod_win = win
        win.overrideredirect(True)
        win.configure(bg=C["accent"])
        body = tk.Frame(win, bg=C["panel2"])
        body.pack(fill="both", expand=True, padx=1, pady=1)
        top = tk.Frame(body, bg=C["panel2"])
        top.pack(fill="x", padx=8, pady=(8, 4))
        q = tk.StringVar()
        ent = fieldmark.nolinks(
            tk.Entry(top, textvariable=q, bg=C["bg"], fg=C["text"], insertbackground=C["text"], relief="flat",
                     highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["accent"]))
        ent.pack(side="left", fill="x", expand=True, ipady=4)
        close = tk.Label(top, text="✕", bg=C["panel2"], fg=C["muted"], cursor="hand2", padx=8)
        close.pack(side="left")
        Tooltip(close, "Close")
        kinds = tk.Frame(body, bg=C["panel2"])
        kinds.pack(fill="x", padx=8, pady=(0, 4))
        kind = tk.StringVar(value="All")
        # 3.3.0 owner (mods looked missing - the rest were below, with nothing saying so): taller, and a scroll bar
        lbox = tk.Frame(body, bg=C["panel2"])
        lbox.pack(fill="both", expand=True, padx=8)
        lb = tk.Listbox(lbox, height=18, width=78, bg=C["panel2"], fg=C["text"], selectbackground=C["accent"],
                        selectforeground=ink_on(C["accent"]), highlightthickness=0, relief="flat", activestyle="none",
                        font=("Segoe UI", 10))
        sb = ttk.Scrollbar(lbox, orient="vertical", command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        foot_ = tk.Frame(body, bg=C["panel2"])
        foot_.pack(fill="x", padx=8, pady=(2, 8))
        tk.Label(foot_, text="↑↓ move · Enter adds · Esc closes", bg=C["panel2"], fg=C["muted"],
                 font=("Segoe UI", 9)).pack(side="left")
        grip = tk.Label(foot_, text="◢", bg=C["panel2"], fg=C["muted"], cursor="size_nw_se")  # 3.3.0 r73: resize
        grip.pack(side="right")
        Tooltip(grip, "Drag to resize")

        def _grip_start(e):
            grip._from = (e.x_root, e.y_root, win.winfo_width(), win.winfo_height())

        def _grip_move(e):
            x0, y0, w0, h0 = getattr(grip, "_from", (e.x_root, e.y_root, win.winfo_width(), win.winfo_height()))
            win.geometry(f"{max(360, w0 + e.x_root - x0)}x{max(240, h0 + e.y_root - y0)}")
        grip.bind("<Button-1>", _grip_start)
        grip.bind("<B1-Motion>", _grip_move)
        shown = []

        def fill(*_):
            # 3.3.0 owner r73: grouped by where a mod comes from - normal, desecrated, crafted - and by side; each A to
            # Z under its own heading, a desecrated or crafted mod marked with its side
            hits = addmod.matches(rows, q.get(), kind.get())[:300]
            plain_ = lambda r: not r.get("desecrated") and not r.get("crafted") and not r.get("rune")
            groups = (("PREFIXES", lambda r: plain_(r) and r["kind"] in ("Prefix", "Either")),
                      ("SUFFIXES", lambda r: plain_(r) and r["kind"] == "Suffix"),
                      (addmod.RUNE_HEAD, lambda r: r.get("rune") and not r.get("desecrated")),
                      ("DESECRATED", lambda r: r.get("desecrated")),
                      ("CRAFTED", lambda r: r.get("crafted")))
            shown[:] = []
            lb.delete(0, "end")
            for head, fits in groups:
                part = sorted((r for r in hits if fits(r)), key=lambda r: (r["kind"] != "Prefix", r["text"].lower()))
                if not part:
                    continue
                lb.insert("end", head)
                lb.itemconfig("end", fg=C["accent"], selectbackground=C["panel2"], selectforeground=C["accent"])
                shown.append(None)
                for r in part:
                    side = f"   · {r['kind']}" if (r.get("desecrated") or r.get("crafted") or r.get("rune")) and \
                        r["kind"] != "Either" else ""
                    lb.insert("end", "   " + r["text"] + side + (f" · {r['rune']}" if r.get("rune") else ""))
                    shown.append(r)
            first = next((i for i, r in enumerate(shown) if r is not None), None)
            if first is not None:
                lb.selection_set(first)
            else:
                lb.insert("end", "No mod matches.")

        def pick_kind(k):
            kind.set(k)
            for b, kk in kbtn:
                b.config(bg=C["accent"] if kk == k else C["panel2"], fg=ink_on(C["accent"]) if kk == k else C["text"])
            fill()
        kbtn = []
        for k in ("All", "Prefix", "Suffix", "Desecrated", "Crafted"):
            b = tk.Label(kinds, text=k, bg=C["panel2"], fg=C["text"], padx=8, pady=1, cursor="hand2",
                         highlightthickness=1, highlightbackground=C["line"])
            b.pack(side="left", padx=(0, 8))
            b.bind("<Button-1>", lambda e, k=k: pick_kind(k))
            kbtn.append((b, k))

        def done(_e=None):
            sel = lb.curselection()
            if not shown or not sel or sel[0] >= len(shown) or shown[sel[0]] is None:
                return
            m = addmod.add(rec, shown[sel[0]], self.engine)
            win.destroy()
            if m is None:
                self._say("The trade site has no filter for that mod.", 8)
                return
            self.card_set(rec, m, "normal")
            self.show_detail(rec) if getattr(self, "shown_rec", None) is rec else self._card_mark(rec)

        def move(d):
            sel = lb.curselection()
            i = max(0, min(len(shown) - 1, (sel[0] if sel else -1) + d))
            while 0 <= i < len(shown) and shown[i] is None:          # (headings are skipped)
                i += d
            if not 0 <= i < len(shown):
                return "break"
            lb.selection_clear(0, "end")
            lb.selection_set(i)
            lb.see(i)
            return "break"
        q.trace_add("write", fill)
        ent.bind("<Return>", done)
        ent.bind("<Down>", lambda e: move(1))
        ent.bind("<Up>", lambda e: move(-1))
        lb.bind("<Double-Button-1>", done)
        lb.bind("<ButtonRelease-1>", done)
        for w_ in (win, ent, lb):
            w_.bind("<Escape>", lambda e: win.destroy())
        close.bind("<Button-1>", lambda e: win.destroy())
        pick_kind("All")
        from .style import place_near                       # stays on the card's monitor, not the main one
        try:
            bb = cv.bbox("cardaddmod")
            if bb:
                rx, ry = cv.winfo_rootx() + bb[0], cv.winfo_rooty() + bb[3]
        except tk.TclError:
            pass
        place_near(self.root, win, rx, ry + 4)
        win.attributes("-topmost", True)
        win.deiconify()
        win.lift()
        try:
            win.take_keyboard(ent) if hasattr(win, "take_keyboard") else ent.focus_force()
        except tk.TclError:
            pass

        def gone(_e=None):                                   # a click anywhere else closes it
            def check():
                try:
                    f = win.focus_get()
                except (tk.TclError, KeyError):
                    f = None
                if f is None or not str(f).startswith(str(win)):
                    if win.winfo_exists():
                        win.destroy()
            win.after(150, check)
        win.bind("<FocusOut>", gone)

    def _card_has_vals(self, rec, m):
        if m.get("typed_only"):                             # 2.103.1: a waystone's mods - a range only if you type one
            return m.get("value") is not None and bool(m.get("sid"))
        return m.get("value") is not None and not m.get("novalue") and (bool(m.get("sid")) or not rec.get("resolved"))

    def _card_entry(self, cv, text, enabled=True):
        e = fieldmark.nolinks(
            tk.Entry(cv, width=5, bg=C["bg"] if _cl(cv) else C["panel"], fg=C["text"], insertbackground=C["text"],
                     relief="flat", highlightthickness=1, highlightbackground=C["line"],
                     highlightcolor=C["accent"], font=_f(cv, 9), justify="center",
                     disabledbackground=_card_bg(cv), disabledforeground=C["muted"]))
        e.insert(0, text)
        if not enabled:
            e.config(state="disabled")
        return e

    def _card_val_boxes(self, cv, rec, m, y, w, enabled):
        """Min / Max for one mod - what the search uses; typing changes it for this item; Enter prices it again."""
        saved = m.pop("uval", None)
        try:
            auto = vfilter(m) or {}
        finally:
            if saved is not None:
                m["uval"] = saved
        cur = m.get("uval") if m.get("uval") is not None else auto
        boxes = {}
        for i, key in enumerate(("min", "max")):
            v = cur.get(key)
            e = self._card_entry(cv, "" if v is None else f"{v:g}", enabled)
            cv.create_window(_vbox_x(cv, w, i), y, window=e, anchor="nw", width=_s(cv, CARD_BOX), height=_s(cv, 20))
            boxes[key] = e
        if m.get("uval") is not None:
            for e in boxes.values():
                e.config(highlightbackground=C["accent"])

        def keep(_e=None):
            vals = {}
            for key, e in boxes.items():
                t = e.get().strip().replace(",", ".")
                try:
                    vals[key] = float(t) if t else None
                    e.config(highlightbackground=C["line"])
                except ValueError:
                    e.config(highlightbackground=C["red"])
                    return False
            if vals["min"] is not None and vals["max"] is not None and vals["min"] > vals["max"]:
                boxes["max"].config(highlightbackground=C["red"])
                return False
            norm_auto = {k: (None if auto.get(k) is None else float(auto[k])) for k in ("min", "max")}
            before = m.get("uval")
            if vals == norm_auto:
                m.pop("uval", None)
            else:
                m["uval"] = vals
                for e in boxes.values():
                    e.config(highlightbackground=C["accent"])
            if m.get("uval") != before:                   # owner (3.0.6 checklist): a value you type is a filter
                rec["changed"] = True                     # change - the button says Search again, not Broaden
                v_ = self._card_view(rec)
                if v_ is not None or rec.get("src") == "pc":
                    self._card_search_paint(rec, v_)
            self.dirty = True
            return True
        for e in boxes.values():
            e.bind("<KeyRelease>", keep)
            e.bind("<Return>", lambda _e: (self.search_press([rec["id"]]) if keep() else None, "break")[-1])
        self.card_vals[id(m)] = boxes
        return boxes

    def card_only_click(self, rec, m):
        """2.104.1: the "fractured / desecrated only" box flips in place on Price Checks / Favorites."""
        on = not bool((rec.get("only") or {}).get(norm(m["text"])))
        idx = self._card_row_of(rec, m)
        v = self._card_view(rec)
        if idx is None or v is None:                  # (2.108.0: Bulk Pricing too)
            return self.card_only(rec, m, on)
        self._card_quiet = True
        try:
            self.card_only(rec, m, on)
        finally:
            self._card_quiet = False
        self._card_row_paint(v, idx)
        p = v.card_paint[idx]
        cv, otag = p["cv"], f"cardonly{idx}"
        if "obx" in p:
            try:
                c = cv.coords(otag + "_r")                   # (where the box is now: a fold may have moved it)
                bx0, y1 = (c[0], c[1]) if c else (p["obx"], p["oby"])
                cv.itemconfigure(otag + "_r", fill=p["ofc"] if on else _card_bg(cv))
                cv.delete(otag + "_c")
                if on:
                    cv.create_line(*self._only_tick(cv, bx0, y1), fill="#120a04", width=2, tags=(otag, otag + "_c"))
            except tk.TclError:
                pass
        return on

    @staticmethod
    def _only_tick(cv, x, y):
        """The tick in the small Fractured / Desecrated only box (8 px at scale 1)."""
        return [x + _s(cv, 1), y + _s(cv, 4), x + _s(cv, 3), y + _s(cv, 7), x + _s(cv, 7), y + _s(cv, 1)]

    def card_only(self, rec, m, on):
        """2.93.0 (feedback): search this fractured / desecrated mod only as fractured / desecrated (this item only)."""
        k = norm(m["text"])
        only = rec.setdefault("only", {})
        if on and mod_impact(rec, m) == "ignore":       # 2.97.0 (feedback: "only" did nothing): an unticked mod isn't
            self.toggle_mod(rec, m, True)               # searched at all - "only" ticks it too
        if on:
            only[k] = True
        else:
            only.pop(k, None)
        self.card_changed(rec)
        if getattr(self, "shown_rec", None) is rec and not getattr(self, "_card_quiet", False):
            self.show_detail(rec)
        return on

    def _card_thumbs(self, cv, rec, m, key, idx, w, y):
        """2.97.0 (feedback: ▲ / ▼ were a puzzle): "Rate ▾" left of Min - a menu S / A / B / C / D / F (ignore) / Clear,
        your rule for this mod on every item like it. Rated, it shows your grade ("A ▾"). With Community data sharing
        on it's your vote too."""
        if m.get("added"):                                   # 3.3.0 owner: a mod you added isn't on the item to rate
            return
        from .ratemods import current
        cur = current([key])
        x = _vbox_x(cv, w, 0) - _s(cv, 22)
        tag = f"cardrate{idx}"
        label = ("F" if cur == "ignore" else cur) if cur else "Rate"
        cv.create_text(x + _s(cv, 18), y + 1, text=label + " ▾", anchor="ne", font=_f(cv, 8, "bold" if cur else "normal"),
                       fill=(C["text"] if _cl(cv) else C["accent"]) if cur else C["muted"], tags=(tag, "cardthumb"))
        if _cl(cv):
            TagTip(cv, tag, f"Rated {label}: how much this mod matters - for every item like it." if cur else
                   "Rate this mod: how much it matters for every item like it. Same grades as Mod Lab.")
        cv.tag_bind(tag, "<Button-1>", lambda e: self.card_rate_menu(e, rec, m, key, cur))
        cv.tag_bind(tag, "<Enter>", lambda e: cv.configure(cursor="hand2"))
        cv.tag_bind(tag, "<Leave>", lambda e: cv.configure(cursor=""))
        self.card_thumbs[idx] = (m, key, cur)

    def card_rate_menu(self, e, rec, m, key, cur):
        from .ratemods import set_of
        s = set_of(rec) or ""
        what = (rec.get("item") or {}).get("name") if s.startswith("unique:") else \
            (rec.get("item") or {}).get("class") if s.startswith("gear:") else \
            {"tablet": "tablet", "jewel": "jewel", "waystone": "waystone", "relic": "relic"}.get(s, "item")
        menu = menu_theme(self.root)
        menu.add_command(label=f"Rate this mod for every {str(what).lower()}:", state="disabled")
        for g, label in (("S", "S - the price hangs on it"), ("A", "A"), ("B", "B - adds a little"), ("C", "C"),
                         ("D", "D"), ("ignore", "F - ignore (buyers don't pay for it)")):
            menu.add_command(label=("● " if g == cur else "    ") + label,
                             command=lambda g=g: self.card_thumb(rec, m, key, g))
        if cur:
            menu.add_separator()
            menu.add_command(label="Clear my rating", command=lambda: self.card_thumb(rec, m, key, None))
        self.card_rate_open = menu
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()
        return menu

    def card_thumb(self, rec, m, key, what):
        """▲ (High), ▼ (Ignore) or None (clear) for this mod's rule; the item waits for Search (Price Checks) or is
        priced again (Bulk Pricing)."""
        from .ratemods import apply
        apply([key], what)
        from .trade import ov_key
        (rec.get("ov") or {}).pop(ov_key(m), None)              # (the rule speaks for this item now)
        self.card_changed(rec)
        if getattr(self, "shown_rec", None) is rec:
            self.show_detail(rec)
        msg = {"up": "This mod matters - searched on every item like it.",
               "down": "F - this mod doesn't matter: left out on every item like it.",
               "ignore": "F - this mod doesn't matter: left out on every item like it.",
               None: "Your rating for this mod is cleared."}.get(what) or f"Rated {what} - on every item like it."
        self.status_text, self.status_until = msg, time.time() + 6
        return what

    # ---------------- 3.0.6 (owner: tick boxes by holding the left button and dragging across them - every box on
    # the card, as on the card over the game): the first box flips; every box the mouse then crosses takes that state.
    def _card_tick_box(self, cv, rec, tag, get_on, set_on):
        """A box on the card that drag-to-tick can cross: get_on() -> ticked now; set_on(on) ticks / unticks it
        (painted in place)."""
        ticks = getattr(cv, "_soe_ticks", None)
        if ticks is None:
            ticks = cv._soe_ticks = {}
        ticks[tag] = (get_on, set_on)
        cv.tag_bind(tag, "<Button-1>", lambda e: self._card_drag_start(cv, rec, tag))
        cv.tag_bind(tag, "<Enter>", lambda e: cv.configure(cursor="hand2"))
        cv.tag_bind(tag, "<Leave>", lambda e: cv.configure(cursor=""))
        if getattr(cv, "_soe_drag", None) is not True:
            cv._soe_drag = True
            cv.bind("<B1-Motion>", lambda e: self._card_drag_over(cv, e.x, e.y), add="+")
            cv.bind("<ButtonRelease-1>", lambda e: setattr(self, "_cdrag", None), add="+")

    def _card_drag_start(self, cv, rec, tag):
        get_on, set_on = cv._soe_ticks[tag]
        to = not get_on()
        self._cdrag = {"cv": cv, "to": to, "seen": {tag}}
        set_on(to)

    def _card_drag_over(self, cv, x, y):
        d = getattr(self, "_cdrag", None)
        if not d or d["cv"] is not cv:
            return
        ticks = getattr(cv, "_soe_ticks", None) or {}
        try:
            cx, cy = cv.canvasx(x), cv.canvasy(y)
            tags = [t for i in cv.find_overlapping(cx, cy, cx, cy) for t in cv.gettags(i)]
        except tk.TclError:
            return
        for t in tags:
            if t in ticks and t not in d["seen"]:
                d["seen"].add(t)
                get_on, set_on = ticks[t]
                if get_on() != d["to"]:
                    set_on(d["to"])

    def card_toggle(self, rec, m, checked):
        """2.74.4: a tick on the card - the same as the mod's switch further down (this item only)."""
        g = impact_key(norm(m["text"]))
        if self.card_set(rec, m, ("normal" if g == "ignore" else g) if checked else "ignore"):
            return
        if getattr(self, "shown_rec", None) is rec:
            self.show_detail(rec)

    def _card_view(self, rec):
        """2.103.3: the Price Checks / Favorites view showing this record's card, or None."""
        v = getattr(self, "pcv", None) if rec.get("src") == "pc" else \
            getattr(self, "favv", None) if rec.get("src") == "fav" else getattr(self, "bulkv", None)
        if v is None or getattr(v, "card_paint", None) is None:
            return None
        if rec["id"] != (getattr(self, "pc_rid", None) if rec.get("src") == "pc" else v.rid):
            return None
        if rec.get("src") not in ("pc", "fav") and getattr(self, "shown_rec", None) is not rec:
            return None
        return v

    def _card_row_of(self, rec, m):
        v = self._card_view(rec)
        if v is None:
            return None
        return next((i for i, (mm, _on, _r) in v.card_rows.items() if mm is m and i in v.card_paint), None)

    def card_set(self, rec, m, imp):
        """2.103.3 (feedback: every tick still flickered - the whole card was built again): on Price Checks a tick or
        a star changes only that row on the card, in place. -> True when done that way. 3.3.0 owner: a hybrid's other
        line follows (one mod, one tick)."""
        others = [x for x in self.hybrid_lines(rec, m) if x is not m]
        done = self._card_set_one(rec, m, imp)
        for x in others:
            self._card_set_one(rec, x, imp)
        return done

    def _card_set_one(self, rec, m, imp):
        idx = self._card_row_of(rec, m)
        if idx is None:
            self.set_item_impact(rec, m, imp)
            return False
        self._card_quiet = True
        try:
            self.set_item_impact(rec, m, imp)
        finally:
            self._card_quiet = False
        self._card_row_paint(self._card_view(rec), idx)
        return True

    def _card_row_paint(self, v, idx):
        from . import themes as _th2
        p = v.card_paint[idx]
        cv, rec, m, can = p["cv"], p["rec"], v.card_rows[idx][0], p["can"]
        imp = mod_impact(rec, m)
        on = imp != "ignore"
        try:
            cv.itemconfigure(f"cardtxt{idx}", fill=p["colr"] if on and can else
                             (_dim_mod(p["colr"], cv) if can else C["muted"]))
            rect = v.card_rows[idx][2]
            cv.itemconfigure(rect, fill=_tick_fill(cv, on and can))
            cv.delete(f"cardchk{idx}")
            if on and can:
                c = cv.coords(rect)                          # (where the box is now: a fold may have moved it)
                bx, by = (c[0], c[1]) if c else (p["bx"], p["by"])
                cv.create_line(*_tick(cv, bx, by), fill=_tick_ink(cv), width=2, tags=(p["tag"], f"cardchk{idx}"))
            cv.itemconfigure(f"cardstar{idx}", text="★" if imp == "high" else "☆",
                             fill=C["good"] if imp == "high" else C["muted"])
            for e in (v.card_vals.get(id(m)) or {}).values():
                e.config(state="normal" if on and can else "disabled")
        except tk.TclError:
            return
        v.card_rows[idx] = (m, on, rect)
        head = getattr(cv, "_stats_head", None)          # (Price Checks: MODS · n of m searched follows, in place)
        if head is not None:
            try:
                shut_ = not (getattr(cv, "_secs", {}).get("stats") or {}).get("open", True)
                cv.itemconfigure("cardsec_stats", text=("▸ " if shut_ else "▾ ") + head())
            except tk.TclError:
                pass
        self._card_search_paint(rec, v)

    def _detail_how(self, d, rec, wrap):
        """2.60.0: How it's priced - what was searched, why this confidence, each search."""
        P2 = C["panel2"]
        if rec["state"] != "done":
            tk.Label(d, text="Not priced yet.", bg=P2, fg=C["muted"],
                     anchor="w").pack(fill="x")
            return
        for txt, fg in ((rec.get("label"), C["text"]), ("; ".join(rec.get("conf_why") or []), C["muted"]),
                        (rec.get("memory"), C["muted"]), (rec.get("model"), C["muted"])):
            if txt:
                tk.Label(d, text=txt, bg=P2, fg=fg, anchor="w", wraplength=wrap, justify="left",
                         font=("Segoe UI", 9 if fg == C["muted"] else 10)).pack(fill="x", pady=(0, 4))
        if rec.get("prices"):
            tk.Label(d, text="cheapest: " + ",  ".join(fmt_price(p) for p in rec["prices"][:8]), bg=P2,
                     fg=C["text"], anchor="w", wraplength=wrap, justify="left").pack(fill="x", pady=(0, 4))
        if not rec.get("stages"):
            tk.Label(d, text="No trade searches were needed for this one.", bg=P2, fg=C["muted"],
                     anchor="w").pack(fill="x", pady=(8, 0))
        self._detail_stages(d, rec, wrap)
        if rec.get("qid"):
            trade_icon(ttk.Button(d, text="Trade Site  [O]", style="Primary.TButton",
                                  command=self.open_trade), color=C["bg"]).pack(fill="x", pady=(8, 0))

    def _detail_raw(self, d, rec, wrap):
        """2.60.0: the item text exactly as the game copied it."""
        P2 = C["panel2"]
        raw = (rec.get("raw") or "").strip()
        if not raw:
            tk.Label(d, text="No copied text kept for this item.", bg=P2, fg=C["muted"], anchor="w").pack(fill="x")
            return
        n = raw.count("\n") + 1
        tx = fieldmark.shown(tk.Text(d, height=min(40, n + 1), bg=C["odd"], fg=C["text"], font=(MONO, 9), relief="flat",
                                     highlightthickness=1, highlightbackground=C["line"], wrap="word", padx=8, pady=8))
        tx.insert("1.0", raw)
        tx.config(state="disabled")
        tx.pack(fill="x")

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(raw)
            self.app_toast("Copied the item text", kind="success")
        ttk.Button(d, text="Copy the item text", command=copy).pack(anchor="w", pady=(8, 0))

    def _detail_stages(self, d, rec, wrap):
        """The searches behind a price, one card each (2.60.0: the "How it's priced" tab)."""
        P2, P1 = C["panel2"], C["panel"]

        def box(parent, edge=None, pad=(12, 8)):            # 2.74.5: lighter
            return tk.Frame(parent, bg=P1, padx=pad[0], pady=pad[1], highlightthickness=1, highlightbackground=edge or C["line"])
        stages = rec.get("stages") or []
        if stages:
            tk.Label(d, text="HOW THIS PRICE WAS CALCULATED", bg=P2, fg=C["steel"], font=("Segoe UI", 9, "bold"),
                     anchor="w").pack(fill="x", pady=(8, 4))
            for i, s_ in enumerate(stages, 1):
                v = s_.get("verify") or {}
                sc = box(d, pad=(8, 8))
                sc.pack(fill="x", pady=2)
                top = tk.Frame(sc, bg=P1)
                top.pack(fill="x")
                link = tk.Label(top, text="open ↗", bg=P1, fg=C["accent"], cursor="hand2", font=("Segoe UI", 9, "bold"))
                link.pack(side="right", padx=(8, 0))
                link.bind("<Button-1>", lambda _e, q=s_["qid"]: self.open_qid(q))
                tk.Label(top, text=f"{i}. {s_['name']}", bg=P1, fg=C["text"] if s_.get("weight") else C["muted"],
                         font=("Segoe UI", 10, "bold"), anchor="w", wraplength=wrap-110, justify="left").pack(side="left", fill="x", expand=True)
                bot = tk.Frame(sc, bg=P1)
                bot.pack(fill="x")
                res = f"{s_['n']} listing{'s' if s_['n'] != 1 else ''} found"
                if v.get("bad") and not v.get("unverifiable"):
                    res += f" · {v['bad']} dropped: lacked a mod"
                tk.Label(bot, text=res, bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w").pack(side="left")
                right = ""
                if s_.get("est") is not None and s_["n"]:
                    right = fmt_div(s_["est"]) + (f" · weight {s_['weight']:g}" if s_.get("weight") else " · not used")
                tk.Label(bot, text=right, bg=P1, fg=C["good"] if s_.get("weight") else C["muted"], font=(MONO, 9, "bold")).pack(side="right")

    def value_boxes(self, rec, m, row, imp):
        """Min / Max boxes for one mod (1.35). They show what the search uses; typing changes it for this item only.
        Each keystroke is kept (so clicking elsewhere loses nothing); Enter prices the item again."""
        P1 = C["panel"]
        auto = None
        saved_uval = m.pop("uval", None)
        try:
            auto = vfilter(m) or {}                       # what the search would use without your values
        finally:
            if saved_uval is not None:
                m["uval"] = saved_uval
        cur = m.get("uval") if m.get("uval") is not None else auto
        vb = tk.Frame(row, bg=P1)
        vb.pack(fill="x", pady=(4, 0))
        tk.Label(vb, text=f"your roll {m['value']:g}", bg=P1,
                 fg=C["muted"], font=("Segoe UI", 9)).pack(side="left", padx=(0, 8))
        boxes = {}
        for key in ("min", "max"):
            tk.Label(vb, text=key.title(), bg=P1, fg=C["muted"], font=("Segoe UI", 9)).pack(side="left", padx=(0, 4))
            v = tk.StringVar(value="" if cur.get(key) is None else f"{cur[key]:g}")
            e = fieldmark.nolinks(
                tk.Entry(vb, textvariable=v, width=6, bg=C["odd"], fg=C["text"], insertbackground=C["text"],
                         relief="flat", highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["accent"],
                         font=("Segoe UI", 10), disabledbackground=C["panel2"]))
            e.pack(side="left", padx=(0, 8))
            if imp == "ignore":
                e.config(state="disabled")                # not searched at all, so its value can't matter
            boxes[key] = (v, e)
        edited = tk.Label(vb, text="", bg=P1, fg=C["accent"], font=("Segoe UI", 9, "bold"), cursor="hand2")
        edited.pack(side="left")

        def mark_edited():
            edited.config(text="yours · reset" if m.get("uval") is not None else "")

        def keep(_e=None):
            vals, bad = {}, False
            for key, (v, e) in boxes.items():
                t = v.get().strip().replace(",", ".")
                if not t:
                    vals[key] = None
                    e.config(highlightbackground=C["line"])
                    continue
                try:
                    vals[key] = float(t)
                    e.config(highlightbackground=C["line"])
                except ValueError:
                    bad = True
                    e.config(highlightbackground=C["red"])
            if bad:
                return
            if vals.get("min") is not None and vals.get("max") is not None and vals["min"] > vals["max"]:
                boxes["max"][1].config(highlightbackground=C["red"])
                return
            norm_auto = {k: auto.get(k) for k in ("min", "max")}
            m["uval"] = None if vals == {k: (None if v is None else float(v)) for k, v in norm_auto.items()} else vals
            if m["uval"] is None:
                m.pop("uval", None)
            self.dirty = True
            mark_edited()

        def reset(_e=None):
            m.pop("uval", None)
            self.dirty = True
            self.card_changed(rec)

        for key, (v, e) in boxes.items():
            e.bind("<KeyRelease>", keep)
            e.bind("<Return>", lambda _e: (keep(), self.search_press([rec["id"]]), "break")[-1])
        edited.bind("<Button-1>", reset)
        mark_edited()

    # ---------------- mod book page
    def refresh_memory(self, force=False):
        """The 'Mod book' page: everything learned from the listings the app has fetched. Asking prices only - never sale
        prices, and mostly the cheap end."""
        if not hasattr(self, "mem_view") or (not force and not self.page_open("Mod Book")):
            return
        cat = self.rules_cat()                         # 2.99.0: the learned rows of the tab showing
        ns = self.rt.get(cat)
        if ns is None or not hasattr(ns, "mem_frame"):
            return
        self.mem_frame, self.mem_info, self.mem_empty = ns.mem_frame, ns.mem_info, ns.mem_empty
        for w in self.mem_frame.winfo_children():
            w.destroy()
        view = self.mem_view.get()
        q = self.mem_filter.get().lower().strip()

        def nice(sid):
            t = SIDTEXT.get(sid, sid)
            return re.sub(r"\s+(found )?in map$", "", t)
        if view == "Mod priority":
            cols = [("base", "Base", 140, "w"), ("mod", "Mod", 420, "w"), ("n", "Listings", 70, "e"),
                    ("med", "Median ask", 100, "e"), ("lift", "Worth vs others", 135, "e"), ("data", "Data says", 110, "w"),
                    ("mine", "Your mark", 90, "w"), ("check", "Check", 330, "w")]
            data = [r for r in self.priority_rows() if (not q or q in (r[0] + " " + nice(r[1])).lower())
                    and self.mb_base_ok(r[0], cat)]
            note = "Which mods the data says are valuable, next to your own marks. Rows that need a look come first."
        elif view == "Single mods":
            cols = [("base", "Base", 140, "w"), ("mod", "Mod", 480, "w"), ("n", "Listings seen", 90, "e"),
                    ("lo", "Cheapest ask", 110, "e"), ("med", "Median ask", 110, "e"), ("hi", "Highest ask", 110, "e"),
                    ("age", "Last seen", 90, "e")]
            data = [r for r in MARKET.mod_summary() if (not q or q in (r[0] + " " + nice(r[1])).lower())
                    and self.mb_base_ok(r[0], cat)]
            note = "Every mod seen on a fetched listing, and what those listings asked."
        elif view == "Mod combinations":
            cols = [("base", "Base", 140, "w"), ("mods", "Mods searched together", 560, "w"),
                    ("seen", "Searches", 70, "e"), ("best", "Highest cheapest-listing", 150, "e"),
                    ("last", "Latest cheapest", 110, "e"), ("est", "Latest estimate", 110, "e"), ("age", "Last seen", 90, "e")]
            data = [r for r in MARKET.combos() if (not q or q in (r[0] + " " + " ".join(nice(f[0]) for f in r[1])).lower())
                    and self.mb_base_ok(r[0], cat)]
            note = "Every set of mods that was searched together, and the price it came out at."
        else:
            cols = [("star", "★", 46, "center"), ("base", "Base", 140, "w"), ("text", "Mod", 420, "w"),
                    ("floor", "Cheapest with this mod", 160, "e"), ("total", "Listings", 80, "e"), ("age", "Checked", 100, "e")]
            data = sorted((e for e in MODBOOK.values() if (not q or q in (e.get("base", "") + " " + e.get("text", "")).lower())
                           and self.mb_base_ok(e.get("base", ""), cat)),
                          key=lambda e: (e.get("floor") is None, -(e.get("floor") or 0)))
            note = ("The old Mod Book, kept as it was and no longer updated. Mods it found valuable carry on as learned "
                    "'High' in Mod priority. This league's own data overrules them.")
        tv = ttk.Treeview(self.mem_frame, columns=[c[0] for c in cols], show="headings")
        for cid, title, w, anchor in cols:
            tv.heading(cid, text=title)
            tv.column(cid, width=w, anchor=anchor, stretch=(cid in ("mods", "mod", "text")))
        # Price cells mix units, "2 div" beside "50 exalted", so they don't sort until a kind reads them
        kinds = {"base": "word", "mod": "word", "mods": "word", "text": "word", "data": "word", "mine": "word",
                 "check": "word", "n": "number", "seen": "number", "total": "number", "lift": "number"}
        kinds = {k: v for k, v in kinds.items() if k in tv["columns"]}
        col, desc = getattr(self, "_mem_sort", None) or (None, None)      # the order you picked, kept on a redraw
        sortable(tv, kinds, first=col if col in kinds else None, desc=desc,
                 on_sort=lambda c, d: setattr(self, "_mem_sort", (c, d)))
        tv.tag_configure("warn", foreground=C["orange"])
        tv.tag_configure("great", foreground=C["good"])
        self.list_register("modbook", tv)
        sb = ttk.Scrollbar(self.mem_frame, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(fill="both", expand=True)
        tv.tag_configure("odd", background=C["odd"])
        for i, row in enumerate(data):
            tag = ("odd",) if i % 2 else ()
            if view == "Mod priority":
                base, sid, n, med, lift, says, mine, check, kind = row
                tv.insert("", "end", values=(base, nice(sid), n, fmt_div(med), "" if lift is None else f"{lift:.1f}x",
                                             says, mine, check), tags=(kind,) if kind else tag)
            elif view == "Mod combinations":
                base, filt, seen, best, (ts, n, fl, es) = row
                mods = "  +  ".join(nice(sid) + (f" ≥{t:g}" if op == "min" else f" ≤{t:g}" if op == "max" else "")
                                    for sid, op, t in filt)
                tv.insert("", "end", values=(base, mods, seen, fmt_div(best), fmt_div(fl), fmt_div(es), ago(ts)), tags=tag)
            elif view == "Single mods":
                base, sid, n, lo, med, hi, last = row
                tv.insert("", "end", values=(base, nice(sid), n, fmt_div(lo), fmt_div(med), fmt_div(hi), ago(last)), tags=tag)
            else:
                e = row
                good = e.get("floor") is not None and e["floor"] >= SETTINGS["good_div"]
                age = (time.time() - e.get("ts", 0)) / 86400
                tv.insert("", "end", values=("★" if good else "", e.get("base", ""), e.get("text", ""),
                                             fmt_div(e["floor"]) if e.get("floor") is not None else (e.get("raw") or "no listings"),
                                             e.get("total", ""), "long ago" if not e.get("ts") else "today" if age < 1 else f"{int(age)}d ago"),
                          tags=("great",) if good else tag)
        self.mem_tv = tv
        self.mem_info.config(text=note + "  Asking prices only, mostly the cheap end.\n" + MARKET.accuracy_text(), wraplength=1100)
        if data:
            self.mem_empty.place_forget()
        else:
            self.mem_empty.config(text=self.mem_empty_reason() if not q else "Nothing matches that filter.")
            self.mem_empty.place(relx=0.5, rely=0.4, anchor="center")

    def mem_empty_reason(self):
        """Say plainly WHY the Mod book has nothing to show."""
        if not MARKET.db:
            return ("The memory database could not be opened, so nothing can be learned.\n"
                    f"{MARKET.db_error or 'Reason unknown.'}\nThe file is market.db in {DATA_DIR}.")
        n_obs, n_list = MARKET.counts()
        if n_obs == 0:
            return ("Nothing has been recorded yet for this league.\nThe page fills in after items finish pricing with real trade-site "
                    "searches. Items that only say NO MATCH or fail with an error record nothing.")
        if n_list == 0:
            return (f"{n_obs} searches are recorded, but no listing details were stored.\n"
                    f"Last recording problem: {MARKET.last_error or 'none seen - the listings may have had unknown currencies or no matching mod text.'}"
                    "\n\n" + MARKET.rec_summary() + self._mem_examples())
        view = self.mem_view.get()
        why = "\n\n" + MARKET.rec_summary() + self._mem_examples()
        if view == "Mod priority":
            return (f"{n_list} listings stored, too few for any mod yet.\n"
                    "Try the Single mods view." + why)
        return f"{n_obs} searches and {n_list} listings are stored, but none of them carry mods the app could read." + why

    @staticmethod
    def _mem_examples():
        """A few of the listing lines that couldn't be read, so you can see what went wrong right here."""
        lines = (MARKET.rec_stats.get("line_samples") or [])[:3]
        out = ""
        if lines:
            out = "\n\nLines it couldn't read, for example:\n" + "\n".join("  " + l for l in lines)
        return out + "\nThe full details are in market_log.txt in the data folder."

    def priority_rows(self):
        """Mod priority view: your mark next to what the data says, with a plain Check column."""
        rows = []
        for (base, sid), st in MARKET.cached_stats().items():
            k = SIDTEXT.get(sid)
            if not k:
                continue
            mine = RULES.get(k) if RULES.get(k) in IMPACTS else default_impact(k)       # your mark, never the learned one
            if st["tier"] == "high":
                says = "High"
            elif not st["decided"]:
                says = "Not enough data"
            else:
                says = "Normal"
            if mine == "ignore" and says == "High":
                check, kind = "⚠ ignored by your rule or the built-in default, but the data says it's valuable", "warn"
            elif mine == "high" and says == "Normal":
                check, kind = "your S/A isn't backed by the data yet", "warn"
            elif mine == "high" and says == "High":
                check, kind = "agree", "great"
            elif mine != "high" and says == "High":
                check, kind = "learned: treated as High automatically", "great"
            else:
                check, kind = "", ""
            rows.append((base, sid, st["n"], st["med"], st["lift"], says, self.mb_rating([k]), check, kind))   # (2.114.0: the rating)
        rows.sort(key=lambda r: (r[8] == "", -(r[4] or 0)))
        return rows[:1000]

    def save_widths(self):
        try:
            SETTINGS["col_widths"] = {c[0]: int(self.tree.column(c[0], "width")) for c in self.COLS
                                      if c[0] != "name" and int(self.tree.column(c[0], "width")) >= self.col_floor(c[0], c[2])}
            pw = int(self.outer.winfo_width())
            if pw >= 250:              # 2.0 beta 22: a closed / minimized window reports 1 - that hid the item panel
                SETTINGS["panel_w"] = pw
        except Exception:
            buglog.caught()

    # ---------------- 2.23.1: the window opens where you left it
    @staticmethod
    def desktop_rect():
        """(left, top, width, height) of all monitors together (Windows), else the main screen; None if unknown."""
        if sys.platform == "win32":
            try:
                import ctypes
                g = ctypes.windll.user32.GetSystemMetrics
                return g(76), g(77), g(78), g(79)        # SM_X/YVIRTUALSCREEN, SM_CX/CYVIRTUALSCREEN
            except Exception:
                return None
        return None

    FIRST_SIZE = (1280, 800)

    def first_point(self):
        """The point whose monitor the first window opens on (owner, r112): the game's monitor when the game is
        running, else the main monitor."""
        try:
            from .alerts_page import game_rect
            g = game_rect()
            if g:
                return g[0] + g[2] // 2, g[1] + g[3] // 2
        except Exception:
            buglog.caught()
        return None

    def first_geometry(self, size=None):
        """3.4.1 owner: the Full window's first place, with nothing saved - the middle of the game's monitor (else
        the main one), kept inside it. size: the window's real outer size, once it shows (first_center)."""
        from . import gamemon
        w0, h0 = size or self.FIRST_SIZE
        try:
            self.root.update_idletasks()
            l, t, r, b = gamemon.monitor(self.root)          # 3.4.1 owner (monitors): the one shared answer
            w, h = min(w0, r - l), min(h0, b - t)
            x, y = gamemon.center(self.root, w, h)
            self._first_placed = True
            return f"{w}x{h}+{x}+{y}"
        except Exception:
            buglog.caught()
            return "{}x{}".format(w0, h0)

    def start_place(self):
        """r123 owner, from window_place_log.txt in r122: the window opened at Windows' own spot, 312,312, not where
        it was placed, and was centered later with the Drawer's size. The Full window is put in its start place
        once more as the start-up screen closes, while it is still see-through, so the first place it shows is
        the right one. On Windows the place is set by SetWindowPos on the outer frame, which a window Tk mapped
        before it was placed still obeys. -> None; the log line says what Windows gave."""
        geo = getattr(self, "_start_geo", None)
        if not geo or getattr(self, "drawer_eff", lambda: "full")() != "full" or self.root.state() != "normal":
            return
        from . import gamemon
        try:
            self.root.update_idletasks()
            if getattr(self, "_first_placed", False):           # a first start: the middle, at its real size
                ow, oh = self._outer_size()
                x, y = gamemon.center(self.root, ow, oh)
                w, h = self.root.winfo_width(), self.root.winfo_height()
                what = "app window, first start, shown"
            else:
                m = re.match(r"^(\d+)x(\d+)\+(-?\d+)\+(-?\d+)$", geo)
                if not m:
                    return
                w, h, x, y = (int(v) for v in m.groups())
                what = "app window, last place, shown"
            self._first_centered = True                      # first_center never runs later with another size
            self.root.geometry(f"+{x}+{y}")
            self._move_outer(x, y)
            gamemon.log_place(what, self.root, (x, y, w, h))
        except Exception:
            buglog.caught()

    def _outer_size(self):
        """The window's size with its frame and title bar on Windows, else its inside."""
        w, h = self.root.winfo_width(), self.root.winfo_height()
        if sys.platform != "win32":
            return w, h
        try:
            import ctypes
            from ctypes import wintypes
            r = wintypes.RECT()
            if ctypes.windll.user32.GetWindowRect(self._hwnd(), ctypes.byref(r)):
                return max(w, r.right - r.left), max(h, r.bottom - r.top)
        except Exception:
            buglog.caught()
        return w, h

    def _move_outer(self, x, y):
        frame_move(self.root, x, y)

    def first_center(self, _e=None):
        """Once, when a first-placed window really shows: centered again with its real size (Windows can move a
        new window as it maps it, and the title bar adds to its size)."""
        if not getattr(self, "_first_placed", False) or getattr(self, "_first_centered", False):
            return
        if getattr(self, "drawer_eff", lambda: "full")() != "full":   # r123: the log showed the Drawer's size
            return
        self._first_centered = True
        try:
            from . import gamemon
            self.root.update_idletasks()
            w, h = self.root.winfo_width(), self.root.winfo_height()
            if w > 200 and h > 200:
                x, y = gamemon.center(self.root, w, h)
                self.root.geometry(f"+{x}+{y}")
                gamemon.log_place("app window, first start", self.root, (x, y, w, h))
                buglog.debug("window place", f"first start: centered at {x},{y} ({w}x{h})")
        except Exception:
            buglog.caught()

    def saved_geometry(self):
        """"WxH+X+Y" from last time - only if its title bar is still on a screen (a monitor may be gone)."""
        g = SETTINGS.get("main_window") or {}
        try:
            w, h, x, y = int(g["w"]), int(g["h"]), int(g["x"]), int(g["y"])
        except (KeyError, TypeError, ValueError):
            return None
        w, h = max(1000, w), max(560, h)
        d = self.desktop_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        dx, dy, dw, dh = d
        on = on_a_monitor(x + min(w // 2, 200), y + 10)          # 2.123.6: the title bar on one of the monitors
        if on is None:                                           # (not Windows: the whole desktop's box)
            on = not (x + w - 120 < dx or x + 120 > dx + dw or y < dy - 10 or y + 40 > dy + dh)
        if not on:
            return f"{min(w, dw)}x{min(h, dh)}"            # off every screen now: keep the size, let Windows place it
        try:                                                     # A79: never bigger than the monitor it opens on
            from .style import monitor_rect
            x, y, right, bottom = one_monitor((x, y, x + w, y + h),
                                              monitor_rect(self.root, x + min(w // 2, 200), y + 10))
            w, h = right - x, bottom - y
        except Exception:
            buglog.caught()
        try:                                                     # 3.4.1 owner (monitors): the game is on another
            from . import gamemon                                # monitor - the same spot on the game's
            from .style import monitor_rect
            g = gamemon.game_rect()
            if g:
                own = monitor_rect(self.root, x + w // 2, y + h // 2)
                gl, gt, gr, gb = gamemon.monitor(self.root, game=g)
                if tuple(own) != (gl, gt, gr, gb):
                    w, h = min(w, gr - gl), min(h, gb - gt)
                    x = gl + max(0, min(x - own[0], gr - gl - w))
                    y = gt + max(0, min(y - own[1], gb - gt - h))
                    self._moved_to_game = True                   # (Windows' own record would put it back)
                    buglog.debug("window place", f"moved to the game's monitor: {x},{y}")
            gamemon.log_place("app window, last place" + (" moved to the game's monitor"
                                                          if getattr(self, "_moved_to_game", False) else ""),
                              self.root, (x, y, w, h))
        except Exception:
            buglog.caught()
        return f"{w}x{h}+{x}+{y}"

    def save_window_place(self):
        """2.124.1 (feedback: after an update it opened on the wrong monitor, after a plain restart the right one):
        the window's place written to settings.json NOW - before the new version is started, which read the file
        before this one had saved it on closing."""
        try:
            self._note_window(None)
            save_json("settings.json", SETTINGS)
        except Exception:
            buglog.caught()

    def _note_window(self, e):
        """Remember the window's place and size as it moves (the normal size, not maximized)."""
        if (e is not None and e.widget is not self.root) or not getattr(self, "_win_restored", False):
            return                    # 2.26.2: not while it opens - the first "normal" event wiped "maximized"
        if not self.drawer_full_geom():
            return                    # drawer build: main_window is the Full window's place only, never the Drawer's
        try:
            st = self.root.state()
        except tk.TclError:
            return
        g = SETTINGS.setdefault("main_window", {})
        if st == "normal":
            if self.root.winfo_width() > 200:
                g.update(w=self.root.winfo_width(), h=self.root.winfo_height(), x=self.root.winfo_x(),
                         y=self.root.winfo_y())
            g["zoomed"] = False
        elif st == "zoomed":
            g["zoomed"] = True
        else:
            return
        wp = get_placement(self._hwnd()) if sys.platform == "win32" else None
        if wp:                                  # 2.123.6: Windows' own record of its normal place (which monitor)
            g["wp"] = wp
        job = getattr(self, "_win_save_job", None)            # written a moment after it stops moving (a crash
        if job:                                               # keeps it too)
            self.root.after_cancel(job)
        self._win_save_job = self.root.after(3000, lambda: save_json("settings.json", SETTINGS))

    def restore_zoom(self, tries=0):
        """Maximized last time -> maximized again. 2.25.4: only once the window is really on screen (asking before
        that did nothing on Windows, so it opened at the plain size), and checked: if Tk didn't, Windows is asked.
        2.123.6 (feedback: the window was not remembered on other monitors after an update): on Windows the
        window is put back with Windows' own placement record (its monitor, normal place and maximized), which
        Windows itself keeps on a screen."""
        if self.drawer_eff() != "full":
            return                    # drawer build: only the Full window goes back to its own place (drawer_page)
        g = SETTINGS.get("main_window") or {}
        if sys.platform == "win32" and g.get("wp") and not getattr(self, "_wp_done", False) and \
                not getattr(self, "_moved_to_game", False):
            try:
                if not self.root.winfo_viewable() and tries < 60:
                    self.root.after(250, lambda: self.restore_zoom(tries + 1))
                    return
                self._wp_done = True
                set_placement(self._hwnd(), g["wp"], bool(g.get("zoomed")))
                buglog.debug("window place", f"put back: {g['wp']}, maximized {bool(g.get('zoomed'))}")
            except Exception:
                buglog.caught()
        if not g.get("zoomed"):
            self._win_restored = True                                # from now on, moves and sizes are kept
            return
        try:
            if not self.root.winfo_viewable() or SPLASH[0] is not None:
                if tries < 60:                                       # up to ~15 s (the start-up screen)
                    self.root.after(250, lambda: self.restore_zoom(tries + 1))
                    return
            if self.root.state() != "zoomed":
                self.root.state("zoomed")
            self.root.update_idletasks()
            if self.root.state() != "zoomed" and sys.platform == "win32":
                import ctypes
                ctypes.windll.user32.ShowWindow(self._hwnd(), 3)     # SW_MAXIMIZE
        except Exception:
            buglog.caught()
        self.root.after(500, lambda: setattr(self, "_win_restored", True))

    def last_settings_save(self):
        """The settings once more as the process ends; a Settings backup being restored wins, as in on_close."""
        kept = getattr(self, "restore_settings", None)
        return save_json("settings.json", kept if kept is not None else SETTINGS)

    def on_close(self):
        self.save_widths()
        self.save_session()
        try:                                         # 2.31.0: send this hour's mod prices before going
            from . import communitymods as CM
            if CM.sharing():
                t = threading.Thread(target=lambda: CM.push(MARKET, dict(RULES)), daemon=True, name="board batch")
                t.start()
                t.join(4)
                self.board_batch = t                 # main() waits for it once more before the process ends
        except Exception:
            buglog.caught()
        try:                                         # 2.127.0: a running session is saved as it is - the next start
            s = getattr(self, "tk_session", None)    # goes on with it (tracker.save_live; 2.0 beta 9 ended it here)
            if s is not None and s.ended is None:
                from . import tracker as TR
                TR.save_live(s)
            self.merged_destroy()                    # (keeps where the overlay was)
        except Exception:
            buglog.caught()
        self.stop_utilities()                        # saves the notes
        save_json("settings.json", SETTINGS)
        kept = getattr(self, "restore_settings", None)  # i0502/i0516: a Settings backup restore wins over this save
        if kept is not None:
            save_json("settings.json", kept)
        save_modbook()
        WEALTH.save()
        LIMITER._save(True)
        self.tray.hide_icon()
        buglog.record("debug", "app closed normally")
        self._closing = True                         # (poll_events: the window is going - nothing more is drawn)
        self.root.destroy()


SPLASH = [None]          # the start-up screen while the app is built (2.0.0)
CRASHED = [False]        # 2.114.3: the app closed by itself last time (crash_report.txt was written)


def look_settings():
    """The theme's id from settings. 2.60.0: theme packs - everyone starts on Emberforge once (the user's pick).
    (2.119.0: accent and text size are gone.)"""
    from . import themes as _th
    if not SETTINGS.get("theme_packs"):
        SETTINGS["theme_packs"] = 1
        SETTINGS["theme"] = _th.DEFAULT
        save_json("settings.json", SETTINGS)
    return _th.pick_id(SETTINGS.get("theme"))


def _hide_until_ready(root):
    """The main window is see-through (alpha 0) while the start-up screen shows: it is built and laid out as usual, so
    nothing changes about where or how it opens, but you only see it once it's ready. A safety net shows it after 15 s."""
    try:
        root.attributes("-alpha", 0.0)
        HIDDEN[0] = True
        root.after(15000, lambda: _show_ready(root))
    except Exception:
        buglog.caught()


def _show_ready(root):
    if not HIDDEN[0]:
        return
    HIDDEN[0] = False
    try:
        fn = getattr(root, "_on_ready", None)
        if fn is not None:
            fn()
    except Exception:
        buglog.caught()
    try:
        root.attributes("-alpha", 1.0)
        from .core import speed
        speed.mark("shown")
    except Exception:
        buglog.caught()


HIDDEN = [False]


def _splash_step(text=None, i=None):
    s = SPLASH[0]
    if s is not None:
        try:
            s.step(text, i)
        except Exception:
            buglog.caught()


def main():
    if FROZEN and sys.platform == "win32":                # 2.29.1: remove what an update left behind
        threading.Thread(target=cleanup_update, args=(APP_DIR,), daemon=True).start()
        from .updates import note_installed_version        # 3.0.6: an installed copy's version in Settings › Apps
        threading.Thread(target=note_installed_version, args=(APP_VERSION,), daemon=True).start()
    try:
        from .fonts import load as _load_fonts           # 2.110.0: the overlay styles' bundled fonts (this app only)
        _load_fonts()
    except Exception:
        buglog.caught()
    try:                                         # drawer-look: every window scaled by Windows the same way, all
        from .drawer import pin_ui_dpi           # run (a screen read's mss call can't switch this thread)
        pin_ui_dpi()
    except Exception:
        buglog.caught()
    root = tk.Tk(className="StashOfExile2")      # 2.10.0: window managers (Hyprland) see class "Stashofexile2"
    try:                                         # 3.4.1 owner (monitors): every game / monitor read in this window's
        from . import gamemon as _gm             # pixels, from any thread; the real layout in monitors.txt
        root.update_idletasks()
        _gm.set_ui_window(root)
        from .config import P as _Pm
        root.after(4000, lambda: (_gm.set_ui_window(root), _gm.write_layout(_Pm("monitors.txt"), root)))
    except Exception:
        buglog.caught()
    try:                                         # 3.3.0 owner: a fresh install showed Tk's feather while the start-up
        root._soe_icon = tk.PhotoImage(data="".join(ICON_B64.split()))     # screen ran: our icon before any window
        root.iconphoto(True, root._soe_icon)
    except Exception:
        buglog.caught()
    try:                                         # 2.115.0: every problem in one log (buglog), uncaught ones too
        from .buglog import install as _bug_install
        _bug_install(root, APP_VERSION)
    except Exception:
        buglog.caught()
    try:                                         # 2.112.1: not responding? where it was stuck goes to hang_report.txt
        from .hangwatch import start as _hang_start
        from .config import P as _P
        _hang_start(root, _P("hang_report.txt"), APP_VERSION)
        from .hangwatch import crash_start as _crash_start   # 2.114.3: closed by itself last time? crash_report.txt
        if _crash_start(os.path.dirname(_P("hang_report.txt")), APP_VERSION):
            CRASHED[0] = True
        buglog.record("debug", "app started")        # 3.3.1: with "app closed normally", a silent exit is a gap
        from .config import SETTINGS_NEW
        if SETTINGS_NEW:                             # 3.3.2: a first start on this PC, once
            buglog.record("debug", "first start", "settings.json was new")
    except Exception:
        buglog.caught()
    try:                               # the start-up screen (2.119.0: always - its switch is gone)
        from .splash import Splash
        from .style import apply_look
        apply_look(look_settings(), root)
        SPLASH[0] = Splash(root, ICON_B64, pretty_version(), SETTINGS.get("league") or "")
    except Exception:
        SPLASH[0] = None
    if SPLASH[0] is not None:          # 3.0.6 (loaded behind the start-up): the window is built unseen while
        _hide_until_ready(root)        # the start-up screen shows, then comes up whole when it closes
    app = App(root)
    from .core import speed
    speed.mark("built")
    if SPLASH[0] is None:
        root.after_idle(speed.mark, "shown")
    if CRASHED[0]:                     # 2.115.0: Report it - the form, filled in, with the crash in the app's log
        root.after(6000, lambda: app.app_toast(
            "Where it broke is in the app's log. Report it opens a bug report with the log added, for you to check and send.", "The app closed by itself",
            actions=[("Report it", lambda: app.bug_report_open(
                "The app closed by itself", "It closed by itself while I was ... (what were you doing?)")),
                     ("Not now", lambda: None)], kind="warning"))
    root.mainloop()
    # owner, 14 Dec 2026: the window is closed - the process ends too, even if the tray icon's thread is still running
    from .core import exitwait
    exitwait.finish(saves=(app.last_settings_save,
                           lambda: buglog.record("debug", "app ended")),
                    must=(getattr(app, "board_batch", None),),
                    note=lambda names: buglog.record("debug", "threads still running at close", ", ".join(names)))
