"""Join our Discord: the small button on the status bar, with Discord's own symbol.

The outline is Discord's white Symbol.svg from https://discord.com/branding, point for point, checked 23 Dec 2026.
Their guidelines let anyone use the marks to say they have a Discord server, unchanged, in white, black or Blurple,
and never as if Discord sponsored them. So: no redraw, no theme color, and a third of its width kept clear around it."""
import tkinter as tk
import tkinter.font as tkfont

from .. import buglog
from ..style import Tooltip

TIP = "Join our Discord"
BLURPLE, HOVER, WHITE = "#5865F2", "#4752c4", "#ffffff"         # as About's Join the Discord button
VIEW = (64, 48)
SYMBOL = (
    "M40.575 0C39.9562 1.09866 39.4006 2.2352 38.8954 3.397C34.0967 2.67719 29.2096 2.67719 24.3982 3.397C23.9057 "
    "2.2352 23.3374 1.09866 22.7186 0C18.2104 0.770324 13.8157 2.12155 9.64839 4.02841C1.38951 16.2652 -0.845688 "
    "28.1863 0.265599 39.9432C5.10222 43.517 10.5197 46.2447 16.2909 47.9874C17.5916 46.2447 18.7407 44.3883 19.7257 "
    "42.4562C17.8568 41.7616 16.0509 40.8903 14.3208 39.88C14.7755 39.5517 15.2175 39.2107 15.6468 38.8824C25.7873 "
    "43.6559 37.5316 43.6559 47.6847 38.8824C48.1141 39.236 48.5561 39.577 49.0107 39.88C47.2806 40.9029 45.4748 "
    "41.7616 43.5931 42.4688C44.5781 44.4009 45.7273 46.2573 47.028 48C52.7991 46.2573 58.2167 43.5422 63.0533 "
    "39.9684C64.3666 26.3299 60.8055 14.5099 53.6452 4.04104C49.4905 2.13418 45.0959 0.782952 40.5876 0.0252565L40.575 "
    "0ZM21.1401 32.7072C18.0209 32.7072 15.4321 29.8785 15.4321 26.3804C15.4321 22.8824 17.9199 20.041 21.1275 "
    "20.041C24.3351 20.041 26.886 22.895 26.8354 26.3804C26.7849 29.8658 24.3224 32.7072 21.1401 32.7072ZM42.1788 "
    "32.7072C39.047 32.7072 36.4834 29.8785 36.4834 26.3804C36.4834 22.8824 38.9712 20.041 42.1788 20.041C45.3864 "
    "20.041 47.9246 22.895 47.8741 26.3804C47.8236 29.8658 45.3611 32.7072 42.1788 32.7072Z")
SS = 8                                       # drawn this many times larger, then scaled down


def image(height):
    """The symbol in white on clear, height px tall, as a Pillow picture. The two eyes are holes."""
    from PIL import Image, ImageDraw
    from ..lineicons import _path
    k = height * SS / VIEW[1]
    size = (round(VIEW[0] * k), round(VIEW[1] * k))
    shape = Image.new("L", size, 0)
    d = ImageDraw.Draw(shape)
    for i, (pts, _closed) in enumerate(_path(SYMBOL)):
        d.polygon([(x * k, y * k) for x, y in pts], fill=0 if i else 255)
    out = Image.new("RGBA", size, WHITE + "00")
    out.putalpha(shape)
    return out.resize((round(VIEW[0] * height / VIEW[1]), height), Image.LANCZOS)


def button(parent, command, beside=None):
    """The status bar's button, as tall as the buttons beside it. beside: one of those, for its font and padding."""
    font = tkfont.Font(root=parent, font=beside.cget("font") if beside is not None else ("Segoe UI", 9))
    line = font.metrics("linespace")
    pady = int(str(beside.cget("pady"))) if beside is not None else 4
    high = max(10, line - 2)
    clear = round(high * VIEW[0] / VIEW[1] / 3)              # Discord's clear space, a third of the symbol's width
    b = tk.Label(parent, bg=BLURPLE, fg=WHITE, cursor="hand2", takefocus=1, highlightthickness=1,
                 highlightbackground=BLURPLE, highlightcolor=WHITE, bd=0)
    try:
        from PIL import ImageTk
        b.symbol = ImageTk.PhotoImage(image(high), master=parent)
        # (a label with a picture has no padding of its own: its size is set. 2: the border the text buttons have)
        b.config(image=b.symbol, width=b.symbol.width() + 2 * clear, height=line + 2 * pady + 2)
    except Exception:
        buglog.caught()
        b.config(text="Discord", font=font, padx=clear, pady=pady)                   # no picture library: its name in words
    for ev in ("<Button-1>", "<Return>", "<space>"):
        b.bind(ev, lambda _e: command())
    b.bind("<Enter>", lambda _e: b.config(bg=HOVER))
    b.bind("<Leave>", lambda _e: b.config(bg=BLURPLE))
    Tooltip(b, TIP)
    return b
