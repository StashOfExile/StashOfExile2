"""Start session tracking? Asked when you enter a map with the Overlay on and no session running. No tkinter; the
card is soe2/helpers/session_ask_ov.py. The map comes from Client.txt only."""

ANSWERS = {"yes": {"start": True, "said_no": False, "ask_on": True},
           "no": {"start": False, "said_no": True, "ask_on": True},       # no more until the app starts again
           "later": {"start": False, "said_no": False, "ask_on": True},   # asks again in the next map
           "never": {"start": False, "said_no": False, "ask_on": False}}  # off; Settings › Overlay turns it back on


def should_ask(entered_map, overlay_on, ask_on, running, said_no, card_up):
    return bool(entered_map and overlay_on and ask_on and not running and not said_no and not card_up)


def answer(key):
    """-> what an answer does: start a session, stop asking for this run of the app, keep asking at all."""
    return dict(ANSWERS.get(key, ANSWERS["later"]))
