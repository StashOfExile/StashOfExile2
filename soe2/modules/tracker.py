from . import Module


class Tracker(Module):
    # 2.44.0: "Overlays" (was Session tracker) - the Session timer, the Mechanic Helper, Notes and their Look in one
    # window. The key stays "tracker" (saved window places, older settings).
    # 2.59.0: "Overlay" - one screen, one window over the game
    # Owner, 25 Dec 2026: its settings are on Settings › Overlay and in Quick settings
    key, title, short, icon, kind = "tracker", "Overlay", "Overlay", "⏱", "utility"
    blurb = "Your sessions, and the Overlay's on and off switch."

    def build(self, body):
        self.app.build_overlays_hub(body)

    def on_show(self):
        self.app.tracker_fill_history()

    def status(self):
        return self.app.tracker_status()
