"""A82, owner 22 Dec 2026: one Send press on Report a Bug or Suggest a Feature or Improvement makes one request to
the community board, which posts it in our Discord forum. Runs off the window thread.

The board call goes through board.call: the app's own User-Agent and header, never the board key, since the path
starts with /bugs. Names, account names and folders are taken out on this PC first, and again on the board."""
from .. import buglog
from ..core import reportpost as RP

PATH = "/bugs/post"


def _cid():
    """The random install ID made on this PC, the one Help improve Stash of Exile sends; the board keeps it only
    hashed, for one day, for the daily limit."""
    from ..communitymods import cid
    return cid()


def _diag():
    return buglog.diagnostics()


def send(kind, text, with_logs, os_name, call=None, diag=None):
    """-> (True, code, post link or "") or (False, why, ""). with_logs: the Add my logs tick; the log is read only
    when it is on."""
    from ..config import APP_VERSION
    from ..privacy import scrub_names
    try:
        logs = None
        if kind == "bug" and with_logs:
            logs = [scrub_names(ln) for ln in RP.log_lines((diag or _diag)())]
        b = RP.body(kind, scrub_names(text), _cid(), APP_VERSION, os_name, logs=logs)
        if call is None:
            from .. import board
            call = board.call
        ok, data = call("POST", PATH, body=b)
    except Exception:
        buglog.caught()
        return False, "Couldn't send it. Try again.", ""
    if not ok:
        return False, str(data or "Couldn't send it. Try again."), ""
    code, url = RP.reply(kind, data)
    if code is None:
        buglog.record("net", "report send: no code in the answer")
        return False, "Couldn't send it. Try again.", ""
    return True, code, url
