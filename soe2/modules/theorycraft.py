from . import Module


class Theorycraft(Module):
    """Owner OK 11 Dec 2026: The Forge › Theorycraft, Phase 1 - a build notebook in five steps, picks from Game
    Search, statuses, Validated, Markdown export. Plan: relay R-A53 section 5."""
    key, title, short, icon, kind = "theorycraft", "Theorycraft", "Theorycraft", "✎", "tool"
    parent = "crafthelper"
    beta = True
    blurb = "A build notebook in five steps: core, keywords, scaling, validated, defense."

    def build(self, body):
        from ..pages.theorycraft_page import TheorycraftView
        self.view = TheorycraftView(self.app, body)

    def on_show(self):
        v = getattr(self, "view", None)
        if v is not None:
            v.show_list()
