"""A removed feature leaves nothing behind (2.126.0, UX rule: "Removing a feature: run tools/check_removed.py; clean
code, docs, tests, settings").

REMOVED below lists every feature taken out of the app: the words a person read for it and the names the code used
(functions, variables, setting keys). The check looks for them in:
  * the app's text - strings in soe2/ and stashofexile2.py (not comments or docstrings, which keep the history)
  * the app's code - names and setting keys (a line that only clears an old key - .pop( / del - is fine)
  * the docs - README.md, TOS.md and the folders' README.md files (ROADMAP.md is the history and is left alone)
  * the tests, with --tests DIR (the tests in DIR/runall.sh): a test may check a feature is gone ("not hasattr",
    "not in", "gone"), not use it; a line that needs an old name (a migration's test data) says "removed" in a comment
Left alone: migrations.py (it clears the old settings) and whatsnew.py (the release notes are the history).

Removing a feature: add a line to REMOVED (version, what it was, its words, its names), then run this.
A line marked pending=True is a known leftover still to clear: it is listed as a warning and doesn't fail the run.
Run: python tools/check_removed.py [--tests DIR]   (exit 1 lists each place)."""
import glob
import io
import os
import re
import sys
import tokenize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"migrations.py", "whatsnew.py", "names.py"}      # (names.py lists old names on purpose)
DOCS = ("README.md", "TOS.md", "linux/README.md", "themes/README.md", "strats/README.md")

# (version, what it was, words a person read, names in the code / settings keys[, pending])
REMOVED = [
    ("3.4.12", "the price check card's Label drawing: the old Full layout with its Socketed, Miscellaneous and Listed "
               "rows and its Filters changed line, unreachable since card C, and card C's Label card, now drawn on "
               "one canvas",
     ("Filters changed - press Search again.", "A jewel socket - the game's copy doesn't say which jewel is in it.",
      "What the item's sockets hold; tick one to search for it."),
     ("_pcpop_mods_searched", "_pcpop_listing", "_pcpop_mod_rows", "_pcpop_misc", "_pcpop_socketed",
      "_pcpop_listed", "_pcpop_swap", "_pcpop_notice", "_pcpop_only", "_pcpop_compact_mods", "_pcpop_fill_compact",
      "_pcpop_drag_add", "_pcpop_wrap", "_pcpop_wrap_now", "pp_wraps", "pp_wraps_row", "pp_wraps_mod", "pp_inner",
      "pp_notice", "ROW_RESERVE", "_redraw_tail", "_draw_listings", "_flip_in_place", "_game_body")),
    ("3.4.12", "Map Profit's old check window line and the back card's stash step, owner 21 Dec: the next map counts "
               "only what went up since the last read",
     ("Counted from your Top Up supplies", "then stash all but map supplies"), ("OLD_FROM_READ_LINE",)),
    ("3.4.12", "Link Catcher's safety marks and link check, owner 21 Dec: players decide on links for themselves",
     ("Known site", "Unknown site", "Risky:", "Blocked: unsafe site", "Checking link", "Couldn't check link",
      "with a safety mark", "marked safe or risky", "after a safety check"),
     ("mark_line", "mark_color", "mark_of", "col_mark", "SHORTENERS")),
    ("3.4.12", "Link Catcher's alert card over the game, r212 owner: a box on the Overlay lists the links and a click "
               "on a row opens one",
     ("Link in chat:", "links in chat"), ("card_one", "card_many", "card_newest", "_lc_card", "_card_shows",
                                          "_card_gone", "CARD_MARKS")),
    ("3.4.12", "the price check card's Layout choice in its cog menu: Card, Compact and Full - card C is the only "
               "layout, owner A106",
     (), ("pc_card_layout", "LAYOUT_NAMES", "_pcpop_layout_pick")),
    ("3.4.6", "the Rank this map card's first-card Opt out button: every card offers Never ask again",
     ("Opt out",), ("rank_card_seen",)),
    ("3.4.6", "ten themes, for low contrast: a saved one moves to the default theme",
     ("Rosé Pine", "Rosé Pine Dawn", "Solarized Dark", "Solarized Light", "Catppuccin Latte", "Scavenger"),
     ("rosepine", "rosepine_dawn", "solarized_light", "catppuccin_latte")),
    ("3.4.4", "the Stockpile's Or any name box: Item takes typing and lists only items the app can price",
     ("Or any name", "Type in the box below to narrow this list"), ("gp_s_name",)),
    ("3.4.3", "F2 as Bulk Pricing's stop key, and its place on the key bar (the Stop button stays, no other key "
              "changes)",
     ("searches (F2)", "Pause searches (F2)"), ("hk_pause",)),
    ("3.4.2", "Regex's test line: Ctrl+V a copied item under Your search to see if the search lights it up, and "
              "its Select its mods button (owner, 6 Dec: it didn't work for players; removed, not rebuilt)",
     ("would light it up", "Select its mods"), ("rx_paste_test", "rx_test_out", "rx_tick_item", "rx_pick_btn",
                                                "rx_test_text")),
    ("3.4.1", "the automatic search ladders: gear.ladder (all mods, then all but one, all but two) and waystone.plan "
              "(your values, 90%, 75%, the starred only) - owner, compliance: one press, one search",
     (), ("gear.ladder", "waystone.plan", "G.ladder(")),
    ("3.4.1", "the Expedition helper's gem prices: a trade search for each skill or support gem a Read Key press "
              "found (owner, compliance: one press, one search); gems show No price - check manually",
     ("Fetching price…",), ("_remnant_gem_fetch", "_gem_turn", "_gem_skip", "_gem_cache", "GEM_BUDGET", "GEM_FRESH",
                            "remnant_reprice", "rm_gem_wait")),
    ("3.4.1", "Settings › Advanced › Problems › Measure resizing (owner: it was a local test tool; resizetest.py)",
     ("Measure resizing",), ("measure_resizing", "resizetest")),
    ("3.4.1", "Bulk Pricing's Re-price all, the league note's and the Rating changed note's Re-price buttons, and "
              "Re-price on several picked rows (owner: every trade search is one press for one item)",
     ("Re-price all", "Searches every item in this list again"), ("reprice_all", "reprice_all_btn")),
    ("3.4.1", "Favorites' Search every favorite in it (owner: one press, one item)",
     ("Search every favorite in it",), ("fav_search_group",)),
    ("3.4.1", "Farming Strategies' Check cost: the trade-site searches for a strat's items (stratcost.py, "
              "strat_costs.json). A strat's cost is its author's price for each item; each item keeps Regex and "
              "Trade site (owner, compliance)",
     ("Check cost", "Cost not checked yet", "checking the trade site"),
     ("mm_cost_check", "mm_new_cost_check", "strat_cost_start", "StratCostJobs", "ev_strat_cost", "mm_costs",
      "_mm_cost_busy", "cost_sid", "cost_items")),
    ("3.4.1", "Map Boss's own key, Ctrl+Shift+F (owner, decision d15: Map Boss is on the Read Key like every other "
              "helper - one press, one picture, every helper checks it); the migration mapboss_key_gone_341 clears "
              "the saved key",
     ("Press its key, Ctrl+Shift+F by default",), ("mapboss_key", "ev_mapboss_key")),
    ("3.4.0", "Setup's own Data sharing rows and line (r98 owner: Setup's last page shows Settings › Privacy & "
              "community › Data sharing's rows, lines and section line, from community_page.share_rows). Its first "
              "sentence is back in the one shared line, SHARE_SUB_SETTINGS: every box starts off",
     (), ("SHARE_SUB", "SHARE_CHOICES")),
    ("3.4.0", "the old community name tip (r97 owner: privacy.NAME_RULE is the one line every name box shows)",
     ("Tip: choose a name", "harder for others with bad intentions"), ()),
    ("3.4.0", "the When you click X dropdown on Settings › General › Window (owner: an ON | OFF switch, Close to "
              "system tray; x_action keeps its values - ON is tray, OFF is close)",
     ("When you click X", "Keep running in the tray"), ("X_ACTIONS",)),
    ("3.4.0", "the two tray switches on Settings › General › Window, Put away to the system tray (a minimize went to "
              "the tray, from the next start) and X closes the app (owner: one setting, When you click X - Close "
              "the app | Keep running in the tray, immediately); the migration x_action_340 keeps what X did; a "
              "minimize stays on the taskbar",
     ("Put away to the system tray", "X closes the app", "Off: X puts the app in the tray.",
      "Takes effect the next time the app starts.", "restart to minimize to the tray"),
     ("x_closes", "go_tray")),
    ("3.4.0", "Calendar reminders (owner: they only worked while the app was open): the Dashboard's Remind me and "
              "Reminder set on Upcoming, the Calendar's Add Reminder, Change Reminder, Only with a reminder, the "
              "Reminder column and row, your own events and their Delete and Undo; the migration "
              "calendar_reminders_gone_340 clears what they saved",
     ("Add Reminder", "Change Reminder", "Only with a reminder", "✓ Reminder set", "Reminder set:", "Reminder off:",
      "plus reminders of your own", "No box ticked means no reminder"),
     ("cal_remind_me", "CP_REMIND_ON", "CP_REMIND_OFF", "remind_set_words", "DEFAULT_LEADS", "cal_fire", "cal_add",
      "cal_change_reminder", "_cal_lead_boxes", "cal_delete", "cal_mine_var", "set_reminders", "remind_line",
      "remind_words", "add_mine", "remove_mine", "restore_mine", "is_mine", "LEADS", "LEAD_WORDS", "away_words")),
    ("3.4.0", "the Vaal Lens switch on Overlay › Helpers › Temple and the crystal and run count in Temple's status "
              "line (owner: Vaal Lens is the Temple helper - the Temple switch is its only switch)",
     (), ("notepad", "temple_pad_set", "temple_pad_on", "al_tpad", "_plain_count")),
    ("3.3.0", "the Labs setting and the modules' labs flag (the Labs switch went in 2.131.0; beta pages have their "
              "switches in Settings › Features)",
     ("Labs",), ('SETTINGS["labs"]',)),
    ("3.3.0", "the Upvote button and the vote column on Price Checks' and Regex's Favorites (owner: dropped, as on "
              "strats; the two screens now share one toolbar)",
     (), ("fav_vote", "rx_fav_vote", "fav_share_bar", "fav_share_btns", "fav_admin_btn")),
    ("Split layout", "the overlay's \"flanks\" style, shown as Split (owner decision: Split is a Layout - Bar, Panel or "
                     "Split - in every style; a saved flanks becomes Layout Split, Style Hairline)",
     ("Flanks",), ("flanks", "_lt_flanks_bar", "_lt_flanks_panel")),
    ("3.0.6", "Wealth / League Plan prices from the trade site's bulk exchange for items poe.ninja doesn't list "
              "(owner: player-set prices skew the data, so only poe.ninja - an item poe.ninja doesn't list is not "
              "found on poe.ninja and left out of the total)",
     ("bulk exchange (", "asking the trade site's exchange", "too few offers on poe.ninja or the trade site's exchange",
      "or the bulk exchange", "else the trade site's exchange"),
     ("bulk_missing", "BULK_TRIED", "wealth_bulk_fill", "_w_bulk_running", "_w_bulk_left", "bulk_prices.json",
      "bulk.price", "bulk.cached", "bulk.missed", "bulk.search", "bulk.text", "bulk.exchange_id", "ids_from_static")),
    ("3.0.6", "the Ritual helper's counter read: Read Key read \"2/4\" and the tribute off the screen (owner: ritual "
              "reminders and reading / identifying rituals can be removed since they can't be automated "
              "- can't be automated under GGG policy), the "
              "Ritual line over the overlay's bar (On screen) and what Client.txt's ritual lines fed it; the Ritual "
              "helper keeps only Favours prices and Filter in the Ritual window",
     ("rituals done", "rituals started", "to read the counter", "Ritual counter", "On the overlay in Ritual maps",
      "Ritual leave check"),
     ("ritual_look_job", "ritual_look_done", "ritual_seen", "ritual_estimate", "ritual_log", "ritual_log_counts",
      "ritual_readout", "ritual_readout_sync", "ritual_readout_changed", "_ritual_part", "ritual_line_label",
      "RitualState", "RITUAL_START", "RITUAL_DISRUPTED", "al_rshow", "rt_map", "rt_log", "rt_base", "hud_rect",
      "hud_prep", "hud_number", "HUD_BOX", "read_counter", "find_icon", "ritual_icon.png", "ritual_glyphs.json",
      "readout")),
    ("3.0.6", "the Ritual leave reminder: the Rituals not done alert card when you left a map with rituals left "
              "(owner: reminders can't be automated - the count came from a screen read)",
     ("Rituals not done", "Remind me when I leave the map with it unfinished (Ritual)"),
     ("alerts_ritual_leave_changed", "alerts_test_ritual", "al_rleave")),
    ("3.0.6", "the Ritual Identifier: hover a Ritual Altar and press the Read Key - its type, loot and danger on an "
              "alert card (owner: can't be automated under GGG policy). Vaal Lens's medallion read stays",
     ("Ritual Identifier", "Ritual type", "Hover a Ritual Altar"),
     ("ritid_on", "ritid_changed", "ritid_seen", "ritid_alert", "rid_told", "rid_win", "RitualIdPage", "al_rid",
      "hover_wanted")),
    ("3.0.6", "Favours prices as its own switch under the Ritual helper (one place: the Ritual helper on is Favours "
              "prices on)",
     (), ("favours_changed", "al_rfav")),
    ("3.0.6", "Top Up's teach key: Ctrl+C (or its own key) over an item in the open inventory learned its picture and "
              "name (owner: pick the items you keep from the Item list in Top Up Reminders; the app knows their pictures)",
     ("Top Up: teach the item under the mouse", "teach it", "Not taught yet", "Item learned", "Item not learned",
      "hover it in your inventory and press"),
     ("topup_key", "topup_key_2131", "topup_wants", "topup_take", "topup_hotkey", "topup_copy_learn", "topup_key_text",
      "topup_key_is_copy", "topup_refine", "_tu_teach_card", "_tu_plain", "_tu_hover", "TEACH_SECS", "TEACH_WARN_SECS",
      "learn_digits", "pending_set", "tu_time", "SUGGEST")),
    ("3.0.6", "Strat Tracker's empty page: Make my first setup (it's ＋ New strat, the same page as Find's)",
     ("Make my first setup",), ()),
    ("3.0.6", "Farming Strategies' pickers to the approved mockup v3: Waystone by hand's Top numbers (now Waystone "
              "modifiers · at least) and its mod picking (a waystone's mods aren't picked by hand), the tablet "
              "picker's one search list (now Prefix 1 / 2, Suffix 1 / 2) and the old Atlas masters tab row",
     ("TOP NUMBERS", "Top numbers", "ADD A MOD", "Search mods…"),
     ("hand_waystone_mods", "mm_new_hand_pick", "mm_new_hand_add", "mm_new_hand_del", "_mm_hand_sync", "hand_min",
      "nw_mtab_", "nw_mclear")),
    ("3.0.6", "Farming Strategies' Sort words (owner: the sort names were unclear): "
              "Per hour / Upvotes / Easiest / Name",
     ("Sort: Per hour",), ()),
    ("3.0.6", "Farming Strategies to the approved mockups v2 (owner: the opened strat was a wall of text, More "
              "details was confusing, and Sacred Bloom farm isn't a real thing): New strat's More details and its "
              "inputs (stash regex, waystone tiers, requirements, craft steps, other setup - older strats keep them, "
              "shown under From the author), Farm type (Map type: City, Juiced maps, Low-tier maps, Campaign zones), "
              "the opened strat's Your numbers card (Per hour fills in from your runs) and The guide card",
     ("More details", "Sacred Bloom farm", "Farm type", "Your numbers"),
     ("mm_new_more", "_mm_yours_card", "_mm_guide_card", "_mm_need_card", "MORE_LISTS", "OLD_LISTS")),
    ("3.0.6", "Farming Strategies' Crafting, Trading and Other categories and their types (owner: this is for "
              "farming strategies only, not crafting, trading, flipping or vendor recipes - Mapping and "
              "Bossing; a strat of a dropped category stays on disk, out of Find); New strat's Also uses row in "
              "More details (part 1's Mechanic takes several) and the Atlas masters' colors (one master at a time)",
     ("Tablet crafting", "Waystone crafting", "Gear crafting", "Jewel crafting", "Flask & charm crafting",
      "Currency flipping", "Bulk selling", "Buy low, sell high", "Vendor recipes"),
     ()),
    ("3.0.6", "Farming Strategies: the ＋ Add my own button (one name: ＋ New strat)", ("Add my own",), ()),
    ("3.0.6", "Farming Strategies' Add my own form (owner: hard to understand - a popup of labels and switches): "
              "New strat, a page in Farming Strategies with chips, your copied tablets and waystone, Made for you, "
              "Atlas masters and How it goes; profit an hour comes from runs, not a typed estimate (older ones are "
              "kept and read)",
     ("Tags (everything else about it)", "Numbers (estimates)", "Est. profit per hour", "Est. cost per run",
      "The guide (one line per item)", "What it is: the main thing you farm or do", "* = needed. Everything else "
      "is optional."),
     ("mm_form", "mm_form_win", "mm_form_save", "mm_form_vars")),
    ("3.0.6", "Farming Strategies › Find: the Best for you right now card (owner: one list, best per hour first)",
     ("Best for you right now", "BEST FOR YOU RIGHT NOW", "MORE STRATS"), ("_mm_best_card", "run_best")),
    ("3.0.6", "Farming Strategies to the approved mockups: the Lucrative Strats tab (its one-liners are Quick tips, "
              "folded at the bottom of Find - Add, Copy, Upvote, Post, Tags… inside), the Strats tab's name (Find), "
              "the Cards | List switch and its sortable table (a row per strat; Sort orders them), the filter chip "
              "rows with More filters / Fewer filters (one dropdown each: Budget, Effort, Type, From, More; the "
              "Drawer: Filters), the toolbar's community name chip (⋯ › community name) and Track in Strat Tracker "
              "(Run this strat, the one orange button)",
     ("Lucrative Strats", "Lucrative strat", "Track in Strat Tracker", "Track it in the Strat Tracker", "More filters",
      "Fewer filters", "Thoughts/click", "Est. profit/h", "Pick a strat on the left", "+ Add a one-liner",
      "Farming Strategies › Strats", "Strats › Mine"),
     ("mm_layout", "mm_more_filters", "mm_more_paint", "mm_layout_changed", "mm_cards_fill", "mm_cards_reflow",
      "mm_cards_mark", "mm_card_w", "mm_sort_by", "mm_chips_paint", "mm_chip_rows", "_mm_flow", "_mm_chip",
      "_mm_content_chips", "mm_content_menu", "mm_tree", "mm_one_tree", "mm_one_view", "mm_one_q", "mm_one_btns",
      "mm_build_oneliners", "mm_need_items", "mm_cost_lines", "mm_mine_paint", "mm_mine_box", "mm_sash", "mm_pick",
      "mm_one_greys", "mm_acct", "mm_btns", "mm_more")),
    ("3.0.6", "tabs.txt and jewels.txt (owner: no reason to still use .txt - both are one modlists.json now)",
     ("tabs.txt", "jewels.txt"), ("load_tabs", "load_jewels", "clean_jewel_line", "_clean_tab_line")),
    ("3.0.6", "the Search with fewer mods button (owner: Broaden Search does it for every item - the orange button "
              "searches without the lowest-rated ticked mod; one name for it)",
     ("Search with fewer mods",), ()),
    ("3.0.6", "Messages stay for, the Drawer's Width box and Settings › General › Your account (owner: removed, "
              "no width input box needed - drag its edge; the account is asked where it's used, Stash tab and "
              "Wealth)",
     ("Messages stay for", "% of the game's width"), ("_drawer_share_pick", "build_account_settings")),
    ("3.0.6", "the Quick start guide and About's Every version's notes link (owner: replaced with what new users get "
              "on first start - Setup, Run setup again; the link showed only this version's notes)",
     ("Quick start guide", "Every version's notes"), ("show_quickstart", "quickstart_go", "QUICKSTART")),
    ("3.0.4", "Wealth prices typed by hand (owner: never ask for a price - poe.ninja, else the trade site's exchange, "
              "else No price found) and the Where it is card (owner: it told nothing; What moved it took its place)",
     ("Set my own price", "Use the market price again", "Double-click a price to set your own", "Where it is",
      "Needs a price", "need a price", "set price", "Combine stacks"),
     ("wealth_set_price", "wealth_clear_price", "wealth_breakdown", "wealth_pick_cat", "w_catfilter", "w_bd_mode",
      "wealth_key", "w_combine", "w_unpriced")),
    ("3.0.1", "the name Look key (owner: Ctrl+Shift+R = Read, R for Read - it is the Read Key; its setting "
              "is still look_key, its NEW chip's seen state moves over: migrations.read_key_name) and every line saying "
              "the game still gets the key (owner: nobody understands it - the key still reaches the game)",
     ("Look key", "The game still gets the key", "the game still gets the key", "the game still gets it",
      "it still gets it", "passed through to the game"), ()),
    ("Sekhemas legend", "the Trial of the Sekhemas key count (\"no keys yet\" / \"keys: 1 Silver\" under the legend: it "
                        "counted the log's \"Collected a ... Key\" lines from the app's start and missed keys; the "
                        "game shows them by the map) and the legend's Close buttons (a click on it closes it)",
     ("no keys yet", "Closes the legend"),
     ("sek_log", "_sek_footer", "SANCTUM_KEY", "KEY_KINDS", "close_label")),
    ("drawer build", "the ⌕ Go to anything button on the Overlay Bar (owner: not needed; App ▸ stays and opens the "
                     "Drawer)",
     ("Go to anything in the Drawer", "opens it with Go to anything", "App ▸ and ⌕"), ()),
    ("GGG policy", "the clipboard watcher: Windows' copy counter asked every 150 ms on a timer (the strictest reading: "
                   "any clipboard call on a timer is a read) - a copy key press reads once, READ_DELAY after it",
     ("clipboard watcher restarted",),
     ("poll_clipboard", "clip_seq", "restart_watcher", "last_seq", "poll_gen", "last_poll", "write_clipboard_text",
      "GetClipboardSequenceNumber")),
    ("GGG policy", "the app's buttons and menu items that read the clipboard on a click (a click is not a key press): "
                   "Paste item, Paste from clipboard, Paste a trade link, Paste screenshot, Test on copied item, "
                   "Check my tablet, the right-click menu's Paste, Tk's middle-click paste - Ctrl+V reads instead",
     ("Paste item", "Paste from clipboard", "Paste a trade link", "Paste screenshot", "Test on copied item",
      "Check my tablet", "click here to paste"),
     ("lib_paste", "fd_paste")),
    ("GGG policy", "Tab (the game's map key) as the Look key, and a click on Scan stash's Start reading reading the "
                   "screen - the Look key is a key only for the read, not set until you pick one; Start reading arms",
     ("Look key (Tab)", "Look key - Tab", "the game gets the key too", "Tab by default"),
     ()),
    ("GGG policy", "Fast Beacon Read (Helpers › Temple: a box round your character read 30 times a second) - GGG allows "
                   "one screen read per key press; hover a Beacon and press the Look key",
     ("Fast Beacon Read",), ("temple_fast_on", "temple_fast_set", "temple_fast_start", "temple_fast_wanted",
                             "_tm_fast_poll", "_tm_fast_why", "ev_tm_fast", "al_tfast", "fast_read", "FAST_EVERY")),
    ("GGG policy", "the Ritual helper's Tribute reminder (it needed the Favours window watched until it closed)",
     ("Tribute reminder", "Offer your tribute", "offer it to the King"),
     ("tribute_reminder", "al_rtrib", "alerts_tribute_changed", "ev_favours_tribute", "ev_favours_offered",
      "tribute_offered", "tribute_box", "tribute_of", "favours_hud_read", "ev_ritual_tribute", "favours_tribute_read",
      "rerolls_left", "fv_owed_at", "fv_offered_at")),
    ("GGG policy", "the Delirium helper (Overlay › Helpers row, Quick settings chip, bar switch, End Delirium alert card, "
                   "soe2/delirium_alert.py and its three pictures): its End Delirium check was a screen read of its "
                   "own - the one thing it did - and a Look key press in a map is not an automatic alert",
     ("End Delirium", "Delirium is still on", "Map done - Delirium", "no Delirium seen"),
     ("delirium_alert", "delirium_cfg", "delirium_look_job", "ev_delirium_state", "alerts_test_delirium", "dl_last",
      "dl_win", "delirium_arrows", "map_completed", "objective_completed")),
    ("GGG policy", "the screen-watching helper processes (Ritual watcher --ritual, Delirium alert --delirium, its "
                   "splinter icon and the standalone PoE2DeliriumAlert.exe) - Ritual and Delirium read on the Look key",
     ("PoE2DeliriumAlert.exe", "Moving the splinter", "Watching for Rituals", "Screen capture problem"),
     ("DeliriumHelper", "RitualHelper", "dl_do_start", "dl_do_stop", "dl_do_test", "util_delirium_autostart",
      "delirium_runner", "app_mark", "find_game_rect", "make_dpi_aware")),
    ("GGG policy", "every timed screen watcher (Temple / Ritual Identifier looks, Expedition, Island Rumors, Favours "
                   "prices, Desecration Helper, Top Up Reminders, Temple Console) - one read per Look key press",
     ("Watching for remnant reward books", "Watching for Vaal Beacons", "looks when you open your inventory"),
     ("hover_tick", "hover_start", "hover_look", "remnant_auto_sync", "_remnant_watch", "rm_auto_gen", "topup_start",
      "topup_tick", "favours_sync", "_fv_watch", "_ru_watch", "ru_start", "ru_stop", "_ws_watch", "ws_start",
      "ws_stop", "temple_console_tick", "temple_start", "temple_look", "grab_bgr", "AUTO_POLL", "AUTO_GONE",
      "SETTLE_READS", "read_clipboard_text")),
    ("GGG policy", "the Temple Helper's Vaal Beacon read (hover a Beacon in a map + the Look key), Map Content's Temple "
                   "icon, the crystals on the overlay's line and the Crystals full alert card - owner decision: the "
                   "crystals are read from the Temple Console only (Vaal Lens shows them)",
     ("Hover a Vaal Beacon", "hover a Vaal Beacon", "Crystals full", "Energised Beacons", "temple_content.png"),
     ("temple_alert", "tm_in_map", "fast_parse", "content_has", "tm_told", "_temple_part", "fast_box",
      "FAST_BOX", "_last_score_log")),
    ("GGG policy", "Map Content's icons (owner decision: nothing looks at the screen on entering a map or to tell it's "
                   "done): the Ritual icon's all-done tick (ritual_alert.content_state, templates/ritual_content.png) "
                   "and the Expedition mark (remnant.has_marker) - Ritual follows Client.txt between Look key presses",
     ("ritual_content.png", "All rituals done", "Expedition mark"),
     ("content_state", "rt_done", "has_marker", "marker_rect", "rm_mark_check", "rm_mark_at", "MARKER_B64",
      "MARKER2_B64", "MARKER_SCORE", "MARKER_STRIP", "TICK_MIN")),
    ("UI overhaul", "the sidebar's Toolkit row and the Toolkit menu (a third list of every page; Go to anything lists "
                    "them, Settings › About has What's new, Quick start and Check for updates). The menu's code is only "
                    "reachable without pages (shell PAGES off) - clearing it is left to the shell cleanup",
     ("Toolkit",), ("_toolkit",), True),
    ("UI overhaul", "Settings › Advanced › Developer options and its Show developer options switch (owner: Debug mode "
                    "and Unmatched mods sit in Problems)",
     ("Developer options", "Show developer options"), ("dev_options", "dev_var", "dev_box")),
    ("UI overhaul", "Overlay › Options › Campaign Helper's Open the route button (owner: it did nothing there)",
     ("Open the route",), ()),
    ("UI overhaul", "the BETA helpers as feature switches (Settings › General › Features listed Top Up Reminders, "
                    "Break reminders, Map profit, Temple Helper, Music Controls - each helper's one switch is its "
                    "Overlay › Helpers row); the Feature Picker popup (Setup asks one question a screen; the data "
                    "folder and unrated-mods questions are in Settings only)",
     ("What do you want to use?", "Feature Picker"),
     ("beta_on", "data_dir_asked", "ask_unrated_asked", "features_restart_ask", "feat_never", "feat_share",
      "feat_folder", "feat_err", "shown_path")),
    ("nav phase 2", "Overlay Settings as a page of its own (Overlay ↳ Overlay Settings, module ovset) - its parts are "
                    "the Overlay page's tabs: Helpers, On the Overlay, Look, Options; the Overlay appearance… button "
                    "(Look is a tab beside Options)",
     ("Overlay Settings", "Overlay appearance…"),
     ("OverlaySettings", "ovset", "tk_settings_btn", "topup_row", "mp_row")),
    ("UI overhaul", "Farming Strategies' Download Format (the blank CSV strat template) - Import file… stays; "
                    "importing guides from popular sites is on the roadmap",
     ("Download Format",), ("mm_download_format",)),
    ("UI overhaul", "the typed Add currency by hand form on Wealth - Count by hand (Ctrl+C on each stack) is the one "
                    "way to add by hand; its old name Count currency is gone too",
     ("Add currency by hand", "Added by hand", "Count currency"),
     ("wealth_manual_add", "wealth_manual_set", "w_man_box", "w_man_name", "w_man_qty", "w_count_btn")),
    ("2.140.0", "the Temple Notepad (the card in the temple is Vaal Lens now: crystals, the board, notes in a fold)",
     ("Temple Notepad",), ()),
    ("2.135.1", "Reduce motion (Settings › Appearance › Motion) and the short fades it switched off - nothing fades now",
     ("Reduce motion makes them appear at the same time",), ("fade_in", "reduce_motion_var", "on_reduce_motion",
                                                     "windows_animations", "FADE_STEPS")),
    ("2.132.7", "the Regex key window (1-4 favorites per key, typed into the stash search one per press)",
     ("each press types the next one", "+ Add a favorite", "No favorites on this key yet"),
     ("rx_keys_dialog", "rx_keys_win", "rx_keys_state", "MAX_PER_KEY", "type_search", "_rx_key_pos")),
    ("2.132.6", "the single Regex key that copied a search (now Regex keys that type it in the stash search)",
     ("Copy your stash search (in game)", "- it copies"), ("rx_hk_box", "rx_hotkey_pick", "rx_key_lbl")),
    ("2.132.4", "the Ritual Identifier as a helper of its own (its Helpers row, Quick settings chip, BETA feature) - "
                "it's a Ritual helper option now", ("Ritual Identifier (BETA)",), ("ritid_row", "ritid_set", "al_ritid")),
    ("2.131.2", "League Plan's Map supplies (refill every N maps / minutes, its pokes) - Top Up Reminders count the "
                "inventory instead; its list moves there once",
     ("Map supply pokes", "ADD A SUPPLY", "REFILL YOUR MAP SUPPLIES", "Refill every"),
     ("add_supply", "remove_supply", "set_supply", "supplies_due", "supply_used", "SUPPLY_RULES", "SUPPLY_PRESETS",
      "USED_UP", "_gp_supplies", "_gp_sup_rows", "gp_sup_on", "gp_add_supply", "OMEN_USED")),
    ("2.131.0", "the campaign's 4th route (your last run's zone order) - Full, Speedrun and Rush (carry) stay",
     ("My Own",), ()),
    ("2.131.0", "the single Show beta features switch (Features has a Beta cluster); the quick start's sharing page "
                "(the Feature Picker asks)", ("Show beta features (marked BETA)", "Share with the community?"),
     ("on_labs", "labs_var", "set_labs", "SHARE_PAGE", "qs_share_row")),
    ("2.129.2", "Trade whispers' After the campaign option (on is on)", ("After the campaign",
     "Keep on after the campaign"), ("al_wafter", "ww_after_changed", "in_campaign")),
    ("2.11.0", "Recorder", ("Ritual Capture",), ()),
    ("2.31.0", "Lag finder; the toolbar's 'Ctrl+Alt+C only' box", ("Lag finder",), ()),
    ("2.92.0", "Arbitrage (Exchange Helper's flip check stays)", ("Arbitrage",), ()),
    ("2.98.3", "One-key copy and Other ways of copying", ("One-key copy", "Other ways of copying"),
     ("quick_copy_key", "hotkey_only", "any_copy_var", "quick_copy_btn")),
    ("2.68.1", "The notes key (Notes is part of the overlay)", ("Notes key",), ("notes_key",)),
    ("2.118.0", "Community rep", ("Thank someone with rep",), ("rep_give", "rep_btn")),
    ("2.119.0", "Feature tips; the 'only while the game is in front' switch", ("Feature tips",), ("game_only_var",)),
    ("2.125.5", "Skip cheap items; Valuable mods amount; Card over the game", ("Skip cheap items", "Card over the game"),
     ("floor_var", "good_div_var")),
    ("2.125.6", "Mod Book re-check rows and Bulk Pricing shortcuts",
     ("How searches are made", "Re-check a learned mod after", "Learn new mods in the background",
      "Skip a search the Mod Book already agrees on"),
     ("memory_shortcut", "model_shortcut")),
    ("3.0.6", "The Remind column in Helpers: the Breach leave reminder follows the Breach helper being on "
              "(owner: In Maps On should give the reminders)",
     ("Remind me when I leave the map with it unfinished\"",),
     ("leave_reminder", "al_leave", "alerts_leave_changed")),
    ("3.0.6", "The 'Check for a newer one' / 'Check for a newer guide' buttons (Craft Helper's How to craft a tablet, "
              "Campaign): the data packs look by themselves after the start and then once a day (packcheck.py)",
     ("Check for a newer one", "Check for a newer guide"),
     ("mm_ch_pack_check", "mm_ch_pack_done", "camp_check_pack", "_mm_ch_checking")),
    ("3.0.7", "Filter in the Ritual window's file access: the app read poe2_production_Config.ini for a status "
              "(On / Off / Not found) and its Turn it on button wrote the line after waiting for the game to close "
              "(GGG policy: no changing the game's files). Now plain instructions, Open folder and Copy line",
     ("isn't in your file", "isn't there yet - start the game once", "Game must be closed to edit config file"),
     ("ritual_filter.turn_on", "ritual_filter_state", "al_rfilter_state", "read_value", "config_path", "rf_on_btn")),
    ("3.0.7", "Trade searches nobody pressed for (GGG policy audit): Farming Strategies' costs checked on opening the "
              "page, the New strat editor's search 2.5 s after typing, the session restore's re-pricing, the league "
              "change's re-pricing of the list, the rating / rule cascade's re-pricing, the 6 automatic tries after a "
              "429, the unused Mod Book background learning setting",
     ("Check what it costs now", "Checked a moment after you copy or tick", "Still rate limited",
      "Resuming automatically"),
     ("_mm_new_cost_later", "learn_ok", "learn_cap")),
    ("3.0.7", "Bulk Pricing's Add from stash tab (GGG policy audit risk 3: it searched your account's listings at a "
              "marker price on the trade site, as a stash API): the Manually Add | Add from stash tab switch, the tab's "
              "price in game (amount + currency, on its chip too), Read tab, Stop, ⓘ How, the BETA notice, Count it "
              "in Wealth, List order and tab_reader_log.txt. Bulk Pricing's tabs stay as plain lists (bulk_tabs.py)",
     ("Add from stash tab", "Read tab", "Tab's price in game", "Count it in Wealth", "Make the tab public",
      "reading a stash tab may not work", "Searching your tab", "No listings found at that price", "Down columns",
      "Across rows", "tab_reader_log.txt"),
     ("tabreader", "tabreader_page", "TabReaderJobs", "TabReaderPage", "PCTAB", "PCTAB_PRIO", "pctab_start",
      "do_pctab_search", "do_pctab_fetch", "do_pctab_finish", "pctab_read", "pctab_stop", "pctab_mode", "pctab_on",
      "pctab_primary", "pctab_explain", "pctab_price_flush", "pctab_price_soon", "pctab_cur_picked", "pctab_cur_id",
      "pctab_show_price", "pctab_price_short", "pctab_to_wealth", "pctab_wealth_link", "pctab_read_shown",
      "pctab_stop_shown", "pctab_finished", "pctab_add", "pctab_empty_text", "ev_pctab", "pc_mode", "pc_mode_hint",
      "pc_read_btn", "pc_read_hint", "pc_amt", "pc_amt_box", "pc_cur", "pc_cur_box", "pc_acc_lbl", "pc_tabrow",
      "pc_tabrow_row", "pc_join", "pc_beta", "pc_msg", "pc_stop", "pc_how_lbl", "pc_to_wealth", "MODES",
      "MODE_LABELS", "BULK_STASH", "BULK_MANUAL", "KNOWN_CURRENCY_NAMES", "CURRENCY_SHORT", "READ_HINT", "bk_stash",
      "stash_order", "stash_order_set", "stash_order_soon", "EMPTY_TEXT_TAB", "currencies_loaded",
      "ev_currencies_loaded", "pctab_beta")),
    ("3.0.7", "the account name (GGG policy audit risk 3): Settings' / Bulk Pricing's / Wealth's account (✓ Account "
              "set, the Your account dialog, Account: link) and leaving your own listings out of prices by it - other "
              "price checkers don't know your account either. The saved name and every marker price are deleted "
              "(migrations.no_stash_reading_307)",
     ("Account set", "Account not set", "Account: not set", "Your account name as the trade site shows it"),
     ("wealth_account", "own_account", "is_own", "OWN_SKIPPED", "acc_var", "acc_link", "acc_links", "acc_mark",
      "acc_mark_text", "acc_ask", "acc_text", "ACC_WHY", "on_account", "pc_acc", "w_acc", "_pcpop_mine",
      "own_marker_prices", "remember_marker", "own_markers")),
    ("3.0.7", "Wealth's public stash tabs, for good (2.106.0 hid them; Scan stash replaces them): the Stash tabs part "
              "(Your stash tabs, Add a stash tab, Add from link, Use my Bulk Pricing tab, Include / leave out), Sync "
              "and Stop, the sync through the trade site (your account's listings at a marker price) and Re-check rares "
              "(it priced only items read from those tabs)",
     ("Sync stash tabs", "Your stash tabs", "Add a stash tab", "Add from link", "Use my Bulk Pricing tab",
      "Include / leave out", "Re-check rares", "Press Sync tabs", "left out of syncs", "not synced yet"),
     ("WealthJobs", "wealth_start", "do_wealth_search", "do_wealth_fetch", "do_wealth_finish", "do_wealth_rare",
      "do_wealth_rares_done", "wealth_queue_rares", "WEALTH_SYNC", "WEALTH_RARES", "WEALTH_PRIO", "WEALTH_FINISH_PRIO",
      "WEALTH_RARE_PRIO", "wealth_query", "wealth_children", "split_bases", "WEALTH_CATS", "wealth_item", "rare_sig",
      "rares_to_price", "parse_trade_link", "parse_price_text", "WEALTH_CURRENCIES", "TAB_CURRENCY_NAMES",
      "set_trade_currencies", "w_sync_btn", "w_stop_btn", "w_tabs", "w_tabinfo", "w_tabs_empty", "w_pc_btn",
      "wealth_sync", "wealth_stop", "wealth_recheck_rares", "wealth_add_tab", "wealth_add_from_link",
      "wealth_add_pc_tab", "wealth_pc_tab", "wealth_pc_refresh", "_wealth_add", "wealth_toggle_tab",
      "wealth_remove_tab", "wealth_open_trade", "wealth_buttons", "_w_tab_row", "_w_by_tab", "wealth_show_tab_result",
      "wealth_setup_layout", "wealth_save_account", "wealth_skip_tab")),
    ("3.3.0", "The campaign card's act and zone line, and the lines under the rewards list and the act times "
              "(owner: the overlay's ZONE says it; filler)",
     ("The list comes from the guide pack", "with pauses for AFK. Each league keeps its own best"),
     ()),
    ("3.3.0", "League Plan's phases, Farm plan and Show on overlay (owner's redraw: one list, Next up first); the "
              "Stockpile tab there (owner: it is on Exchange Rates)",
     ("When I reach maps", "Long term", "I'm here now", "Farm plan", "Done, next ›", "Show on overlay",
      "ADD A GOAL TO THIS PHASE", "ADD A FARM", "✓ On the overlay", "the phase you're in"),
     ("gp_phase_pick", "gp_view_pick", "gp_farm_next", "_gp_farms", "_gp_farm_rows", "gp_add_farm", "gp_farm_choices",
      "add_farm", "farm_now", "farm_done", "farm_text", "move_farm", "remove_farm", "gp_set_now", "set_phase",
      "goals_of", "gp_summary_text", "phase_name", "gp_target_hint", "DONE_WHEN")),
    ("3.3.0", "Market Insights' Mods worth the most table, its Delete and its list of hidden mods (owner: removed; "
              "Mod Lab is where mods are rated)",
     ("Mods worth the most", "the top mods", "the mods worth the most"),
     ("ins_forget_mods", "ins_modmap", "_ins_rated_mods", "ins_hidden_mods")),
    ("3.3.0", "Favorites as its own page and the Add to favorites button (owner: a Price Checks tab and ☆ Favorite)",
     ("Add to favorites", "★ In favorites", "Trade › Favorites"),
     ()),
    ("3.2.1", "League Plan's Remind me choice for a goal and the Reminds you line (owner: in town only, no choice)",
     ("Once, when this phase starts", "Never, keep it on the plan", "Reminds you:"),
     ("gp_new_trig",)),
    ("3.2.1", "A farm's Goal: level, hours, maps or a date, its reminder to move on and its switch (owner: it didn't "
              "fit - Done, next moves you on)",
     ("I've played it for hours", "I've run maps of it", "I move on myself", "TIME TO MOVE ON",
      "Moving on to your next farm", "its Goal was reached"),
     ("FARM_GOALS", "check_farms", "farm_progress", "gp_farm_hint", "gp_farm_kind", "gp_f_kind", "gp_f_target",
      "FARM_HINTS")),
    ("3.2.1", "The community name check against your own character names: That's your character name, too close to "
              "your character name (owner: reading your names to refuse one felt too invasive)",
     ("That's your character name", "too close to your character name"),
     ("name_problem",)),
    ("3.2.0", "League Plan's Build lock: your character, build and Locked until, and a reminder at a new level 1 "
              "character (owner: the app can't know your build, character or divines, so it enforced nothing)",
     ("Build lock", "Locked until", "My build", "I'm sure - unlock", "Stop the reroll itch"),
     ("_gp_lock", "gp_lock_save", "gp_lock_on", "gp_lock_vars")),
    ("3.2.0", "League Plan reminders' Tone and the switches for what now always happens: Say why it showed up, Only in "
              "town or hideout, Only during a session, Quieter after 3 Not today (owner: too many settings)",
     ("Drill sergeant", "Say why it showed up", "Only during a session", "Quieter after 3", "Eyes on the plan"),
     ("TONE_WORDS", "gp_tone")),
    ("3.1.0", "Rate Mods By roll's Top | Middle and Middle | Low arrows that moved a group's edge one tier "
              "(owner: not self-explanatory; the groups keep their default split)",
     ("Top | Middle", "Middle | Low", "One tier fewer in", "Each group keeps at least one tier"),
     ("move_edge", "rm_edge", "_rm_edge_ok")),
    ("3.0.7", "Exchange Helper's Check a flip you see in game: two typed prices, the gain per item and the ratios to post "
              "(owner: replaced by Compare a currency - one currency's worth in every other, no flip or profit wording)",
     ("Check a flip", "flip you see in game", "How many I'd flip", "Flipping only works", "No gain: buying costs"),
     ("build_flip", "flip_draw", "flip_names", "flip_filter", "flip_buy", "flip_sell", "flip_qty", "flip_item",
      "flip_cur", "flip_box", "flip_out", "CXN.flip")),
]
ABSENT = re.compile(r"\bnot\b|\bgone\b|\bremoved\b|\bno longer\b|\.pop\(|\bdel\b|None\)", re.I)
TEST_ABSENT = re.compile(r"assertFalse|assertNotIn|assertIsNone")     # a test line that checks a name is gone
# tools that name an old page on purpose: smoke_pages' MERGED maps each removed page to the page and tabs that replaced it
TOOL_MAPS = {"smoke_pages.py": ("MERGED = ",)}


def absent_lists(src):
    """Lines of a test's `for x in (old names): ... assertFalse / assertIsNone(... x ...)` loop header: a list of old
    names the loop body checks are gone. assertNotIn is not counted here."""
    import ast
    lines = set()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return lines
    for node in ast.walk(tree):
        if not isinstance(node, ast.For):
            continue
        targets = {n.id for n in ast.walk(node.target) if isinstance(n, ast.Name)}
        for inner in ast.walk(node):
            if isinstance(inner, ast.For) and inner is not node:
                targets |= {n.id for n in ast.walk(inner.target) if isinstance(n, ast.Name)}
        checks = [c for c in ast.walk(node) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                  and c.func.attr in ("assertFalse", "assertIsNone")
                  and any(isinstance(n, ast.Name) and n.id in targets for n in ast.walk(c))]
        if checks:
            lines.update(range(node.iter.lineno, node.iter.end_lineno + 1))
    return lines


def tokens(path):
    """(kind, text, line) for the strings that aren't docstrings, and the names."""
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    out, prev = [], "NEWLINE"
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    for i, t in enumerate(toks):
        name = tokenize.tok_name[t.type]
        if name == "STRING":
            nxt = next((tokenize.tok_name[x.type] for x in toks[i + 1:] if tokenize.tok_name[x.type] != "NL"), "")
            if not (prev in ("NEWLINE", "INDENT", "DEDENT") and nxt == "NEWLINE"):      # (a docstring)
                out.append(("str", t.string, t.start[0]))
        elif name == "FSTRING_MIDDLE":
            out.append(("str", t.string, t.start[0]))
        elif name == "NAME":
            out.append(("name", t.string, t.start[0]))
        if name not in ("NL", "COMMENT"):
            prev = name
    return out, src.splitlines()


def word_rx(w):
    return re.compile(r"(?<!\w)" + re.escape(w) + r"(?!\w)")         # (as the label read: "a card over the game" is fine)


def check_code(found):
    files = [os.path.join(ROOT, "stashofexile2.py")] + sorted(
        os.path.join(ROOT, "soe2", f) for f in os.listdir(os.path.join(ROOT, "soe2")) if f.endswith(".py"))
    files += sorted(glob.glob(os.path.join(ROOT, "soe2", "modules", "*.py")))
    # tools: the check_*.py files list old and banned names on purpose
    files += sorted(f for f in glob.glob(os.path.join(ROOT, "tools", "*.py")) if not os.path.basename(f).startswith("check_"))
    for path in files:
        if os.path.basename(path) in SKIP:
            continue
        toks, lines = tokens(path)
        skip_maps = TOOL_MAPS.get(os.path.basename(path), ()) if os.sep + "tools" + os.sep in path else ()
        for ent in REMOVED:
            words, names = [word_rx(w) for w in ent[2]], set(ent[3])
            for kind, text, ln in toks:
                line = lines[ln - 1]
                if skip_maps and line.lstrip().startswith(skip_maps):
                    continue
                if kind == "str":
                    inner = re.sub(r"^[rbfuRBFU]*['\"]{1,3}|['\"]{1,3}$", "", text)
                    if inner in names and not ABSENT.search(line):
                        found.append((ent, path, ln, f"setting key {inner!r}"))
                    for rx in words:
                        if rx.search(text):
                            found.append((ent, path, ln, f"text {rx.search(text).group(0)!r}"))
                elif text in names and not ABSENT.search(line):
                    found.append((ent, path, ln, f"name {text}"))


def check_docs(found):
    docs = list(DOCS) + ["CREDITS.md"] + sorted(os.path.relpath(f, ROOT) for f in
                                                 glob.glob(os.path.join(ROOT, "docs", "**", "*.md"), recursive=True))
    for rel in docs:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        for ln, line in enumerate(open(path, encoding="utf-8").read().splitlines(), 1):
            for ent in REMOVED:
                for w in ent[2]:
                    if word_rx(w).search(line) and not ABSENT.search(line):
                        found.append((ent, path, ln, f"doc {w!r}"))


def check_tests(found, folder):
    """Every tests/test_*.py, read directly (runall.sh runs unittest discover, so it names no test). One pattern of
    every old name keeps this to about a second."""
    owner = {}
    for ent in REMOVED:
        for nm in ent[3]:
            owner.setdefault(nm, ent)
    if not owner:
        return
    rx = re.compile(r"(?<!\w)(?:" + "|".join(sorted(map(re.escape, owner), key=len, reverse=True)) + r")(?!\w)")
    for path in sorted(glob.glob(os.path.join(folder, "test_*.py"))):
        src = open(path, encoding="utf-8", errors="ignore").read()
        gone_lists = absent_lists(src)
        for ln, line in enumerate(src.splitlines(), 1):
            if ABSENT.search(line) or TEST_ABSENT.search(line) or line.lstrip().startswith("#") or ln in gone_lists:
                continue
            for m in rx.finditer(line):
                found.append((owner[m.group(0)], path, ln, f"test uses {m.group(0)}"))


def main(argv):
    found = []
    check_code(found)
    check_docs(found)
    if "--tests" in argv:
        check_tests(found, argv[argv.index("--tests") + 1])
    bad = [f for f in found if not (len(f[0]) > 4 and f[0][4])]
    warn = [f for f in found if f not in bad]
    for ent, path, ln, what in warn:
        print(f"warning (pending, {ent[0]} {ent[1]}): {os.path.relpath(path, ROOT)}:{ln}: {what}")
    for ent, path, ln, what in bad:
        print(f"{os.path.relpath(path, ROOT)}:{ln}: {what} - removed in {ent[0]} ({ent[1]})")
    print(f"check_removed: {len(REMOVED)} removed features, {len(bad)} leftovers" + (f", {len(warn)} pending" if warn else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
