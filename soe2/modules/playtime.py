from . import Module


class PlayTime(Module):
    """3.3.0 owner: each day's played, active and AFK time from Client.txt, and Wealth gain per active hour."""
    key, title, short, icon, kind = "playtime", "Play Time", "Play Time", "⏱", "tool"
    beta = True
    blurb = "Each day's played, active and AFK time, and your Wealth gain per active hour."

    def build(self, body):
        from ..playtime_page import PlayTimeView
        self.view = PlayTimeView(self.app, body)

    def on_show(self):
        v = getattr(self, "view", None)
        if v is not None:
            v.refresh()
