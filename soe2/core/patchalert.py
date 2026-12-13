"""n20261130y owner: new patch notes raise a badge on the Dashboard's Patch Notes box and, while the app sits in the
tray, one tray note. Both come only from the patch notes fetch the Dashboard already makes; nothing asks the board
for them, so with no fetch while the app is in the tray there is no note.
One off switch, Settings › General › Window. No UI code here."""


def tray_text(fresh):
    """The tray note for the posts that just came in: one post by its title, more by how many."""
    fresh = list(fresh or [])
    if not fresh:
        return ""
    if len(fresh) == 1:
        title = str(fresh[0].get("title") or "").strip()
        return f"New patch notes: {title}" if title else "New patch notes"
    return f"{len(fresh)} new patch notes"


def badge_text(n):
    """The badge beside the Patch Notes title: a mark and words, never a color alone."""
    n = int(n or 0)
    return f"● {n} new" if n > 0 else ""


def tray_now(on, in_tray, game_in_front):
    """A tray note only when the switch is on and the app sits in the tray. With the game in front it waits for the
    badge, as reminders do."""
    return bool(on and in_tray and not game_in_front)
