"""2.131.0 Break reminders (feedback: reminders after a set amount of playtime to eat, drink water, take breaks and
rest - some players go 20+ hours without):
off until you turn it on. Every N minutes of play (a choice from EVERY, or your own), the next time you reach your hideout or a town
(never mid-map), one alert card with the next line of a rotation - kind, short, never nagging. More lines join the
rotation the longer you've played. Play time is the Session timer's (or this app run's); nothing about you is saved or
sent anywhere."""
import time

from .config import SETTINGS

EVERY = (15, 30, 45, 60, 75, 90, 120, 150, 180)     # the list's choices (owner: more of them, and your own)
LOWEST, HIGHEST = 5, 1080                          # minutes a value may be (r74: up to 18 hours)
# r74 owner: your own reminders pick from these, like a timer: minutes -> words
PRESETS = (5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 360, 480, 720, 1080)


def preset_text(m):
    h, mm = divmod(int(m), 60)
    return f"{h} h {mm} min" if h and mm else f"{h} h" if h else f"{mm} min"


def preset_minutes(text):
    """"1 h 30 min" -> 90; anything else: None."""
    return next((m for m in PRESETS if preset_text(m) == str(text).strip()), None)
DEFAULTS = {"on": True, "every": 60, "custom": []}   # custom (3.3.0 owner): [{"text", "every"}] - your own reminders
# (hours played from, lines) - every line whose hours have come is in the rotation
LINES = [
    (0, ("Drink some water", "Stretch your back, neck and wrists", "Rest your eyes: look far away for 20 seconds",
         "Bathroom break?", "Sit back and drop your shoulders", "Take a few slow breaths",
         "Stand up and walk for a minute")),
    (2, ("Have you eaten? A real meal or a snack", "Any medication due?", "Check on your pets, plants and people")),
    (4, ("Step outside for fresh air and daylight", "Open a window for a bit", "Take a proper 10-15 minute break")),
    (8, ("When did you last shower?", "Brush your teeth", "Plan a real stopping point")),
    (12, ("You've been at it a long time - sleep will help tomorrow's runs", "Set an alarm to stop")),
]
NIGHT = range(1, 6)                     # 1-6 AM on your clock: the sleep lines join too


def cfg():
    c = SETTINGS.setdefault("breaks", {})
    for k, v in DEFAULTS.items():
        c.setdefault(k, v)
    c["every"] = minutes(c["every"]) or DEFAULTS["every"]
    return c


def custom():
    """3.3.0 owner: your own reminders, each with its own minutes: [{"text", "every"}]."""
    return [r for r in cfg().get("custom") or [] if str(r.get("text") or "").strip() and minutes(r.get("every"))]


def add_custom(text, every):
    """-> the reminder added, or None when the text is empty or the minutes aren't a number."""
    text, m = str(text or "").strip(), minutes(every)
    if not text or m is None:
        return None
    r = {"text": text[:120], "every": m}
    cfg().setdefault("custom", []).append(r)
    return r


def remove_custom(i):
    lst = cfg().setdefault("custom", [])
    if 0 <= i < len(lst):
        lst.pop(i)


def custom_due(played, last):
    """Played seconds now and {index: played seconds at its last card} -> the index of the first custom reminder
    that's due, or None. A reminder's first card comes after its own minutes of play."""
    for i, r in enumerate(custom()):
        if played - (last.get(i) or 0) >= minutes(r["every"]) * 60:
            return i
    return None


def minutes(value):
    """A choice or a typed value ("40", "40 min") -> whole minutes within LOWEST-HIGHEST, or None if it isn't one."""
    try:
        m = int(round(float(str(value).lower().replace("min", "").strip())))
    except (TypeError, ValueError):
        return None
    return max(LOWEST, min(HIGHEST, m))


def pool(hours, hour_of_day=None):
    """The lines in the rotation after this many hours played (and at this hour of the night)."""
    hod = time.localtime().tm_hour if hour_of_day is None else hour_of_day
    late = hod in NIGHT
    out = []
    for frm, lines in LINES:
        if hours >= frm or (late and frm == 12):
            out += lines
    return out


def due(played, last_at, every_min):
    """Played seconds now, played seconds at the last card -> time for the next one?"""
    return played - (last_at or 0) >= every_min * 60


def next_line(hours, n, hour_of_day=None):
    """-> (line, the next n). The rotation goes round the pool; a newly joined group's lines come first once."""
    p = pool(hours, hour_of_day)
    return p[n % len(p)], n + 1


def played_text(secs):
    h, m = int(secs // 3600), int(secs % 3600 // 60)
    return f"{h} h {m:02d} min played" if h else f"{m} min played"
