from . import Module


class MapLibrary(Module):
    key, title, short, icon, kind = "maps", "Map Library", "Maps", "🗺", "tool"
    report_page = "maps"                # 3.3.0 owner: Report a Problem in its header
    parent = None                      # UI overhaul: its own page (was under Overlay - it isn't an overlay setting)
    blurb = "Every endgame area, your rank for it, and how your runs went."     # i0564, the approved mockup

    def blurb_tip(self):
        return ("Maps, towers, unique maps, citadels, pinnacle fights and league areas. Your ranks also count as your "
                "vote on the community board, without your name. Areas the game adds later are learned the first "
                "time you enter them.")

    def build(self, body):
        self.app.build_map_library(body).pack(fill="both", expand=True, padx=8, pady=8)

    def on_show(self):
        self.app.ml_fill()
