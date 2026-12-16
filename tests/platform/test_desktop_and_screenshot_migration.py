"""Tests verifying desktop.py and screenshot_tools.py route through reo/platform/."""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import patch

from reo.core.tools.desktop import WindowArgs, WindowStateArgs, window_close, window_focus, window_set_state, windows_list
from reo.core.tools.registry import ToolError
from reo.core.tools.screenshot_tools import _capture
from reo.core.tools.system import NoArgs
from reo.platform import get_platform


class DesktopAndScreenshotMigrationTests(unittest.TestCase):
    def test_windows_list_raises_tool_error_when_unsupported(self) -> None:
        unsupported = get_platform("unsupported")
        with patch("reo.core.tools.desktop.get_platform", return_value=unsupported), \
             patch("reo.core.tools.desktop.host.IS_MAC", False):
            with self.assertRaises(ToolError):
                asyncio.run(windows_list(NoArgs()))

    def test_window_actions_raise_tool_error_when_unsupported(self) -> None:
        unsupported = get_platform("unsupported")
        with patch("reo.core.tools.desktop.get_platform", return_value=unsupported), \
             patch("reo.core.tools.desktop.host.IS_MAC", False):
            with self.assertRaises(ToolError):
                asyncio.run(window_focus(WindowArgs(id=1)))
            with self.assertRaises(ToolError):
                asyncio.run(window_set_state(WindowStateArgs(id=1, state="minimize")))
            with self.assertRaises(ToolError):
                asyncio.run(window_close(WindowArgs(id=1)))

    def test_active_screenshot_raises_tool_error_when_unsupported(self) -> None:
        unsupported = get_platform("unsupported")
        with patch("reo.core.tools.screenshot_tools.get_platform", return_value=unsupported), \
             patch("reo.core.tools.screenshot_tools.host.IS_MAC", False):
            with self.assertRaises(ToolError):
                _capture("active")


if __name__ == "__main__":
    unittest.main()
