from . import Module


class Stats(Module):
    """n20261208s1, mockup G, owner pick 10 Dec 2026; r198, 11 Dec: Codex › My Stats - Overview, Map Profit and Play
    Time on one page. Map Profit moved in fully, Play Time left Wealth; the Boss Ledger keeps its own page."""
    key, title, short, icon, kind = "stats", "My Stats", "My Stats", "▲", "tool"
    parent = None
    beta = True                        # owner, 13 Dec 2026: ships in 3.4.8 as BETA, like Theorycraft
    blurb = "Your time, maps and profit this league, kept on this PC."

    def build(self, body):
        from ..pages.stats_page import StatsView
        self.view = self.app.stats_view = StatsView(self.app, body)

    def on_show(self):
        v = getattr(self, "view", None)
        if v is not None:
            v.refresh()
