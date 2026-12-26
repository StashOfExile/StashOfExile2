from . import Module


class Settings(Module):
    key, title, icon, kind = "settings", "Settings", "⚙", "core"
    blurb = "Price checking, league, features, theme, keybinds, privacy and updates."

    def build(self, body):
        self.app.build_settings(body)

    def on_show(self):
        """Mod Lab is on the Price checking tab: its counts are worked out again when it shows."""
        nb = getattr(self.app, "set_nb", None)
        if nb is not None and nb.cur is not None and nb.titles[nb.cur] == "Price checking":
            self.app.rm_in_settings()
