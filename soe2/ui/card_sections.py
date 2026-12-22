"""The sections of a Game Search result row, r223, drawn on soe2/cardlist.py's canvas: the first line with the name,
a kind pill and for a passive its class › ascendancy, and the stats in their own inset block. The details stay a
two-column label and value grid under them. What goes on the first line is soe2/core/gs_rowhead.py."""
from ..core import gs_rowhead

PILL_PAD = 8
INSET_PAD = 10


class CardSections:
    def _head(self, ops, hits, r, c, x0, right, y):
        """The name, the kind pill and who it is for, with the category and the wiki link at the right.
        -> (the y under it, the properties left for the details grid)"""
        F = self.fonts
        pills, who, props = gs_rowhead.head(r, c["kind"], c["props"])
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
        pws = [F["kind"].measure(p) + 2 * PILL_PAD for p in pills]
        pw = sum(pws) + 6 * max(0, len(pws) - 1)
        wide = pw + (F["prop"].measure(who) + 10 if who else 0)
        nx = x0 + F["name"].measure(r["n"]) + 12
        if wide and nx + wide > rx:                        # no room beside the name: on the line under it
            nx, y = x0, y + lh + 4
            lh = ph
        py = y + (lh - ph) // 2
        for pill, w in zip(pills, pws):                    # r225: every kind is a boxed tag, like Atlas Tree
            ops.append(("frame", nx, py, nx + w, py + ph, "strip"))
            ops.append(("text", nx + PILL_PAD, py + 2, pill, F["kind"], "text", "nw", {}))
            nx += w + 6
        nx += 4 if pills else 0
        if who:
            ops.append(("text", nx, py + 1, who, F["prop"], "muted", "nw", {}))
        return y + lh + 8, props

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
