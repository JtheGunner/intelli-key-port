"""Extended key codes (#100XXXX) map to scan-code tokens that follow the physical key.

macOS swaps the scan codes of the two ISO keys left of "1" and left of "Y"/"Z",
so the same character needs a different token there.
"""

import unittest

import generate


class ExtendedCharKey(unittest.TestCase):
    def test_section_sign_is_backquote_on_pc(self):
        for platform in ("linux", "win32"):
            with self.subTest(platform=platform):
                self.assertEqual(generate.extended_char_key("§", platform), "[Backquote]")

    def test_section_sign_is_intl_backslash_on_macos(self):
        self.assertEqual(generate.extended_char_key("§", "darwin"), "[IntlBackslash]")
        self.assertEqual(generate.extended_char_key("°", "darwin"), "[IntlBackslash]")

    def test_angle_bracket_key_is_backquote_on_macos(self):
        self.assertEqual(generate.extended_char_key("<", "darwin"), "[Backquote]")
        self.assertEqual(generate.extended_char_key("<", "linux"), "[IntlBackslash]")

    def test_other_keys_are_unaffected_by_platform(self):
        for platform in ("darwin", "linux"):
            with self.subTest(platform=platform):
                self.assertEqual(generate.extended_char_key("ä", platform), "[Quote]")

    def test_unmapped_character_returns_none(self):
        self.assertIsNone(generate.extended_char_key("x", "darwin"))

    def test_ctrl_section_sign_chord_on_macos(self):
        from unittest import mock
        with mock.patch.object(generate.sys, "platform", "darwin"):
            self.assertEqual(generate.translate_token("ctrl #10000a7", {}),
                             "ctrl+[IntlBackslash]")


if __name__ == "__main__":
    unittest.main()
