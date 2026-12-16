"""Platform selector for Reo."""

from __future__ import annotations

import sys

from .base import AppPaths, Capability, Platform, Unsupported
from .linux import LinuxPlatform
from .macos import MacOSPlatform
from .unsupported import UnsupportedPlatform
from .windows import WindowsPlatform


def get_platform(override: str | None = None) -> Platform:
    key = (override or "").strip().lower()
    if not key:
        if sys.platform.startswith("win"):
            key = "windows"
        elif sys.platform == "darwin":
            key = "macos"
        elif sys.platform.startswith("linux"):
            key = "linux"
        else:
            key = "unsupported"

    if key == "windows":
        return WindowsPlatform()
    if key == "macos":
        return MacOSPlatform()
    if key == "linux":
        return LinuxPlatform()
    return UnsupportedPlatform()


__all__ = [
    "AppPaths",
    "Capability",
    "LinuxPlatform",
    "MacOSPlatform",
    "Platform",
    "Unsupported",
    "UnsupportedPlatform",
    "WindowsPlatform",
    "get_platform",
]
