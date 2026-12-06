"""3.4.1 owner: a game or a Windows text reader that isn't in English is said plainly, over the game.

- An item copied from a game in another language: "Price Checks need the game in English." on the status line and
  on a card over the game, once per start.
- Windows with no English text reader: the reader falls back to the Windows language; a card shows the steps to add
  English, once per start.

    python3.12 -m unittest tests.test_game_language_341"""
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import app as A, gamedata as GD, remnant as RM  # noqa: E402

PT_BR = """Classe do Item: Anéis
Raridade: Raro
Laço Sombrio
Anel de Ouro
--------
Requisitos:
Nível: 40
--------
Nível do Item: 75
--------
+25% de Resistência a Fogo
"""


class Copy(unittest.TestCase):
    def test_a_pt_br_item_copy_is_known(self):
        self.assertEqual(GD.copy_problem(PT_BR), "Price Checks need the game in English.")

    def test_an_english_item_copy_is_fine(self):
        self.assertIsNone(GD.copy_problem("Item Class: Rings\nRarity: Rare\n--------\n"))

    def test_plain_text_is_not_an_item(self):
        self.assertEqual(GD.copy_problem("hello there"), GD.COPY_NOT_ITEM)


class Cards(unittest.TestCase):
    def app(self):
        a = A.App.__new__(A.App)
        a.root = None
        return a

    def test_a_card_shows_once_per_start(self):
        a = self.app()
        shown = []
        with mock.patch("soe2.alertcard.show", lambda root, title, sub="", **kw: shown.append((title, sub))), \
                mock.patch("soe2.alerts_page.game_rect", lambda *_a: None):
            a.lang_card(GD.COPY_NOT_ENGLISH, "")
            a.lang_card(GD.COPY_NOT_ENGLISH, "")
        self.assertEqual(shown, [(GD.COPY_NOT_ENGLISH, "")])

    def test_no_english_reader_shows_the_steps_once(self):
        a = self.app()
        shown = []
        with mock.patch("soe2.alertcard.show", lambda root, title, sub="", **kw: shown.append((title, sub))), \
                mock.patch("soe2.alerts_page.game_rect", lambda *_a: None), mock.patch.object(RM, "NOT_ENGLISH", [True]):
            a.lang_check()
            a.lang_check()
        self.assertEqual(len(shown), 1)
        self.assertIn("English (United States)", shown[0][1])

    def test_english_reader_shows_nothing(self):
        a = self.app()
        shown = []
        with mock.patch("soe2.alertcard.show", lambda *x, **k: shown.append(x)), \
                mock.patch.object(RM, "NOT_ENGLISH", [False]):
            a.lang_check()
        self.assertEqual(shown, [])


class Reader(unittest.TestCase):
    def test_fallback_to_the_windows_language_is_flagged(self):
        eng = object()

        class OcrEngine:
            @staticmethod
            def try_create_from_language(lang):
                return None

            @staticmethod
            def try_create_from_user_profile_languages():
                return eng
        ocr_mod = types.ModuleType("winrt.windows.media.ocr")
        ocr_mod.OcrEngine = OcrEngine
        glob = types.ModuleType("winrt.windows.globalization")
        glob.Language = lambda code: code
        with mock.patch.dict(sys.modules, {"winrt.windows.media.ocr": ocr_mod, "winrt.windows.globalization": glob}), \
                mock.patch.object(RM, "NOT_ENGLISH", [False]):
            self.assertIs(RM._engine_new(), eng)
            self.assertTrue(RM.NOT_ENGLISH[0])

    def test_english_reader_is_not_flagged(self):
        eng = object()

        class OcrEngine:
            @staticmethod
            def try_create_from_language(lang):
                return eng
        ocr_mod = types.ModuleType("winrt.windows.media.ocr")
        ocr_mod.OcrEngine = OcrEngine
        glob = types.ModuleType("winrt.windows.globalization")
        glob.Language = lambda code: code
        with mock.patch.dict(sys.modules, {"winrt.windows.media.ocr": ocr_mod, "winrt.windows.globalization": glob}), \
                mock.patch.object(RM, "NOT_ENGLISH", [False]):
            self.assertIs(RM._engine_new(), eng)
            self.assertFalse(RM.NOT_ENGLISH[0])


if __name__ == "__main__":
    unittest.main()
