"""The sections of a Game Search result row, r223 and r225, drawn on soe2/cardlist.py's canvas: the first line with
the name, its kind tags and who it is for; the label and value grids; the stats in their own inset block. Which
section holds what is soe2/core/gs_sections.py."""
from ..core import changemark

LABEL_W = 150                                          # the label column, at least

PILL_PAD = 8
INSET_PAD = 10


class CardSections:
    def _head(self, ops, hits, r, sec, x0, right, y):
        """The name, its kind tags and who it is for, with the category and the wiki link at the right.
        sec: soe2/core/gs_sections.py's sections. -> the y under it"""
        F = self.fonts
        pills, who = sec["pills"], sec["who"]
        lh = F["name"].metrics("linespace")
        ops.append(("text", x0, y, r["n"], F["name"], "text", "nw", {"hl": True}))
        rx = right
        if (not r.get("db") or r.get("wiki")) and r.get("n"):
            ww = F["link"].measure("wiki ›")
            ops.append(("text", rx, y + 4, "wiki ›", F["link"], "accent", "ne", {}))
            hits.append((rx - ww, y, rx, y + 20, ("wiki", r["n"])))
            rx -= ww + 12
        ops.append(("text", rx, y + 4, r["g"], F["kind"], "muted", "ne", {}))
        rx -= F["kind"].measure(r["g"]) + 16
        ph = F["kind"].metrics("linespace") + 4
        tags = [(p, "strip", "text") for p in pills] + [(w, changemark.BAND[k], f"{k}_on_band") for k, w in sec["marks"]]
        pws = [F["kind"].measure(p) + 2 * PILL_PAD for p, _fill, _c in tags]
        pw = sum(pws) + 6 * max(0, len(pws) - 1)
        wide = pw + (F["prop"].measure(who) + 10 if who else 0)
        nx = x0 + self._width(r["n"], F["name"]) + 12
        if wide and nx + wide > rx:                        # no room beside the name: on the line under it
            nx, y = x0, y + lh + 4
            lh = ph
        py = y + (lh - ph) // 2
        for (tag, fill, colour), w in zip(tags, pws):      # r225: every kind is a boxed tag, like Atlas Tree
            ops.append(("frame", nx, py, nx + w, py + ph, fill))
            ops.append(("text", nx + PILL_PAD, py + 2, tag, F["kind"], colour, "nw", {}))
            nx += w + 6
        nx += 4 if tags else 0
        if who:
            ops.append(("text", nx, py + 1, who, F["prop"], "muted", "nw", {}))
        return y + lh + 8

    def _grid(self, ops, pairs, x0, right, y):
        """Labels muted on the left, values on the right, numbers bold; the label column fits the longest label.
        -> the y under it"""
        if not pairs:
            return y
        F = self.fonts
        lw = max(LABEL_W, max(F["prop"].measure(str(a)) for a, _b in pairs) + 16)
        vx = x0 + min(lw, max(LABEL_W, (right - x0) // 2))
        for lab, val in pairs:
            ops.append(("text", x0, y, lab, F["prop"], "muted", "nw", {}))
            for ln in self._wrap(str(val), F["prop"], max(80, right - vx)) or [[]]:
                for w, num, px in ln:
                    ops.append(("text", vx + px, y, w, F["propb"] if num else F["prop"], "text", "nw", {}))
                y += F["prop"].metrics("linespace") + 1
        return y + 4

    def _inset_open(self, ops):
        """A place for the stats block's fill, sized once its lines are laid out -> its index."""
        ops.append(None)
        return len(ops) - 1

    def _inset_close(self, ops, at, x0, right, y0, y1):
        if len(ops) == at + 1:                             # no lines: no block
            ops.pop(at)
            return y0
        ops[at] = ("frame", x0, y0, right, y1, "inset")
        return y1
