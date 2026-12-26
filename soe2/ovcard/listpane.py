"""The listings beside the item: the price check card's right half. Owner, 24 Dec 2026: "Item mod info left side,
listings right side." The same rows and open listings as the card draws under the mods, on a canvas of their own, so
each half scrolls by itself."""
from ..core import cardlayout as L
from . import tokens as T
from .canvascard import EDGE, CanvasCard, tc


class ListPane(CanvasCard):
    def _parts(self, item, listings, rows):
        self.text("pane.msg", "", self.font(T.BODY_PX), self.P["text"], align="center", wrap=True)
        self.nodes["pane.msg"] = L.Row("pane.row", [tc("pane.msg", "fill", (8, 16, 8, 16), align="center", wrap=True)])
        return [L.Rule("pane.top", h=EDGE - 1), self._list_node(listings), self.nodes["pane.msg"]]

    def _tail(self, item):
        """The options stay under the item."""

    @staticmethod
    def signature(item, rows):
        return item.get("id"), item.get("rec")

    def update(self, item, listings, rows, built=False):
        moved = self._update_list(listings, item)
        msg = "" if listings else str(item.get("price") or "")
        moved = self.set_text("pane.msg", msg) or moved
        if self.nodes["pane.msg"].hidden != bool(listings):
            self.nodes["pane.msg"].hidden, moved = bool(listings), True
        if moved and not built:
            self.relayout()
