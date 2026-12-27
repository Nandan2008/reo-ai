"""Instant commands, always-ask closing, and privacy of typed text and screenshots."""

import unittest

from PIL import Image

from reo.core import fast_path, private_windows, tools
from reo.core.orchestrator import _hide_typed
from reo.core.policy import Tier
from reo.core.tools.computer import HotkeyArgs, _classify_hotkey


class InstantCommandTests(unittest.TestCase):
    CASES = {
        "scroll down": ("ui_scroll", {"direction": "down", "amount": 5}),
        "scroll up a bit": ("ui_scroll", {"direction": "up", "amount": 2}),
        "next tab": ("ui_hotkey", {"keys": "ctrl+tab"}),
        "zoom in": ("ui_hotkey", {"keys": "ctrl+plus"}),
        "go back": ("ui_hotkey", {"keys": "alt+left"}),          # was: previous song
        "paste": ("ui_hotkey", {"keys": "ctrl+v"}),              # was: read the clipboard aloud
        "close tab": ("ui_hotkey", {"keys": "ctrl+w"}),          # was: close the whole window
        "open github.com": ("browser_open", {"url": "https://github.com"}),  # was: look for an app named github.com
        "type hello": ("ui_type", {"text": "hello"}),
        "previous song": ("media_control", {"action": "previous"}),
        "open notepad": ("apps_open", {"name": "notepad"}),
    }

    def test_instant_commands_map_to_valid_calls(self):
        for text, (tool, args) in self.CASES.items():
            m = fast_path.match(text)
            self.assertIsNotNone(m, text)
            assert m is not None
            self.assertEqual((m.tool, m.args), (tool, args), text)
            tools.REGISTRY[m.tool].validate(m.args)

    def test_a_real_task_still_goes_to_the_model(self):
        for text in ("type a poem about rain", "open notes.txt and summarise it", "scroll down and find the price"):
            m = fast_path.match(text)
            self.assertFalse(m and m.tool in ("ui_type", "browser_open", "ui_scroll"), text)

    def test_again_repeats_the_last_scroll_and_a_little_more_halves_it(self):
        fast_path.match("scroll down 8")
        self.assertEqual(fast_path.match("again").args, {"direction": "down", "amount": 8})
        self.assertEqual(fast_path.match("a little more").args, {"direction": "down", "amount": 4})


class AlwaysAskTests(unittest.TestCase):
    def test_closing_a_window_tab_or_app_always_asks(self):
        self.assertEqual(tools.REGISTRY["window_close"].tier, Tier.T3)
        for keys in ("alt+f4", "ctrl+w", "ctrl+f4", "ctrl+q", "ctrl+shift+w"):
            self.assertEqual(_classify_hotkey(HotkeyArgs(keys=keys))[0], Tier.T3, keys)

    def test_moving_around_does_not_ask(self):
        for keys in ("ctrl+tab", "ctrl+plus", "ctrl+c", "ctrl+v", "f5", "alt+left", "pagedown"):
            self.assertEqual(_classify_hotkey(HotkeyArgs(keys=keys))[0], Tier.T1, keys)
        self.assertEqual(_classify_hotkey(HotkeyArgs(keys="enter"))[0], Tier.T2)


class PrivacyTests(unittest.TestCase):
    def test_typed_text_is_kept_out_of_the_audit_log(self):
        self.assertEqual(_hide_typed("ui_type", {"text": "my secret reply", "ref": "e3"}),
                         {"text": "[typed 15 chars]", "ref": "e3"})
        self.assertEqual(_hide_typed("files_read", {"path": "~/a.txt"}), {"path": "~/a.txt"})

    def test_password_manager_windows_are_blacked_out_of_screenshots(self):
        img = Image.new("RGB", (300, 200), (255, 255, 255))
        # a window at screen (150, 150)-(250, 200), on a capture whose top-left is screen (100, 100)
        self.assertEqual(private_windows.blackout_image(img, (100, 100), [(150, 150, 250, 200)]), 1)
        self.assertEqual(img.getpixel((60, 60)), (0, 0, 0))
        self.assertEqual(img.getpixel((10, 10)), (255, 255, 255))
        self.assertIn("bitwarden", private_windows.PASSWORD_APPS)


if __name__ == "__main__":
    unittest.main()
