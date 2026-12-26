"""Your own price check sound. Owner, 24 Dec 2026: "Allow people to add their own custom sound alert for price check
completions, in place of the default sound".

A .wav file you pick is read, checked and written again into the app's data folder, so nothing plays the file you
picked, and where it was is not kept, logged or sent. A file that can't be read leaves the app's own sound.

  take(path) -> "" when it is the sound now, else why not
  have(), path(), drop()"""
import os
import wave

NAME = "price_sound.wav"
MOST_BYTES = 5 * 1024 * 1024
MOST_SECS = 10
BIG = "Too big: 5 MB at most."
LONG = f"Too long: {MOST_SECS} seconds at most."
BAD = "This file isn't a .wav the app can play."


def path():
    from ..config import P
    return P(NAME)


def have():
    return os.path.isfile(path())


def drop():
    try:
        os.remove(path())
    except OSError:
        pass


def take(src):
    tmp = path() + ".tmp"
    try:
        if os.path.getsize(src) > MOST_BYTES:
            return BIG
        with wave.open(src, "rb") as f:
            shape, n = f.getparams(), f.getnframes()
            if not (1 <= shape.nchannels <= 2 and shape.sampwidth in (1, 2, 3, 4) and 4000 <= shape.framerate <= 192000 and n > 0):
                return BAD
            if n / shape.framerate > MOST_SECS:
                return LONG
            data = f.readframes(n)
        if not data:
            return BAD
        with wave.open(tmp, "wb") as f:
            f.setnchannels(shape.nchannels)
            f.setsampwidth(shape.sampwidth)
            f.setframerate(shape.framerate)
            f.writeframes(data)
        os.replace(tmp, path())
        return ""
    except (OSError, EOFError, ValueError, wave.Error):
        return BAD                              # why is not logged: the message could hold the file's folder
