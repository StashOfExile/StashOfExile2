"""Map Library's side panel, approved mockup i0564: the picked map's name, your rank and the players' with how the
votes split, your runs, and Rank it. Every label is built once and changed in place when the pick changes."""
import tkinter as tk

from .. import buglog
from .. import maplib as ML
from ..core import maprank as MR
from ..style import C, ScrollArea, Tooltip, autowrap

SIDE_W = 318
LEGEND = "Great is S A. Fine is B C. Skip is D and Avoid."


class MapSidePanel:
    """Mixed into App with MapLibraryPage."""

    def build_ml_side(self, parent):
        P2 = C["panel2"]
        outer = tk.Frame(parent, bg=P2, width=SIDE_W, highlightthickness=1, highlightbackground=C["line"])
        outer.pack_propagate(False)
        sa = ScrollArea(outer, bg=P2)                    # a short window: the panel scrolls down to Rank it
        sa.pack(fill="both", expand=True)
        side = sa.inner
        side.configure(padx=16, pady=16)
        w = self.ml_w = {}
        w["name"] = tk.Label(side, bg=P2, fg=C["text"], font=("Segoe UI", 16, "bold"), anchor="w")
        w["name"].pack(fill="x")
        w["sub"] = tk.Label(side, bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w")
        w["sub"].pack(fill="x", pady=(0, 8))
        self._ml_cap(side, "Boss")
        w["boss_box"] = tk.Frame(side, bg=P2)
        w["boss_box"].pack(fill="x")
        w["boss_rows"] = []
        self._ml_cap(side, "Ranks")
        w["you"] = self._ml_kv(side, "You")
        w["com"] = self._ml_kv(side, "Players")
        bars = tk.Frame(side, bg=P2)
        bars.pack(fill="x", pady=(8, 0))
        w["bars"] = []
        for i, r in enumerate(MR.RANKS):
            tk.Label(bars, text=r, bg=P2, fg=C["text"], font=("Segoe UI", 9), anchor="w", width=6).grid(
                row=i, column=0, sticky="w")
            cv = tk.Canvas(bars, height=8, bg=P2, highlightthickness=0, width=180)
            cv.grid(row=i, column=1, sticky="we", padx=8, pady=2)
            n = tk.Label(bars, bg=P2, fg=C["muted"], font=("Segoe UI", 9), width=3, anchor="e")
            n.grid(row=i, column=2)
            w["bars"].append((cv, n))
        bars.columnconfigure(1, weight=1)
        self._ml_cap(side, "Your runs")
        w["runs"] = self._ml_kv(side, "Runs")
        w["avg"] = self._ml_kv(side, "Avg time")
        w["best"] = self._ml_kv(side, "Best")
        w["last"] = tk.Label(side, bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w")
        w["last"].pack(fill="x", pady=(8, 0))
        Tooltip(w["last"], "Your last 4 runs of this map, newest first")
        self._ml_cap(side, "Rank it")
        keys = tk.Frame(side, bg=P2)
        keys.pack(fill="x")
        w["keys"] = {}
        for i, r in enumerate(MR.RANKS):
            b = tk.Label(keys, bg=C["panel"], fg=C["text"], font=("Segoe UI", 10, "bold"), padx=8, pady=4,
                         cursor="hand2", highlightthickness=1, highlightbackground=C["gold_dim"])
            b.grid(row=i // 3, column=i % 3, sticky="we", padx=(0, 8), pady=(0, 8))
            b.bind("<Button-1>", lambda _e, rr=r: self.ml_side_rank(rr))
            Tooltip(b, f"{'Avoid' if r == 'Avoid' else r}: {MR.MEANS[MR.WORD[r]]}")
            w["keys"][r] = b
        for i in range(3):
            keys.columnconfigure(i, weight=1, uniform="rank")
        autowrap(tk.Label(side, text=LEGEND, bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                          wraplength=SIDE_W - 40), minw=120).pack(fill="x", pady=(4, 0))
        return outer

    def _ml_cap(self, parent, text):
        tk.Label(parent, text=text.upper(), bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9, "bold"),
                 anchor="w").pack(fill="x", pady=(12, 4))

    def _ml_kv(self, parent, key):
        row = tk.Frame(parent, bg=C["panel2"])
        row.pack(fill="x", pady=1)
        tk.Label(row, text=key, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9)).pack(side="left")
        val = tk.Label(row, bg=C["panel2"], fg=C["text"], font=("Segoe UI", 9))
        val.pack(side="right")
        val.tip = Tooltip(val, "")
        return val

    @staticmethod
    def _ml_tip(label, text):
        try:
            label.tip.text = text
        except AttributeError:
            buglog.caught()

    def ml_side_name(self):
        sel = self.ml_picked() if getattr(self, "ml_tv", None) is not None else []
        return sel[0] if sel else None

    def ml_side_fill(self):
        """The picked map's facts, each label changed in place."""
        w = getattr(self, "ml_w", None)
        if not w:
            return
        name = self.ml_side_name()
        lib = ML.library()
        e = lib.get(name) or {}
        r = ML.ranks().get(name) if name else None
        c = ML.community().get(name) if name else None
        w["name"].config(text=name or "")
        lvl = f" · level {e['level']}" if e.get("level") else ""
        w["sub"].config(text=f"{e.get('kind', 'Map')}{lvl}" if name else "")
        w["you"].config(text=MR.rank_text(r) if name else "")
        self._ml_tip(w["you"], MR.rank_tip(r))
        w["com"].config(text=MR.players_text(c) if name else "")
        self._ml_tip(w["com"], MR.players_tip(c))
        for (cv, n), (_r, votes, share) in zip(w["bars"], MR.spread(c)):
            cv.delete("all")
            width = max(int(cv.winfo_width()), 20)
            cv.create_rectangle(0, 0, width, 8, fill=C["key"], outline="")
            if share:
                cv.create_rectangle(0, 0, max(2, int(width * share)), 8, fill=C["muted"], outline="")
            n.config(text=str(votes))
        self._ml_side_boss(name)
        self._ml_side_runs(name)
        for rr, b in w["keys"].items():
            mark = MR.letter(rr) + (" Avoid" if rr == "Avoid" else "")
            b.config(text=mark + (" ✓" if rr == r else ""),
                     highlightbackground=C["accent"] if rr == r else C["gold_dim"])

    def _ml_side_boss(self, name):
        """One line per boss, with its poe2db link where the boss list has one; "–" when it has no boss.
        Rows are made once and reused; spare rows hide."""
        from ..bosses import boss_page, bosses_for
        from ..ui.outlink import OutLink
        w = self.ml_w
        names = (bosses_for(name) if name else []) or ["–"]
        rows = w["boss_rows"]
        P2 = C["panel2"]
        while len(rows) < len(names):
            row = tk.Frame(w["boss_box"], bg=P2)
            link = OutLink(row, "poe2db", bg=P2, font=("Segoe UI", 9))
            lab = tk.Label(row, bg=P2, fg=C["text"], font=("Segoe UI", 10), anchor="w")
            lab.pack(side="left", fill="x", expand=True)
            rows.append((row, lab, link))
        for i, (row, lab, link) in enumerate(rows):
            if i >= len(names):
                row.pack_forget()
                continue
            lab.config(text=names[i])
            link.set_url(boss_page([names[i]]) if names[i] != "–" else "")
            link.pack(side="right", before=lab) if link.url else link.pack_forget()
            if not row.winfo_manager():
                row.pack(fill="x", pady=1)

    def _ml_side_runs(self, name):
        from ..tracker import fmt_time
        w = self.ml_w
        s = self.ml_stats().get(name) if name else None
        w["runs"].config(text=str(s["runs"]) if s else "–")
        w["avg"].config(text=fmt_time(s["avg"]) if s else "–")
        w["best"].config(text=fmt_time(s["best"]) if s else "–")
        for k in ("runs", "avg", "best"):
            self._ml_tip(w[k], MR.runs_tip(s))
        last = sorted((s or {}).get("list") or [], key=lambda x: x.get("when") or 0, reverse=True)[:4]
        w["last"].config(text=("Last runs  " + " · ".join(fmt_time(x["time"]) for x in last)) if last else "")

    def ml_side_rank(self, rank):
        name = self.ml_side_name()
        if name:
            self.ml_set(rank, [name])
