"""A153 21 and 24: your own price check sound, checked and copied; Search Options and Sounds in Settings › Price checking."""
import os
import tempfile
import unittest
import wave
from unittest import mock

from soe2.core import ownsound as O


def wav(path, secs=0.1, rate=8000):
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(b"\1\0" * int(rate * secs))
    return path


class Own(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.src = os.path.join(self.d, "My Folder ding.wav")
        p = mock.patch.object(O, "path", lambda: os.path.join(self.d, O.NAME))
        p.start()
        self.addCleanup(p.stop)

    def test_a_good_file_is_copied_and_played(self):
        self.assertEqual(O.take(wav(self.src)), "")
        self.assertTrue(O.have())
        os.remove(self.src)                                    # the copy is the app's own
        from soe2 import sound
        with mock.patch.object(sound, "play") as play:
            sound.play_price("root")
            O.drop()
            sound.play_price("root")
        self.assertEqual([c.args for c in play.call_args_list], [("root", O.path()), ("root", None)])

    def test_a_bad_long_or_big_file_leaves_the_sound_as_it_was(self):
        O.take(wav(self.src))
        with open(O.path(), "rb") as f:
            was = f.read()
        self.assertEqual(O.take(wav(self.src, secs=11)), O.LONG)
        with open(self.src, "wb") as f:
            f.write(b"RIFF nothing")
        with mock.patch("soe2.buglog.caught") as log:
            self.assertEqual(O.take(self.src), O.BAD)
            self.assertEqual(O.take(os.path.join(self.d, "gone.wav")), O.BAD)
        log.assert_not_called()                                # its folder is never logged
        with mock.patch.object(O, "MOST_BYTES", 5):
            self.assertEqual(O.take(self.src), O.BIG)
        with open(O.path(), "rb") as f:
            self.assertEqual(f.read(), was)

    def test_quick_settings_picks_the_sound(self):
        """25 Dec 2026: Off, Default and Your file are three buttons in Quick settings › Price checks."""
        from soe2 import ovquick as Q
        host = next(v for v in vars(Q).values() if isinstance(v, type) and hasattr(v, "_ovq_price_pick"))
        me = host.__new__(host)
        me.root, said, saved = "root", [], {}
        me._ovq_price_paint = said.append
        long_ = wav(os.path.join(self.d, "long.wav"), secs=11)
        with mock.patch.object(Q, "SETTINGS", saved), mock.patch.object(Q, "save_json"), \
                mock.patch("soe2.sound.play_price") as play:
            me._ovq_sound_file = lambda: wav(self.src)
            me._ovq_price_pick("own")
            self.assertTrue(O.have() and saved["pc_sound"])
            play.assert_called_once_with("root")               # it plays, so you hear what you picked
            me._ovq_sound_file = lambda: long_
            me._ovq_price_pick("own")
            self.assertEqual(said[-1], O.LONG)
            me._ovq_price_pick("default")
            self.assertFalse(O.have())
            me._ovq_price_pick("off")
            self.assertFalse(saved["pc_sound"])


if __name__ == "__main__":
    unittest.main()
