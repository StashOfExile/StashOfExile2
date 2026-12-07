from . import Module


class BossLedger(Module):
    """Owner, 6 Dec 2026: League › Boss Ledger, BETA - runs, kills and logged drops per boss."""
    key, title, short, icon, kind = "bossledger", "Boss Ledger", "Boss Ledger", "☠", "tool"
    parent = None
    beta = True
    blurb = "Runs and chase drops per boss, from your own sessions."

    def build(self, body):
        from ..pages.bossledger_page import BossLedgerView
        self.view = BossLedgerView(self.app, body)

    def on_show(self):
        v = getattr(self, "view", None)
        if v is not None:
            v.refresh()
