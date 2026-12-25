"""Game Search Compare's View row, Side by side or Changes, owner's mockups A, C and D, 13 Dec 2026.

Settings "gs_cmp_view" keeps "side" or "notes". The Changes view is soe2/ui/patchcards_view.py, one per tab, kept
on that tab's card list; a click on one of its cards or chips opens that entry in Side by side."""
from .. import buglog
from ..config import SETTINGS, save_json

VIEWS = (("side", "Side by side"), ("notes", "Changes"))     # owner, 13 Dec: the Dashboard already has Patch Notes


class GameSearchNotes:
    def _gs_view_row(self, parent, after):
        """The View chips, under the patch row; shown only while Compare is on."""
        from ..ui.chips import ChipRow
        self.gs_view = ChipRow(parent, bg=parent["bg"])
        self.gs_view.label("View")
        cur = self._gs_view_now()
        for key, text in VIEWS:
            self.gs_view.add(key, text, on=key == cur, fn=self.gs_view_pick)
        self.gs_view_after = after

    def _gs_view_now(self):
        return "notes" if SETTINGS.get("gs_cmp_view") == "notes" else "side"

    def _gs_view_show(self, on):
        row = getattr(self, "gs_view", None)
        if row is None:
            return
        if on and not row.winfo_manager():
            row.pack(after=self.gs_view_after, fill="x", padx=16, pady=(8, 0))
        elif not on and row.winfo_manager():
            row.pack_forget()

    def gs_view_pick(self, key):
        if key == self._gs_view_now():
            return
        SETTINGS["gs_cmp_view"] = key
        save_json("settings.json", SETTINGS)
        for k, _t in VIEWS:
            self.gs_view.set(k, k == key)
        for tid, t in getattr(self, "gs_tabs", {}).items():
            if tid != getattr(self, "gs_tab_cur", None):
                t["dirty"] = True
        self.gs_render(keep_scroll=False)

    def gs_notes_on(self):
        _a, _b, on = self.gs_patch_state()
        return bool(on) and self._gs_view_now() == "notes"

    # ---------------------------------------------------------------- the view
    def _gs_notes_view(self, make=True):
        cards = getattr(self, "gs_cards", None)
        if cards is None:
            return None
        view = getattr(cards, "notes_view", None)
        if view is None and make:
            from ..ui.patchcards_view import PatchNotesView
            view = cards.notes_view = PatchNotesView(cards.master, bg=cards["bg"], on_open=self.gs_notes_open)
        return view

    def _gs_notes_hide(self):
        view = self._gs_notes_view(make=False)
        if view is not None and view.winfo_manager():
            view.pack_forget()

    def _gs_notes_render(self, q):
        """Game Search's render, while Changes is the view. -> False when it isn't, so the cards draw."""
        if not self.gs_notes_on():
            self._gs_notes_hide()
            return False
        from .. import gamesearch, gamesnap
        from ..core import patchcards
        view = self._gs_notes_view()
        for w in (self.gs_text, self.gs_sb, self.gs_cards):
            if w.winfo_manager():
                w.pack_forget()
        if not view.winfo_manager():
            view.pack(fill="both", expand=True)
        terms, _neg = gamesearch.parse(q)
        picked = gamesnap.saved_pick()
        pairs = gamesnap.pairs(gamesnap.versions(), picked)
        pair = next((p for p in pairs if str(self.gs_active or "").endswith(f" in {gamesnap.short(p[1])}")),
                    pairs[0] if pairs else None)            # "Changed in 1.0" after 1.0.1: that patch's changes
        rows = [r for r in gamesearch.load().get("changes", ()) if r.get("chg") is not None and r.get("vs") == pair]
        try:
            new, gone = self._gs_notes_chips(pair, tuple(terms)) if pair else ([], [])
        except Exception:
            buglog.caught()
            new, gone = [], []
        group = f"Changed in {gamesnap.short(pair[1])}" if pair else None
        gone_group = gamesnap.removed_group(picked=pair)
        cards = patchcards.cards(rows, terms)
        d = gamesearch.load()
        kinds = self._gs_notes_kinds(pair) if pair else {}
        cards, new, gone = self._gs_notes_category(d, cards, new, gone, group, gone_group, kinds)
        view.set_data(cards, new, gone, (group, gone_group), searched=bool(terms) or bool(self.gs_active))
        self.gs_summary.config(text="")
        return True

    def _gs_notes_kinds(self, pair):
        from ..core import patchcards
        got = getattr(self, "_gs_notes_kind_cache", None)
        if not got or got[0] != pair:
            try:
                got = self._gs_notes_kind_cache = (pair, patchcards.chip_kinds(pair))
            except Exception:
                buglog.caught()
                return {}
        return got[1]

    def _gs_notes_category(self, d, cards, new, gone, changed_group, gone_group, kinds=None):
        """r205 owner: the categories on the left work in Changes too. Each counts the entries it holds, and a
        click keeps only those. "Changed in" keeps the changed and new ones, "Removed in" the removed ones."""
        from .. import gamesearch
        from ..core import gs_merge
        key = id(d.get("rows"))
        if getattr(self, "_gs_notes_groups", (None,))[0] != key:
            where = {}
            for r in d.get("rows") or ():
                for g in gs_merge.groups_of(r):             # r221: one row, in each of its categories
                    where.setdefault(r.get("n"), set()).add((g, r.get("c") or ""))
            self._gs_notes_groups = (key, where)
        where = self._gs_notes_groups[1]
        def groups(n, kind=None):
            """The categories an entry is in. A card's kind settles a name two entries share: the unique Idle Hands
            is not the Skill Gem Idle Hands."""
            out = set()
            chip = (kinds or {}).get(n) if kind is None else None
            for g, c in where.get(n, ()):
                if chip == "unique" and g != "Unique Items" or chip == "gem" and not c.endswith("Gem"):
                    continue
                if kind is None or c == kind or (kind.startswith("Unique ") and g == "Unique Items"):
                    out.add(g)
            return out
        names = {c["n"] for c in cards} | set(new) | set(gone)
        counts = {}
        seen = {}
        for c in cards:
            seen.setdefault(c["n"], set()).update(groups(c["n"], c["c"]))
        for n in set(new) | set(gone):
            seen.setdefault(n, set()).update(groups(n))
        for gs in seen.values():
            for g in gs:
                counts[g] = counts.get(g, 0) + 1
        if changed_group:
            counts[changed_group] = len({c["n"] for c in cards} | set(new))
        if gone_group:
            counts[gone_group] = len(gone)
        order = sorted(set(d.get("order") or ()) | {gamesearch.ANOINTS}, key=str.lower)
        self._gs_chips(counts, len(names), order)
        g = self.gs_active
        if not g:
            return cards, new, gone
        if g == changed_group:
            return cards, new, []
        if g == gone_group:
            return [], [], gone
        want = self._gs_groups_under(g)                   # r223: a tree node covers its categories
        return ([c for c in cards if want & groups(c["n"], c["c"])], [n for n in new if want & groups(n)],
                [n for n in gone if want & groups(n)])

    def _gs_notes_chips(self, pair, terms):
        from ..core import patchcards
        cache = self.__dict__.setdefault("gs_notes_cache", {})
        if (pair, terms) not in cache:
            cache.clear() if len(cache) > 8 else None
            cache[(pair, terms)] = patchcards.chips(pair, terms)
        return cache[(pair, terms)]

    def gs_notes_open(self, name, group):
        """A card or chip: the entry, opened in Side by side."""
        from .. import gamesearch
        SETTINGS["gs_cmp_view"] = "side"
        save_json("settings.json", SETTINGS)
        for k, _t in VIEWS:
            self.gs_view.set(k, k == "side")
        from ..core import gs_merge
        d = gamesearch.load()
        if group and group in d.get("order", ()):
            self.gs_active = group
        opened = self.__dict__.setdefault("gs_open", set())
        opened.add(f"{name}|{group}")
        for r in d.get("rows") or ():                       # r221: the entry's own row, under its own category
            if r.get("n") == name and gs_merge.in_group(r, group):
                opened.add(f"{name}|{r['g']}")
        self.gs_q.set(f'"{name}"')
        self.gs_render(keep_scroll=False)
