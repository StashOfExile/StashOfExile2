from . import Module


class MakeItem(Module):
    """Build an item before it exists. Owner, 8 Dec 2026: a page under The Forge."""
    key, title, short, icon, kind = "makeitem", "Make an Item", "Make", "✚", "tool"
    parent = "crafthelper"
    beta = True
    blurb = "Build an item from its base and mods: each mod's tier, item level and chance to roll."

    def build(self, body):
        from ..makeitem_page import MakeItemView
        self.view = MakeItemView(self.app, body)

    def on_show(self):
        v = getattr(self, "view", None)
        if v is not None:
            v.show_result()
