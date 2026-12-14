"""The message Report a Bug and Suggest a Feature or Improvement copy for a Discord forum post: one format for every post.

No tkinter here. The pages build the body; this module adds the title line and keeps the whole within
Discord's message limit, cutting from the end, where the log and screen setup parts sit."""

DISCORD_LIMIT = 2000        # characters in one Discord message without Nitro
MORE = "…"


def fit(text, limit=DISCORD_LIMIT):
    """text cut to at most limit characters, at a line end when one is near, with MORE marking the cut."""
    if len(text) <= limit:
        return text
    room = max(limit - len(MORE), 0)
    cut = text.rfind("\n", 0, room + 1)
    if cut < room // 2:                 # no line end in the last half: cut mid-line
        cut = room
    return text[:cut].rstrip() + MORE


def message(kind, title, body, limit=DISCORD_LIMIT):
    """The post: a bold [kind] title line, a blank line, then body. kind is Bug or Idea."""
    head = f"**[{kind}] {' '.join(title.split())}**"
    return fit(f"{head}\n\n{body.strip()}", limit)
