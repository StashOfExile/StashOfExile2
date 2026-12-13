"""HAPPENING NOW: the calendar events in progress, and which of them still owe this PC a popup. No tkinter.

An event is in progress from its start until its end. An event with no end counts for NO_END_SECS, then drops.
A popup is owed once per event per PC: `seen` is the ids already shown, kept in settings.json and never sent."""
NO_END_SECS = 6 * 3600
SEEN_MAX = 200                     # the newest ids kept; old events never come back


def until(ev):
    """When an event stops being in progress."""
    return ev["end"] if ev.get("end") else ev["start"] + NO_END_SECS


def happening(evs, now):
    """The events in progress, earliest start first."""
    return sorted((e for e in evs if e["start"] <= now < until(e)), key=lambda e: (e["start"], e.get("name", "")))


def ends_in(ev, now):
    """'ends in 3 h 20 m', 'ends in 45 m', or 'end time not given'."""
    if not ev.get("end"):
        return "end time not given"
    left = max(0, int(ev["end"] - now))
    h, m = left // 3600, (left % 3600) // 60
    if h:
        return f"ends in {h} h {m} m" if m else f"ends in {h} h"
    return f"ends in {max(1, m)} m"


def popups_due(evs, now, seen, on=True):
    """The in-progress events this PC hasn't shown a popup for. [] when popups are switched off."""
    if not on:
        return []
    seen = {str(s) for s in seen or ()}
    return [e for e in happening(evs, now) if str(e.get("id")) not in seen]


def mark_seen(seen, ids):
    """seen plus ids, newest last, at most SEEN_MAX."""
    out = [str(s) for s in seen or () if str(s) not in {str(i) for i in ids}] + [str(i) for i in ids]
    return out[-SEEN_MAX:]
