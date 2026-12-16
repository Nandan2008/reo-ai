"""Tests verifying media_control routes through reo/platform/ with capability checks."""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import patch

from reo.core.tools.media import MediaArgs, media_control
from reo.platform import get_platform


class MediaPlatformMigrationTests(unittest.TestCase):
    def test_media_control_returns_structured_error_when_capability_missing(self) -> None:
        unsupported = get_platform("unsupported")
        with patch("reo.core.tools.media.get_platform", return_value=unsupported), \
             patch("reo.core.tools.media.host.IS_MAC", False):
            res = asyncio.run(media_control(MediaArgs(action="play_pause")))
        self.assertIn("error", res)
        self.assertIn("unsupported", res["error"].lower())


if __name__ == "__main__":
    unittest.main()
