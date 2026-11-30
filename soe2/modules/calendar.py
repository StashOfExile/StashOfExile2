from . import Module


class Calendar(Module):
    """3.3.0 owner: Dashboard ↳ Calendar - leagues, Twitch Drops, events and races. 3.4.0: no reminders."""
    key, title, short, icon, kind = "calendar", "Calendar", "Calendar", "📅", "tool"
    parent = "dashboard"
    blurb = "Leagues, Twitch Drops, events and races."

    def build(self, body):
        self.app.build_calendar(body)

    def on_show(self):
        self.app.cal_refresh()
