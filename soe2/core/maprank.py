"""Map Library's words and order, approved mockup i0564: each rank as a letter and a word, the list's groups, the
filters' chips, the players' rank in words, and the Rank maps one at a time queue. No tkinter here."""

RANKS = ("S", "A", "B", "C", "D", "Avoid")
WORD = {"S": "Great", "A": "Great", "B": "Fine", "C": "Fine", "D": "Skip", "Avoid": "Skip"}
WORDS = ("Great", "Fine", "Skip")
MEANS = {"Great": "worth running", "Fine": "ok", "Skip": "avoid it"}
KEYS = {"S": "S", "A": "A", "B": "B", "C": "C", "D": "D", "Avoid": "X"}
# The list's groups, in order: (title, the kinds in it). Learned areas sit last.
GROUPS = (("Maps", ("Map",)), ("Towers", ("Tower",)), ("Unique maps", ("Unique map",)),
          ("Citadels and Pinnacle", ("Citadel", "Pinnacle")), ("League areas", ("League area",)),
          ("Learned", ("Learned",)))
# Rank maps one at a time: one set per kind, as the mockup's left list.
SETS = (("Maps", ("Map",)), ("Towers", ("Tower",)), ("Unique maps", ("Unique map",)), ("Citadels", ("Citadel",)),
        ("Pinnacle", ("Pinnacle",)), ("League areas", ("League area",)), ("Learned", ("Learned",)))
NOT_YET = "– not yet"
FEW_VOTES = "not enough votes"


def letter(r):
    return "✕" if r == "Avoid" else r


def rank_text(r):
    """"S · Great", "✕ Avoid", or "– not yet": a mark and a word, never color alone."""
    if r not in RANKS:
        return NOT_YET
    return "✕ Avoid" if r == "Avoid" else f"{r} · {WORD[r]}"


def rank_tip(r):
    if r not in RANKS:
        return "You have not ranked this map yet"
    w = WORD[r]
    return f"You ranked it {'Avoid' if r == 'Avoid' else r}. {w}: {MEANS[w]}"


def group_of(kind, groups=GROUPS):
    return next((t for t, kinds in groups if kind in kinds), groups[-1][0])


def word_fits(r, words):
    """Your rank chips: no chip on shows every map; else a rank whose word is on."""
    return not words or (r in RANKS and WORD[r] in words)


def players_text(c):
    return f"{letter(c['rank'])} · {c['votes']} votes" if c else FEW_VOTES


def players_tip(c):
    if not c:
        return "Players' rank needs at least 2 votes."
    return f"Average rank from {c['votes']} players. {c.get('avoid', 0)} said Avoid."


def spread(c):
    """[(rank, votes, share 0..1)] for the side panel's bars, S to Avoid."""
    counts = (c or {}).get("counts") or {}
    total = sum(counts.get(r, 0) for r in RANKS)
    return [(r, counts.get(r, 0), counts.get(r, 0) / total if total else 0.0) for r in RANKS]


def runs_tip(s):
    if not s:
        return "No runs of this map in your session history."
    n = s["runs"]
    return f"Maps finished in your session history. Total time of {n} runs divided by {n}. Fastest single run."


def queue(names, ranks, skipped=(), only_new=True):
    """The maps Rank maps one at a time goes through, in list order: not ranked yet, or every map; the ones you
    skipped come back at the end."""
    todo = [n for n in names if not only_new or n not in ranks]
    later = [n for n in todo if n in skipped]
    return [n for n in todo if n not in skipped] + later


def progress(lib, ranks, sets=SETS):
    """[(set title, ranked by you, areas)] for the sets that have areas."""
    out = []
    for title, kinds in sets:
        names = [n for n, e in lib.items() if e.get("kind") in kinds]
        if names:
            out.append((title, sum(1 for n in names if n in ranks), len(names)))
    return out
