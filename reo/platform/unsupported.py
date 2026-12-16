"""Fallback adapter that raises Unsupported for OS-specific operations."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from .base import AppPaths, Capability, Unsupported


class UnsupportedPlatform:
    name = "unsupported"

    def capabilities(self) -> frozenset[Capability]:
        return frozenset()

    def launch_app(self, target: str) -> None:
        raise Unsupported(f"launch_app({target!r}) is not supported on this platform")

    def open_path(self, path: str) -> None:
        raise Unsupported(f"open_path({path!r}) is not supported on this platform")

    def get_volume(self) -> int:
        raise Unsupported("get_volume is not supported on this platform")

    def set_volume(self, level: int) -> None:
        raise Unsupported("set_volume is not supported on this platform")

    def media(self, action: Literal["play", "pause", "next", "prev"]) -> None:
        raise Unsupported(f"media({action!r}) is not supported on this platform")

    def notify(self, title: str, body: str) -> None:
        raise Unsupported("notify is not supported on this platform")

    def paths(self) -> AppPaths:
        home = Path.home() / ".reo"
        return AppPaths(config_dir=home, data_dir=home / "data", log_dir=home / "logs")
