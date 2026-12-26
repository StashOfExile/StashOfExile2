"""Linux: clicks on the Overlay while the game holds the mouse.

Under Proton the game takes the whole mouse when its window fills the screen (Wine's winex11.drv, grab_clipping_window:
XGrabPointer with owner_events False). The X server then sends every click to the game, and none to a window over it:
the Overlay shows, but nothing on it answers. A windowed game doesn't do it. (first AppImage user, 23 Dec 2026)

The X server's RECORD extension still says where a button went down. When that was on one of the app's own windows over
the game, and the X server didn't give the click to that window, this module hands it to the window's own button. The
game still gets the click too; GrabPointer in linux/README.md stops that.

GGG ToS: your own click, on the app's own window. Nothing is sent to the game, the mouse is never moved or clicked, no
click ever reads the screen or the clipboard, and a click beside the app's windows is dropped here, not kept."""
import os
import struct
import sys
import threading
import tkinter as tk

from . import buglog

WAIT_MS = 40                   # the real click, when the X server sent it, is here by then
HELD_MS = 250                  # still down after this: a drag
MOVE_MS = 15
PACK = "<BBhhI"
_ONE = {}                      # {"w": Clicks}, one for the app


def start(root):
    """Listen, once, on Linux with an X server. -> True when it runs."""
    if not sys.platform.startswith("linux") or not os.environ.get("DISPLAY"):
        return False
    w = _ONE.get("w")
    if w is not None and w.root is root:
        return w.on
    if w is not None:
        w.stop()
    _ONE["w"] = w = Clicks(root)
    return w.open()


def stop():
    """The last Overlay window closed: stop listening until one opens again."""
    w = _ONE.pop("w", None)
    if w is not None:
        w.stop()


class Ear:
    """What the listening thread holds, and no window: the last one to hold a closed app's window must never be this
    thread, or Tcl ends the whole program ("async handler deleted by the wrong thread")."""

    def __init__(self, ctl, data):
        self.ctl, self.data, self.ctx, self.w, self.on = ctl, data, None, -1, False

    def run(self):
        try:
            self.data.record_enable_context(self.ctx, self.got)
            self.data.record_free_context(self.ctx)
        except Exception:
            buglog.caught()
        finally:                                             # (stopped, or the X server is gone)
            self.on = False
            for shut in (self.data.close, self.ctl.close, lambda: os.close(self.w)):
                try:
                    shut()
                except Exception:                            # already closed
                    pass

    def got(self, reply):
        """The listening thread: each button press and release goes to the window thread, nothing else."""
        from Xlib import X
        from Xlib.ext import record
        from Xlib.protocol import rq
        if not self.on or reply.category != record.FromServer or reply.client_swapped or not len(reply.data) or \
                reply.data[0] < 2:
            return
        data = reply.data
        while len(data):
            ev, data = rq.EventField(None).parse_binary_value(data, self.data.display, None, None)
            if ev.type in (X.ButtonPress, X.ButtonRelease):
                try:
                    os.write(self.w, struct.pack(PACK, ev.type == X.ButtonPress, ev.detail & 0xFF, ev.root_x, ev.root_y,
                                                 ev.time & 0xFFFFFFFF))
                except OSError:
                    return


class Clicks:
    def __init__(self, root):
        self.root, self.real = root, []
        self.down = None                                     # the press being handled: {"b", "x", "y", "t", "w", ...}
        self.ear, self.r = None, -1

    @property
    def on(self):
        return self.ear is not None and self.ear.on

    # ---------------------------------------------------------------- hearing
    def open(self):
        try:
            from Xlib import X, display
            from Xlib.ext import record
            ear = Ear(display.Display(), display.Display())
            self.ctl = ear.ctl
            if not ear.data.has_extension("RECORD"):
                return False
            ear.ctx = ear.data.record_create_context(0, [record.AllClients], [{
                "core_requests": (0, 0), "core_replies": (0, 0), "ext_requests": (0, 0, 0, 0),
                "ext_replies": (0, 0, 0, 0), "delivered_events": (0, 0),
                "device_events": (X.ButtonPress, X.ButtonRelease), "errors": (0, 0),
                "client_started": False, "client_died": False}])
            self.r, ear.w = os.pipe()
            os.set_blocking(self.r, False)
            self.root.tk.createfilehandler(self.r, tk.READABLE, self._ready)
            self.root.bind_all("<ButtonPress>", self._seen, add="+")
            self.root.bind("<Destroy>", lambda e: e.widget is self.root and self.stop(), add="+")
        except Exception:                                    # no python-xlib, no RECORD, no X: as before
            buglog.caught()
            return False
        self.ear, ear.on = ear, True
        threading.Thread(target=ear.run, name="soe2-clicks", daemon=True).start()
        return True

    def stop(self):
        if not self.on:
            return
        self.ear.on = False
        try:
            self.root.tk.deletefilehandler(self.r)
            os.close(self.r)
        except (tk.TclError, RuntimeError, OSError):
            pass
        try:
            self.ctl.record_disable_context(self.ear.ctx)
            self.ctl.flush()
        except Exception:
            buglog.caught()

    def _ready(self, _fd, _mask):
        n = struct.calcsize(PACK)
        try:
            raw = os.read(self.r, n * 64)                    # (a pipe keeps each small write whole)
        except OSError:
            return
        for i in range(0, len(raw) - n + 1, n):
            press, button, x, y, t = struct.unpack(PACK, raw[i:i + n])
            try:
                (self.pressed if press else self.released)(button, x, y, t)
            except tk.TclError:                              # (a window closed meanwhile)
                self.down = None

    # ---------------------------------------------------------------- the window thread
    def _seen(self, e):
        """A click the X server gave to the app itself. Its time is the one RECORD says."""
        self.real = self.real[-15:] + [int(e.time) & 0xFFFFFFFF]

    def pressed(self, button, x, y, t):
        self.down = None
        w = widget_at(self.root, x, y)
        if w is None:
            return
        self.down = d = {"b": button, "x": x, "y": y, "t": t, "w": w, "up": None, "sent": False}
        if button in (4, 5, 6, 7):                           # the wheel: a press with no hold
            self.root.after(WAIT_MS, lambda: self.root.after(1, self._wheel, d))
        else:
            self.root.after(HELD_MS, self._held, d)

    def released(self, button, x, y, _t):
        d = self.down
        if d is None or d["b"] != button or button in (4, 5, 6, 7):
            return
        d["up"] = (x, y)
        self.root.after(WAIT_MS, lambda: self.root.after(1, self._finish, d))

    def missed(self, d):
        """The X server gave this click to someone else: the app never got it, and another program holds the mouse."""
        return d["t"] not in self.real and self.held_by_other()

    def held_by_other(self):
        """Does another program hold the mouse, with no button down?"""
        from Xlib import X
        try:
            got = self.ctl.screen().root.grab_pointer(False, 0, X.GrabModeAsync, X.GrabModeAsync, 0, 0, X.CurrentTime)
            if got == X.GrabSuccess:
                self.ctl.ungrab_pointer(X.CurrentTime)
                self.ctl.sync()
            return got == X.AlreadyGrabbed
        except Exception:
            buglog.caught()
            return False

    def _wheel(self, d):
        if self.missed(d):
            send(d["w"], f"<Button-{d['b']}>", d["x"], d["y"])

    def _held(self, d):
        """Still down: a drag. It starts now, and the window follows the mouse."""
        if d["up"] is not None or d["sent"] or self.down is not d or d["t"] in self.real:
            return
        d["sent"] = True
        self._press(d)
        self._move(d)

    def _move(self, d):
        if d["up"] is not None or self.down is not d:
            return
        try:
            x, y = self.root.winfo_pointerxy()
            if (x, y) != d.get("at"):
                d["at"] = (x, y)
                send(d["w"], f"<B{d['b']}-Motion>", x, y)
        except tk.TclError:
            return
        self.root.after(MOVE_MS, self._move, d)

    def _finish(self, d):
        if not d["sent"]:
            if not self.missed(d):
                return
            d["sent"] = True
            self._press(d)
        send(d["w"], f"<ButtonRelease-{d['b']}>", *d["up"])

    def _press(self, d):
        send(d["w"], "<Motion>", d["x"], d["y"])            # (a canvas finds its item under the mouse from this)
        send(d["w"], f"<ButtonPress-{d['b']}>", d["x"], d["y"])


def send(w, what, x, y):
    """The event on one of the app's own widgets, at a place on the screen."""
    try:
        if w.winfo_exists():
            w.event_generate(what, x=x - w.winfo_rootx(), y=y - w.winfo_rooty(), rootx=x, rooty=y)
    except tk.TclError:
        pass


def _inside(w, x, y):
    return 0 <= x - w.winfo_rootx() < w.winfo_width() and 0 <= y - w.winfo_rooty() < w.winfo_height()


def over_the_game(w):
    """An app window that shows over the game and takes clicks: not the app's normal window behind it, and not a
    locked window that lets clicks through."""
    try:
        if not (w.wm_overrideredirect() or w.attributes("-topmost")):
            return False
        from . import linsys
        return linsys.x_input_rects(int(str(w.wm_frame()), 0)) != 0
    except (tk.TclError, ValueError):
        return False


def widget_at(root, x, y):
    """The app's own widget at a place on the screen, in the top window there, or None."""
    tops = []
    for path in root.tk.splitlist(root.tk.call("wm", "stackorder", root._w)):
        try:
            w = root.nametowidget(str(path))
            if w.winfo_viewable() and _inside(w, x, y):
                tops.append(w)
        except (tk.TclError, KeyError):
            continue
    for w in reversed(tops):
        if not over_the_game(w):
            continue
        while True:
            kids = [c for c in w.winfo_children() if not isinstance(c, tk.Toplevel) and c.winfo_viewable()
                    and c.winfo_toplevel() is w.winfo_toplevel() and _inside(c, x, y)]
            if not kids:
                return w
            w = kids[-1]                                     # (the last one made is on top)
    return None
