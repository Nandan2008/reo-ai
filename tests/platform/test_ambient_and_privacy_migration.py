"""Tests verifying ambient_tools.py and privacy_tools.py route through reo/platform/."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from reo.core.tools.ambient_tools import _enum_windows
from reo.core.tools.privacy_tools import _startup_programs
from reo.core.tools.registry import ToolError
from reo.platform import get_platform


class AmbientAndPrivacyMigrationTests(unittest.TestCase):
    def test_enum_windows_raises_tool_error_when_unsupported(self) -> None:
        unsupported = get_platform("unsupported")
        with patch("reo.core.tools.ambient_tools.get_platform", return_value=unsupported), \
             patch("reo.core.tools.ambient_tools.host.IS_MAC", False):
            with self.assertRaises(ToolError):
                _enum_windows()

    def test_startup_programs_raises_tool_error_when_unsupported(self) -> None:
        unsupported = get_platform("unsupported")
        with patch("reo.core.tools.privacy_tools.get_platform", return_value=unsupported), \
             patch("reo.core.tools.privacy_tools.host.IS_MAC", False):
            with self.assertRaises(ToolError):
                _startup_programs()


if __name__ == "__main__":
    unittest.main()
