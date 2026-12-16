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

    def list_installed_apps(self) -> list[dict[str, str]]:
        raise Unsupported("list_installed_apps is not supported on this platform")

    def list_windows(self) -> list[dict]:
        raise Unsupported("list_windows is not supported on this platform")

    def list_windows_detailed(self) -> list[dict]:
        raise Unsupported("list_windows_detailed is not supported on this platform")

    def startup_items(self) -> list[dict]:
        raise Unsupported("startup_items is not supported on this platform")

    def focus_window(self, window_id: int) -> None:
        raise Unsupported("focus_window is not supported on this platform")

    def set_window_state(self, window_id: int, state: Literal["minimize", "maximize", "restore"]) -> None:
        raise Unsupported("set_window_state is not supported on this platform")

    def close_window(self, window_id: int) -> None:
        raise Unsupported("close_window is not supported on this platform")

    def active_window_rect(self) -> tuple[int, int, int, int] | None:
        raise Unsupported("active_window_rect is not supported on this platform")

    def open_path(self, path: str) -> None:
        raise Unsupported(f"open_path({path!r}) is not supported on this platform")

    def run_platform_script(self, script: str, timeout: int = 15, env: dict[str, str] | None = None) -> tuple[int, str, str]:
        raise Unsupported("Platform scripts are not supported on this OS")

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
