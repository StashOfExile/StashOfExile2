"""Game Search's Class | Ascendancy filter and Hidden pill, A125, shown on the five passive categories only.

Built once per search tab, hidden until a passive category is picked. A pick or the pill filters the list in
place: the filter's widgets stay, nothing is built again. Matching is soe2/core/gs_passives.py.

    pf = PassiveFilter(parent, bg, on_change)
    rows = pf.apply(active_category, rows, every_row)"""
import tkinter as tk

from ..core import gs_passives
from ..ui.chips import ChipRow
from ..ui.dropdown import dropdown, set_values

ANY = "Class | Ascendancy"            # A125, waiting on the owner: the filter name, and its pick for every class
HIDDEN = "Hidden"                     # A125, waiting on the owner: the pill


class PassiveFilter:
    ANY = ANY

    def __init__(self, parent, bg, on_change):
        self.on_change, self.hidden, self._of = on_change, False, None
        self.frame = tk.Frame(parent, bg=bg)
        self.var = tk.StringVar(value=ANY)
        self.box = dropdown(self.frame, self.var, [ANY], on_pick=lambda _v: self.on_change(), width=34)
        self.box.pack(side="left")
        self.chips = ChipRow(self.frame, bg)
        self.chips.pack(side="left", padx=(12, 0))
        self.pill = self.chips.add("hidden", HIDDEN, on=False, fn=lambda _k: self.toggle_hidden())

    def pick_value(self):
        v = self.var.get()
        return "" if v == ANY else v

    def pick(self, value):
        self.var.set(value)
        self.on_change()

    def toggle_hidden(self):
        self.hidden = not self.hidden
        self.chips.set("hidden", self.hidden)
        self.on_change()

    def _choices(self, every):
        if self._of is every:
            return
        self._of = every
        values, groups = gs_passives.choices([r for r in every if gs_passives.is_passive_group(r.get("g"))])
        self.box._soe2_groups = groups
        set_values(self.box, [ANY] + values)

    def show(self, on):
        if on and not self.frame.winfo_manager():
            self.frame.pack(fill="x", pady=(8, 0))
        elif not on and self.frame.winfo_manager():
            self.frame.pack_forget()

    def apply(self, active, rows, every):
        """The rows to list: filtered on a passive category, as they are anywhere else."""
        on = gs_passives.is_passive_group(active)
        self.show(on)
        if not on:
            return rows
        self._choices(every)
        pick = self.pick_value()
        if not pick and not self.hidden:
            return rows
        return [r for r in rows if gs_passives.matches(r, pick, self.hidden)]
