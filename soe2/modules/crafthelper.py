from . import Module


class CraftHelper(Module):
    """UI overhaul: was a Money Makers tab; its own page under Earn."""
    key, title, short, icon, kind = "crafthelper", "The Forge", "Forge", "⚒", "module"
    beta = True
    own_row = "Tablets and Jewels"     # owner, 8 Dec 2026: the page itself is listed under it, as Rates is
    blurb = "Copy a tablet or jewel: each mod gets a letter, S to F, and the item a next step - no prices."

    def build(self, body):
        import tkinter as tk
        from ..style import C
        page = tk.Frame(body, bg=C["panel"])
        page.pack(fill="both", expand=True)
        self.app.mm_build_tablets(page)

    def on_show(self):
        self.app.mm_tab_fill()
