from . import Module


class MakeItem(Module):
    """3.3.0 owner: build an item before it exists - under Price Checks, as it ends in a price check."""
    key, title, short, icon, kind = "makeitem", "Make an Item", "Make", "✚", "tool"
    parent = "pricecheck"
    beta = True
    blurb = "Build an item from its base and mods: each mod's tier, item level and chance to roll."

    def build(self, body):
        from ..makeitem_page import MakeItemView
        self.view = MakeItemView(self.app, body)

    def on_show(self):
        v = getattr(self, "view", None)
        if v is not None:
            v.show_result()
