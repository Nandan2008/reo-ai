"""Contract tests for Reo's cross-platform OS abstraction layer."""

from __future__ import annotations

import unittest

from reo.platform import (
    AppPaths,
    Capability,
    LinuxPlatform,
    MacOSPlatform,
    Platform,
    Unsupported,
    UnsupportedPlatform,
    WindowsPlatform,
    get_platform,
)


class PlatformContractTests(unittest.TestCase):
    def test_all_adapters_satisfy_protocol_and_capabilities(self) -> None:
        for override, cls in [
            ("windows", WindowsPlatform),
            ("macos", MacOSPlatform),
            ("linux", LinuxPlatform),
            ("unsupported", UnsupportedPlatform),
        ]:
            plat = get_platform(override)
            self.assertIsInstance(plat, cls)
            self.assertIsInstance(plat, Platform)
            caps = plat.capabilities()
            self.assertIsInstance(caps, frozenset)
            for c in caps:
                self.assertIsInstance(c, Capability)
            paths = plat.paths()
            self.assertIsInstance(paths, AppPaths)

    def test_unsupported_adapter_raises_unsupported(self) -> None:
        plat = get_platform("unsupported")
        self.assertEqual(plat.capabilities(), frozenset())
        with self.assertRaises(Unsupported):
            plat.launch_app("notepad")
        with self.assertRaises(Unsupported):
            plat.set_volume(50)
        with self.assertRaises(Unsupported):
            plat.notify("title", "body")


if __name__ == "__main__":
    unittest.main()
