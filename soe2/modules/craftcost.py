from . import Module


class CraftCost(Module):
    """3.3.0 owner: log a craft step by step and see what it cost - BETA, under Craft Helper."""
    key, title, short, icon, kind = "craftcost", "Craft Cost Tracker", "Craft Cost", "🧾", "tool"
    parent = "crafthelper"
    beta = True
    blurb = "Log each step of a craft and see what it cost at today's prices."

    def build(self, body):
        from ..craftcost_page import CraftCostView
        self.view = CraftCostView(self.app, body)

    def on_show(self):
        v = getattr(self, "view", None)
        if v is not None:
            v.show()
